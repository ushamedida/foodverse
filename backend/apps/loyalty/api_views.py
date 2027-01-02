from datetime import date as dt_date
from decimal import Decimal

from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.models import Address
from apps.orders.services import get_or_create_cart

from .models import Coupon, MealPlan, UserMealSubscription
from .serializers import (
    CouponSerializer,
    LoyaltyAccountSerializer,
    MealPlanSerializer,
    UserMealSubscriptionSerializer,
)
from .services import (
    get_or_create_loyalty_account,
    pause_meal_subscription,
    resume_meal_subscription,
    subscribe_to_meal_plan,
    validate_coupon_for_order,
)


class RewardLoopAccountAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        acc = get_or_create_loyalty_account(request.user)
        return Response(LoyaltyAccountSerializer(acc).data)


class CouponListAPIView(generics.ListAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = CouponSerializer
    pagination_class = None

    def get_queryset(self):
        now = timezone.now()
        return Coupon.objects.filter(is_active=True, valid_from__lte=now, valid_until__gte=now)


class CouponValidateAPIView(APIView):
    """POST /api/v1/loyalty/coupons/validate/ — server-side preview against cart or given subtotal."""
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        code = request.data.get('code', '')
        raw_subtotal = request.data.get('subtotal')
        if raw_subtotal is not None:
            try:
                subtotal = Decimal(str(raw_subtotal))
            except Exception:
                return Response({'detail': 'Invalid subtotal.'}, status=status.HTTP_400_BAD_REQUEST)
        else:
            subtotal = get_or_create_cart(request.user).subtotal

        try:
            coupon, discount = validate_coupon_for_order(code, request.user, subtotal)
        except ValidationError as exc:
            return Response({'valid': False, 'detail': ' '.join(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)

        return Response({
            'valid': True,
            'code': coupon.code,
            'title': coupon.title,
            'discount_amount': str(discount),
            'subtotal': str(subtotal),
            'subtotal_after_discount': str((subtotal - discount).quantize(Decimal('0.01'))),
        })


class MealPlanListAPIView(generics.ListAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = MealPlanSerializer
    pagination_class = None
    queryset = MealPlan.objects.filter(is_active=True)


class MealSubscriptionListCreateAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        subs = UserMealSubscription.objects.filter(user=request.user).select_related('plan').prefetch_related('schedule_entries')
        return Response(UserMealSubscriptionSerializer(subs, many=True).data)

    def post(self, request):
        plan = get_object_or_404(MealPlan, pk=request.data.get('plan'), is_active=True)
        try:
            start_date = dt_date.fromisoformat(str(request.data.get('start_date', '')))
        except ValueError:
            return Response({'detail': 'Provide a valid start_date (YYYY-MM-DD).'}, status=status.HTTP_400_BAD_REQUEST)
        addr = None
        if request.data.get('address_id'):
            addr = Address.objects.filter(pk=request.data['address_id'], user=request.user).first()
        try:
            sub = subscribe_to_meal_plan(
                user=request.user,
                plan=plan,
                start_date=start_date,
                preferred_slot=request.data.get('preferred_slot', 'LUNCH'),
                delivery_address=addr,
                delivery_notes=request.data.get('delivery_notes', ''),
            )
        except ValidationError as exc:
            return Response({'detail': ' '.join(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(UserMealSubscriptionSerializer(sub).data, status=status.HTTP_201_CREATED)


class MealSubscriptionTogglePauseAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        sub = get_object_or_404(UserMealSubscription, pk=pk, user=request.user)
        action = request.data.get('action', '').lower()
        try:
            if action == 'pause':
                sub = pause_meal_subscription(sub)
            elif action == 'resume':
                sub = resume_meal_subscription(sub)
            else:
                return Response({'detail': 'Provide action: "pause" or "resume".'}, status=status.HTTP_400_BAD_REQUEST)
        except ValidationError as exc:
            return Response({'detail': ' '.join(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(UserMealSubscriptionSerializer(sub).data)
