from datetime import date as dt_date

from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.menu.models import MenuItem
from apps.menu.serializers import MenuItemDetailSerializer
from apps.orders.models import CartItem, Order
from apps.orders.services import get_or_create_cart

from .models import FoodDNA, FoodRescueListing
from .serializers import (
    FoodDNASerializer,
    FoodRescueListingSerializer,
    MysteryMealLogSerializer,
    MysteryMealRequestSerializer,
)
from .services import get_active_rescue_listings, get_available_timeslots, pick_mystery_meal


class FoodDNADetailAPIView(APIView):
    """Module 1: GET /api/v1/discovery/food-dna/<slug>/"""
    permission_classes = [permissions.AllowAny]

    def get(self, request, slug):
        item = get_object_or_404(MenuItem.objects.select_related('category', 'food_dna'), slug=slug)
        dna = getattr(item, 'food_dna', None)
        if not dna:
            return Response({'detail': 'FoodDNA profile not yet added for this dish.'}, status=status.HTTP_404_NOT_FOUND)
        return Response({
            'dish': item.name,
            'slug': item.slug,
            'dietary_type': item.dietary_type,
            'spice_level': item.spice_level,
            'serving_size': item.serving_size,
            'prep_time_minutes': item.prep_time_minutes,
            'food_dna': FoodDNASerializer(dna).data,
        })


class MysteryMealPickAPIView(APIView):
    """Module 2: POST /api/v1/discovery/mystery-meal/pick/"""
    permission_classes = [permissions.AllowAny]

    def post(self, request):
        serializer = MysteryMealRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        d = serializer.validated_data
        try:
            picked, log = pick_mystery_meal(
                max_budget=d['max_budget'],
                dietary=d.get('dietary', '').upper(),
                spice=d.get('spice', '').upper(),
                category_slug=d.get('category', ''),
                user=request.user,
                exclude_ids=d.get('exclude_ids', []),
            )
        except ValidationError as exc:
            return Response({'detail': ' '.join(exc.messages)}, status=status.HTTP_404_NOT_FOUND)

        return Response({
            'log_id': log.id,
            'dish': MenuItemDetailSerializer(picked).data,
        })


class MysteryMealHistoryAPIView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = MysteryMealLogSerializer

    def get_queryset(self):
        return self.request.user.mystery_picks.select_related('menu_item', 'menu_item__category')[:20]


class FoodRescueListAPIView(generics.ListAPIView):
    """Module 3: GET /api/v1/discovery/food-rescue/"""
    permission_classes = [permissions.AllowAny]
    serializer_class = FoodRescueListingSerializer
    pagination_class = None

    def get_queryset(self):
        return get_active_rescue_listings()


class FoodRescueClaimAPIView(APIView):
    """Atomically claim FoodRescue surplus item into the customer's cart."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        listing = get_object_or_404(FoodRescueListing.objects.select_related('menu_item'), pk=pk)
        try:
            qty = int(request.data.get('quantity', 1))
        except (ValueError, TypeError):
            qty = 1
        qty = max(1, qty)

        if not listing.is_orderable:
            return Response({'detail': 'This FoodRescue offer has expired or sold out.'}, status=status.HTTP_400_BAD_REQUEST)

        cart = get_or_create_cart(request.user)
        existing = CartItem.objects.filter(cart=cart, rescue_listing=listing).first()
        total_qty = (existing.quantity if existing else 0) + qty

        if total_qty > listing.quantity_available:
            return Response(
                {'detail': f'Only {listing.quantity_available} portion(s) left in this FoodRescue batch.'},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if existing:
            existing.quantity = total_qty
            existing.save()
        else:
            CartItem.objects.create(
                cart=cart,
                menu_item=listing.menu_item,
                rescue_listing=listing,
                quantity=qty,
                special_instructions='FoodRescue Surplus Deal',
            )

        return Response({
            'ok': True,
            'message': f'Reserved {qty}× {listing.menu_item.name} at ₹{listing.rescue_price}!',
            'cart_count': cart.item_count,
        })


class Time2EatSlotsAPIView(APIView):
    """Module 4: GET /api/v1/discovery/time2eat/slots/?date=YYYY-MM-DD&order_type=DELIVERY"""
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        date_str = request.query_params.get('date') or timezone.localdate().isoformat()
        order_type = request.query_params.get('order_type', Order.OrderType.DELIVERY).upper()
        try:
            target_date = dt_date.fromisoformat(date_str)
        except ValueError:
            return Response({'detail': 'Invalid date format. Use YYYY-MM-DD.'}, status=status.HTTP_400_BAD_REQUEST)

        slots = get_available_timeslots(target_date, order_type)
        return Response({
            'date': target_date.isoformat(),
            'order_type': order_type,
            'slots': slots,
        })
