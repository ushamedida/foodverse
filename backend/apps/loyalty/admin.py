from django.contrib import admin

from .models import (
    Coupon,
    CouponUsage,
    LoyaltyAccount,
    MealPlan,
    MealScheduleEntry,
    PointTransaction,
    UserMealSubscription,
)


@admin.register(LoyaltyAccount)
class LoyaltyAccountAdmin(admin.ModelAdmin):
    list_display = ('user', 'tier', 'points_balance', 'lifetime_points', 'updated_at')
    list_filter = ('tier',)


@admin.register(PointTransaction)
class PointTransactionAdmin(admin.ModelAdmin):
    list_display = ('account', 'tx_type', 'points', 'balance_after', 'order', 'created_at')
    list_filter = ('tx_type',)


@admin.register(Coupon)
class CouponAdmin(admin.ModelAdmin):
    list_display = ('code', 'title', 'discount_type', 'discount_value', 'min_order_amount', 'used_count', 'usage_limit', 'is_active')
    list_filter = ('discount_type', 'is_active')
    list_editable = ('is_active',)


@admin.register(CouponUsage)
class CouponUsageAdmin(admin.ModelAdmin):
    list_display = ('coupon', 'user', 'order', 'discount_applied', 'created_at')


@admin.register(MealPlan)
class MealPlanAdmin(admin.ModelAdmin):
    list_display = ('name', 'duration_type', 'total_meals', 'dietary_type', 'price', 'is_active')
    list_filter = ('duration_type', 'dietary_type', 'is_active')
    prepopulated_fields = {'slug': ('name',)}


class MealScheduleInline(admin.TabularInline):
    model = MealScheduleEntry
    extra = 0


@admin.register(UserMealSubscription)
class UserMealSubscriptionAdmin(admin.ModelAdmin):
    list_display = ('subscription_code', 'user', 'plan', 'status', 'start_date', 'end_date', 'meals_remaining')
    list_filter = ('status', 'plan')
    inlines = [MealScheduleInline]
