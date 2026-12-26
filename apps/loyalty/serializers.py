from rest_framework import serializers

from .models import (
    Coupon,
    LoyaltyAccount,
    MealPlan,
    MealScheduleEntry,
    PointTransaction,
    UserMealSubscription,
)


class PointTransactionSerializer(serializers.ModelSerializer):
    tx_type_display = serializers.CharField(source='get_tx_type_display', read_only=True)

    class Meta:
        model = PointTransaction
        fields = ['id', 'tx_type', 'tx_type_display', 'points', 'balance_after', 'description', 'created_at']


class LoyaltyAccountSerializer(serializers.ModelSerializer):
    tier_display = serializers.CharField(source='get_tier_display', read_only=True)
    earn_multiplier = serializers.DecimalField(max_digits=4, decimal_places=2, read_only=True)
    next_tier = serializers.DictField(source='next_tier_info', read_only=True)
    transactions = serializers.SerializerMethodField()

    class Meta:
        model = LoyaltyAccount
        fields = ['points_balance', 'lifetime_points', 'tier', 'tier_display', 'earn_multiplier', 'next_tier', 'transactions']

    def get_transactions(self, obj):
        return PointTransactionSerializer(obj.transactions.all()[:20], many=True).data


class CouponSerializer(serializers.ModelSerializer):
    discount_type_display = serializers.CharField(source='get_discount_type_display', read_only=True)

    class Meta:
        model = Coupon
        fields = [
            'id', 'code', 'title', 'description', 'discount_type', 'discount_type_display',
            'discount_value', 'max_discount_amount', 'min_order_amount', 'valid_until',
        ]


class MealPlanSerializer(serializers.ModelSerializer):
    duration_display = serializers.CharField(source='get_duration_type_display', read_only=True)
    dietary_display = serializers.CharField(source='get_dietary_type_display', read_only=True)
    price_per_meal = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

    class Meta:
        model = MealPlan
        fields = [
            'id', 'name', 'slug', 'duration_type', 'duration_display', 'duration_days',
            'meals_per_day', 'total_meals', 'price', 'price_per_meal',
            'dietary_type', 'dietary_display', 'description', 'sample_menu_summary',
        ]


class MealScheduleEntrySerializer(serializers.ModelSerializer):
    class Meta:
        model = MealScheduleEntry
        fields = ['id', 'scheduled_date', 'meal_slot', 'dish_summary', 'status']


class UserMealSubscriptionSerializer(serializers.ModelSerializer):
    plan_detail = MealPlanSerializer(source='plan', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    schedule_entries = MealScheduleEntrySerializer(many=True, read_only=True)

    class Meta:
        model = UserMealSubscription
        fields = [
            'id', 'subscription_code', 'plan', 'plan_detail', 'start_date', 'end_date',
            'preferred_slot', 'delivery_notes', 'status', 'status_display',
            'meals_delivered', 'meals_remaining', 'total_paid_snapshot',
            'schedule_entries', 'created_at',
        ]
