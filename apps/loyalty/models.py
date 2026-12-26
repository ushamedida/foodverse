import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.models import TimeStampedModel


class LoyaltyAccount(TimeStampedModel):
    """
    Module 11 — RewardLoop: Per-customer points wallet & membership tier.
    1 Loyalty Point = ₹1 redemption value (server-validated).
    """

    class Tier(models.TextChoices):
        BRONZE = 'BRONZE', 'Bronze'
        SILVER = 'SILVER', 'Silver'
        GOLD = 'GOLD', 'Gold'
        PLATINUM = 'PLATINUM', 'Platinum'

    TIER_THRESHOLDS = [
        (3500, Tier.PLATINUM, Decimal('2.0')),
        (1500, Tier.GOLD, Decimal('1.5')),
        (500, Tier.SILVER, Decimal('1.25')),
        (0, Tier.BRONZE, Decimal('1.0')),
    ]

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='loyalty_account'
    )
    points_balance = models.PositiveIntegerField(default=0)
    lifetime_points = models.PositiveIntegerField(default=0)
    tier = models.CharField(max_length=12, choices=Tier.choices, default=Tier.BRONZE, db_index=True)

    class Meta:
        db_table = 'loyalty_accounts'
        constraints = [
            models.CheckConstraint(condition=Q(points_balance__gte=0), name='chk_loyalty_bal_nonneg'),
        ]

    def __str__(self):
        return f'{self.user} — {self.tier} ({self.points_balance} pts)'

    @property
    def earn_multiplier(self) -> Decimal:
        for _, t, mult in self.TIER_THRESHOLDS:
            if self.tier == t:
                return mult
        return Decimal('1.0')

    @property
    def next_tier_info(self) -> dict:
        for threshold, t, mult in reversed(self.TIER_THRESHOLDS):
            if self.lifetime_points < threshold:
                return {'name': t.label, 'target': threshold, 'needed': threshold - self.lifetime_points}
        return {'name': 'Max Tier', 'target': self.lifetime_points, 'needed': 0}

    def sync_tier(self):
        for threshold, t, _ in self.TIER_THRESHOLDS:
            if self.lifetime_points >= threshold:
                self.tier = t
                break


class PointTransaction(TimeStampedModel):
    """Immutable ledger of every RewardLoop point credit/debit."""

    class TxType(models.TextChoices):
        EARN = 'EARN', 'Order Earned'
        REDEEM = 'REDEEM', 'Order Redeemed'
        BONUS = 'BONUS', 'Bonus Points'
        REFUND = 'REFUND', 'Refunded Points'

    account = models.ForeignKey(LoyaltyAccount, on_delete=models.CASCADE, related_name='transactions')
    tx_type = models.CharField(max_length=10, choices=TxType.choices, db_index=True)
    points = models.IntegerField(help_text='Positive for credits, negative for redemptions.')
    balance_after = models.PositiveIntegerField()
    order = models.ForeignKey(
        'orders.Order', on_delete=models.SET_NULL, null=True, blank=True, related_name='point_transactions'
    )
    description = models.CharField(max_length=255)

    class Meta:
        db_table = 'loyalty_point_transactions'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.account.user}: {self.points:+} pts ({self.tx_type})'


class Coupon(TimeStampedModel):
    """Server-validated promo coupons."""

    class DiscountType(models.TextChoices):
        PERCENT = 'PERCENT', 'Percentage Off'
        FLAT = 'FLAT', 'Flat ₹ Off'

    code = models.CharField(max_length=32, unique=True, db_index=True)
    title = models.CharField(max_length=120)
    description = models.CharField(max_length=255, blank=True, default='')
    discount_type = models.CharField(max_length=10, choices=DiscountType.choices, default=DiscountType.PERCENT)
    discount_value = models.DecimalField(
        max_digits=8, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))]
    )
    max_discount_amount = models.DecimalField(
        max_digits=8, decimal_places=2, null=True, blank=True,
        help_text='Optional cap for percentage discounts.',
    )
    min_order_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    valid_from = models.DateTimeField(default=timezone.now)
    valid_until = models.DateTimeField()
    usage_limit = models.PositiveIntegerField(default=500)
    used_count = models.PositiveIntegerField(default=0)
    per_user_limit = models.PositiveIntegerField(default=3)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = 'loyalty_coupons'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.code} ({self.title})'

    def save(self, *args, **kwargs):
        self.code = self.code.strip().upper()
        super().save(*args, **kwargs)


class CouponUsage(TimeStampedModel):
    coupon = models.ForeignKey(Coupon, on_delete=models.CASCADE, related_name='usages')
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='coupon_usages')
    order = models.ForeignKey('orders.Order', on_delete=models.CASCADE, related_name='coupon_usages')
    discount_applied = models.DecimalField(max_digits=10, decimal_places=2)

    class Meta:
        db_table = 'loyalty_coupon_usages'


class MealPlan(TimeStampedModel):
    """
    Module 12 — MealPass: Weekly & monthly recurring meal subscription plans.
    """

    class DurationType(models.TextChoices):
        WEEKLY = 'WEEKLY', 'Weekly (7 Days)'
        MONTHLY = 'MONTHLY', 'Monthly (30 Days)'

    class DietaryType(models.TextChoices):
        VEG = 'VEG', 'Pure Veg'
        NON_VEG = 'NON_VEG', 'Non-Veg'
        MIXED = 'MIXED', 'Chef Mixed (Veg + Non-Veg)'

    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True)
    duration_type = models.CharField(max_length=12, choices=DurationType.choices, default=DurationType.WEEKLY)
    duration_days = models.PositiveSmallIntegerField(default=7)
    meals_per_day = models.PositiveSmallIntegerField(default=1)
    total_meals = models.PositiveSmallIntegerField(default=7)
    price = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal('1.00'))]
    )
    dietary_type = models.CharField(max_length=10, choices=DietaryType.choices, default=DietaryType.VEG)
    description = models.TextField()
    sample_menu_summary = models.TextField(help_text='Sample weekly rotation highlights.')
    is_active = models.BooleanField(default=True, db_index=True)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = 'loyalty_meal_plans'
        ordering = ['display_order', 'price']

    def __str__(self):
        return f'{self.name} (₹{self.price})'

    @property
    def price_per_meal(self) -> Decimal:
        if self.total_meals <= 0:
            return self.price
        return (self.price / Decimal(self.total_meals)).quantize(Decimal('0.01'))


class UserMealSubscription(TimeStampedModel):
    """Customer's MealPass subscription with pause/resume lifecycle."""

    class Status(models.TextChoices):
        ACTIVE = 'ACTIVE', 'Active'
        PAUSED = 'PAUSED', 'Paused'
        COMPLETED = 'COMPLETED', 'Completed'
        CANCELLED = 'CANCELLED', 'Cancelled'

    subscription_code = models.CharField(max_length=24, unique=True, db_index=True, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='meal_subscriptions'
    )
    plan = models.ForeignKey(MealPlan, on_delete=models.PROTECT, related_name='subscriptions')
    start_date = models.DateField()
    end_date = models.DateField()
    preferred_slot = models.CharField(max_length=20, default='LUNCH')
    delivery_address = models.ForeignKey(
        'accounts.Address', on_delete=models.SET_NULL, null=True, blank=True, related_name='meal_subscriptions'
    )
    delivery_notes = models.CharField(max_length=255, blank=True, default='')
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    meals_delivered = models.PositiveSmallIntegerField(default=0)
    meals_remaining = models.PositiveSmallIntegerField(default=0)
    total_paid_snapshot = models.DecimalField(max_digits=10, decimal_places=2)
    paused_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'loyalty_user_subscriptions'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.subscription_code} — {self.plan.name} ({self.status})'

    def save(self, *args, **kwargs):
        if not self.subscription_code:
            self.subscription_code = f"MP-{timezone.now().strftime('%y%m%d')}-{uuid.uuid4().hex[:5].upper()}"
        if not self.total_paid_snapshot and self.plan_id:
            self.total_paid_snapshot = self.plan.price
        super().save(*args, **kwargs)


class MealScheduleEntry(models.Model):
    """Individual scheduled meal row inside a MealPass subscription."""

    class Status(models.TextChoices):
        SCHEDULED = 'SCHEDULED', 'Scheduled'
        PAUSED = 'PAUSED', 'Paused'
        DELIVERED = 'DELIVERED', 'Delivered'
        SKIPPED = 'SKIPPED', 'Skipped'

    subscription = models.ForeignKey(
        UserMealSubscription, on_delete=models.CASCADE, related_name='schedule_entries'
    )
    scheduled_date = models.DateField(db_index=True)
    meal_slot = models.CharField(max_length=12, default='LUNCH')
    dish_summary = models.CharField(max_length=180)
    status = models.CharField(max_length=12, choices=Status.choices, default=Status.SCHEDULED)

    class Meta:
        db_table = 'loyalty_meal_schedule'
        ordering = ['scheduled_date', 'meal_slot']

    def __str__(self):
        return f'{self.subscription.subscription_code} {self.scheduled_date} {self.meal_slot}'
