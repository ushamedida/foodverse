from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.menu.models import MenuItem

from .models import CartItem, Order
from .serializers import (
    CartItemSerializer,
    CartSerializer,
    CheckoutSerializer,
    OrderSerializer,
    SandboxPaymentVerifySerializer,
)
from .services import (
    create_order_from_cart,
    get_or_create_cart,
    process_sandbox_payment,
    transition_order_status,
)


class CartAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        cart = get_or_create_cart(request.user)
        order_type = request.query_params.get('order_type', Order.OrderType.DELIVERY)
        serializer = CartSerializer(cart, context={'order_type': order_type})
        return Response(serializer.data)


class CartItemCreateAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = CartItemSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cart = get_or_create_cart(request.user)
        menu_item: MenuItem = serializer.validated_data['menu_item']
        rescue_listing = serializer.validated_data.get('rescue_listing')
        quantity = serializer.validated_data['quantity']
        instructions = serializer.validated_data.get('special_instructions', '')

        if rescue_listing:
            if not rescue_listing.is_orderable:
                return Response({'detail': 'This FoodRescue listing is no longer available.'}, status=status.HTTP_400_BAD_REQUEST)
            if rescue_listing.quantity_available < quantity:
                return Response({'detail': f'Only {rescue_listing.quantity_available} left in FoodRescue stock.'}, status=status.HTTP_400_BAD_REQUEST)
            ci, created = CartItem.objects.get_or_create(
                cart=cart,
                rescue_listing=rescue_listing,
                defaults={'menu_item': rescue_listing.menu_item, 'quantity': quantity, 'special_instructions': instructions},
            )
            if not created:
                new_qty = ci.quantity + quantity
                if new_qty > rescue_listing.quantity_available:
                    return Response({'detail': f'Only {rescue_listing.quantity_available} left in FoodRescue stock.'}, status=status.HTTP_400_BAD_REQUEST)
                ci.quantity = new_qty
                ci.save()
        else:
            from apps.experience.services import validate_and_compute_customizations
            opt_ids = serializer.validated_data.get('option_ids', [])
            try:
                snapshot, summary, extra_price, signature = validate_and_compute_customizations(menu_item, opt_ids)
            except ValidationError as exc:
                return Response({'detail': ' '.join(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)

            ci, created = CartItem.objects.get_or_create(
                cart=cart,
                menu_item=menu_item,
                rescue_listing=None,
                options_signature=signature,
                defaults={
                    'quantity': quantity,
                    'special_instructions': instructions,
                    'selected_options_snapshot': snapshot,
                    'customization_summary': summary,
                    'customization_extra_price': extra_price,
                },
            )
            if not created:
                ci.quantity = min(ci.quantity + quantity, 50)
                if instructions:
                    ci.special_instructions = instructions
                ci.save()

        return Response(CartSerializer(cart).data, status=status.HTTP_201_CREATED if created else status.HTTP_200_OK)


class CartItemDetailAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def patch(self, request, pk):
        cart = get_or_create_cart(request.user)
        ci = get_object_or_404(CartItem, pk=pk, cart=cart)
        qty = request.data.get('quantity')
        if qty is not None:
            try:
                qty = int(qty)
            except (ValueError, TypeError):
                return Response({'detail': 'Invalid quantity.'}, status=status.HTTP_400_BAD_REQUEST)
            if qty <= 0:
                ci.delete()
                return Response(CartSerializer(cart).data)
            if qty > 50:
                return Response({'detail': 'Maximum 50 per item.'}, status=status.HTTP_400_BAD_REQUEST)
            ci.quantity = qty
        if 'special_instructions' in request.data:
            ci.special_instructions = str(request.data['special_instructions'])[:200]
        ci.save()
        return Response(CartSerializer(cart).data)

    def delete(self, request, pk):
        cart = get_or_create_cart(request.user)
        ci = get_object_or_404(CartItem, pk=pk, cart=cart)
        ci.delete()
        return Response(CartSerializer(cart).data)


class CheckoutAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        serializer = CheckoutSerializer(data=request.data, context={'request': request})
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        dining_table = None
        qr_token = data.get('table_qr_token', '').strip()
        if qr_token:
            from apps.dining.models import DiningTable
            dining_table = DiningTable.objects.filter(qr_token=qr_token, is_active=True).first()
            if not dining_table:
                return Response({'detail': 'Invalid or inactive table QR token.'}, status=status.HTTP_400_BAD_REQUEST)

        try:
            order, payment = create_order_from_cart(
                user=request.user,
                order_type=data['order_type'],
                payment_method=data['payment_method'],
                address=data.get('address'),
                contact_name=data.get('contact_name', ''),
                contact_phone=data.get('contact_phone', ''),
                customer_notes=data.get('customer_notes', ''),
                is_scheduled=data.get('is_scheduled', False),
                scheduled_date=data.get('scheduled_date'),
                time_slot_id=data.get('time_slot_id'),
                dining_table=dining_table,
                coupon_code=data.get('coupon_code', ''),
                redeem_points=data.get('redeem_points', 0),
            )
        except ValidationError as exc:
            return Response({'detail': ' '.join(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)

        return Response(OrderSerializer(order).data, status=status.HTTP_201_CREATED)


class OrderListAPIView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = OrderSerializer

    def get_queryset(self):
        return (
            Order.objects.filter(user=self.request.user)
            .prefetch_related('items', 'status_history__changed_by', 'payments')
        )


class OrderDetailAPIView(generics.RetrieveAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = OrderSerializer
    lookup_field = 'order_number'

    def get_queryset(self):
        qs = Order.objects.prefetch_related('items', 'status_history__changed_by', 'payments')
        if self.request.user.is_restaurant_staff:
            return qs
        return qs.filter(user=self.request.user)


class SandboxPaymentVerifyAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, order_number):
        order = get_object_or_404(Order, order_number=order_number, user=request.user)
        serializer = SandboxPaymentVerifySerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            process_sandbox_payment(
                order=order,
                outcome=serializer.validated_data['outcome'],
                gateway_payment_id=serializer.validated_data.get('gateway_payment_id', ''),
                provided_signature=serializer.validated_data.get('gateway_signature', ''),
            )
        except ValidationError as exc:
            return Response({'detail': ' '.join(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)
        order.refresh_from_db()
        return Response(OrderSerializer(order).data)


class OrderCancelAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, order_number):
        order = get_object_or_404(Order, order_number=order_number, user=request.user)
        try:
            order = transition_order_status(
                order=order,
                new_status=Order.Status.CANCELLED,
                actor=request.user,
                note='Cancelled via API by customer.',
            )
        except ValidationError as exc:
            return Response({'detail': ' '.join(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(OrderSerializer(order).data)


class OrderReorderAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, order_number):
        order = get_object_or_404(Order.objects.prefetch_related('items__menu_item'), order_number=order_number, user=request.user)
        cart = get_or_create_cart(request.user)
        skipped = []
        for oi in order.items.all():
            if oi.menu_item and oi.menu_item.is_available:
                ci, created = CartItem.objects.get_or_create(
                    cart=cart,
                    menu_item=oi.menu_item,
                    defaults={'quantity': oi.quantity, 'special_instructions': oi.special_instructions},
                )
                if not created:
                    ci.quantity = min(ci.quantity + oi.quantity, 50)
                    ci.save()
            else:
                skipped.append(oi.item_name_snapshot)
        return Response({
            'cart': CartSerializer(cart).data,
            'skipped_unavailable': skipped,
        })
