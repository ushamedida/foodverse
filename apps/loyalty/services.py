from datetime import date, timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.core.models import Notification

from .models import (
    Coupon,
    CouponUsage,
    LoyaltyAccount,
    MealPlan,
    MealScheduleEntry,
    PointTransaction,
    UserMealSubscription,
)

# Earn 1 base point per ₹20 spent (multiplied by tier: Bronze 1x, Silver 1.25x, Gold 1.5x, Platinum 2x)
RUPEES_PER_POINT_EARNED = Decimal('20.00')
MAX_REDEEM_FRACTION = Decimal('0.25')  # Redeem up to 25% of order subtotal in points

SAMPLE_ROTATION = {
    'VEG': [
        'Paneer Lababdar + 2 Roti + Jeera Rice',
        'Dal Makhani + Garlic Naan + Salad',
        'Subz Royal Dum Biryani + Raita',
        'Mysore Masala Dosa + Sambar & Chutney',
        'Kolhapuri Veg Kadhai + 2 Roti + Chaas',
        'Smoked Paneer Tikka Bowl + Mint Chutney',
        'Ghee Podi Idli Bites + Sweet Gulab Jamun',
    ],
    'NON_VEG': [
        'Signature Butter Chicken + 2 Roti + Rice',
        'Hyderabadi Dum Chicken Biryani + Raita',
        'Chicken Malai Kebab Bowl + Garlic Naan',
        'Egg Pepper Roast Biryani + Chaas',
        'Signature Butter Chicken + Cheese Kulcha',
        'Chef Chicken Curry + 2 Tandoori Roti',
        'Hyderabadi Biryani Feast + Gulab Jamun',
    ],
    'MIXED': [
        'Signature Butter Chicken + 2 Roti + Rice',
        'Paneer Lababdar + Garlic Naan + Salad',
        'Hyderabadi Dum Chicken Biryani + Raita',
        'Mysore Masala Dosa + Sambar & Chutney',
        'Dal Makhani Overnight + 2 Roti + Chaas',
        'Chicken Malai Kebab + Mint Chutney Bowl',
        'Subz Royal Dum Biryani + Gulab Jamun',
    ],
}


def get_or_create_loyalty_account(user) -> LoyaltyAccount:
    acc, _ = LoyaltyAccount.objects.get_or_create(user=user)
    return acc


def validate_coupon_for_order(code: str, user, subtotal: Decimal) -> tuple[Coupon, Decimal]:
    """Validate coupon strictly server-side and return (coupon, discount_amount)."""
    clean = (code or '').strip().upper()
    if not clean:
        raise ValidationError('Please enter a coupon code.')

    coupon = Coupon.objects.filter(code=clean, is_active=True).first()
    if not coupon:
        raise ValidationError(f'Coupon "{clean}" is invalid or no longer active.')

    now = timezone.now()
    if now < coupon.valid_from or now > coupon.valid_until:
        raise ValidationError(f'Coupon "{clean}" has expired or is not active yet.')

    if subtotal < coupon.min_order_amount:
        raise ValidationError(
            f'Coupon "{clean}" requires a minimum order subtotal of ₹{coupon.min_order_amount:.0f}.'
        )

    if coupon.used_count >= coupon.usage_limit:
        raise ValidationError(f'Coupon "{clean}" has reached its maximum usage limit.')

    user_uses = CouponUsage.objects.filter(coupon=coupon, user=user).count()
    if user_uses >= coupon.per_user_limit:
        raise ValidationError(f'You have already used coupon "{clean}" the maximum number of times.')

    if coupon.discount_type == Coupon.DiscountType.PERCENT:
        discount = (subtotal * coupon.discount_value / Decimal('100')).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
        if coupon.max_discount_amount is not None:
            discount = min(discount, coupon.max_discount_amount)
    else:
        discount = coupon.discount_value

    discount = min(discount, subtotal).quantize(Decimal('0.01'), rounding=ROUND_HALF_UP)
    return coupon, discount


def validate_points_redemption(user, requested_points: int, subtotal_after_coupon: Decimal) -> tuple[LoyaltyAccount, int, Decimal]:
    """Validate RewardLoop points redemption (1 pt = ₹1, capped at 25% of remaining subtotal)."""
    acc = LoyaltyAccount.objects.select_for_update().get_or_create(user=user)[0]
    pts = max(0, int(requested_points or 0))
    if pts == 0:
        return acc, 0, Decimal('0.00')

    if pts > acc.points_balance:
        raise ValidationError(f'You only have {acc.points_balance} RewardLoop points available.')

    max_redeemable = int((subtotal_after_coupon * MAX_REDEEM_FRACTION))
    if pts > max_redeemable:
        raise ValidationError(f'You can redeem up to {max_redeemable} points (25% of subtotal) on this order.')

    return acc, pts, Decimal(pts).quantize(Decimal('0.01'))


@transaction.atomic
def debit_redeemed_points(acc: LoyaltyAccount, points: int, order):
    if points <= 0:
        return
    acc = LoyaltyAccount.objects.select_for_update().get(pk=acc.pk)
    acc.points_balance = max(0, acc.points_balance - points)
    acc.save(update_fields=['points_balance', 'updated_at'])
    PointTransaction.objects.create(
        account=acc,
        tx_type=PointTransaction.TxType.REDEEM,
        points=-points,
        balance_after=acc.points_balance,
        order=order,
        description=f'Redeemed on Order {order.order_number}',
    )


@transaction.atomic
def refund_points_for_order(order):
    """Restore any redeemed points if an order is cancelled or rejected."""
    if not getattr(order, 'points_redeemed', 0):
        return
    already_refunded = PointTransaction.objects.filter(order=order, tx_type=PointTransaction.TxType.REFUND).exists()
    if already_refunded:
        return
    acc = LoyaltyAccount.objects.select_for_update().get_or_create(user=order.user)[0]
    acc.points_balance += order.points_redeemed
    acc.save(update_fields=['points_balance', 'updated_at'])
    PointTransaction.objects.create(
        account=acc,
        tx_type=PointTransaction.TxType.REFUND,
        points=order.points_redeemed,
        balance_after=acc.points_balance,
        order=order,
        description=f'Restored points from cancelled/rejected Order {order.order_number}',
    )


@transaction.atomic
def award_points_for_completed_order(order) -> int:
    """Award loyalty points once an order reaches COMPLETED (idempotent)."""
    already_earned = PointTransaction.objects.filter(order=order, tx_type=PointTransaction.TxType.EARN).exists()
    if already_earned:
        return 0
    acc = LoyaltyAccount.objects.select_for_update().get_or_create(user=order.user)[0]
    base_pts = int(order.total_amount / RUPEES_PER_POINT_EARNED)
    earned = max(1, int((Decimal(base_pts) * acc.earn_multiplier).quantize(Decimal('1'), rounding=ROUND_HALF_UP)))

    old_tier = acc.tier
    acc.points_balance += earned
    acc.lifetime_points += earned
    acc.sync_tier()
    acc.save(update_fields=['points_balance', 'lifetime_points', 'tier', 'updated_at'])

    PointTransaction.objects.create(
        account=acc,
        tx_type=PointTransaction.TxType.EARN,
        points=earned,
        balance_after=acc.points_balance,
        order=order,
        description=f'Earned on completed Order {order.order_number} ({acc.earn_multiplier}x {acc.tier})',
    )

    msg = f'You earned +{earned} RewardLoop points on Order {order.order_number}! Balance: {acc.points_balance} pts.'
    if acc.tier != old_tier:
        msg += f' Congratulations — upgraded to {acc.get_tier_display()} tier!'
    Notification.objects.create(
        user=order.user,
        notif_type=Notification.NotificationType.REWARD,
        title=f'+{earned} RewardLoop Points!',
        message=msg,
        link_url='/loyalty/rewards/',
    )
    return earned


@transaction.atomic
def subscribe_to_meal_plan(
    *,
    user,
    plan: MealPlan,
    start_date: date,
    preferred_slot: str = 'LUNCH',
    delivery_address=None,
    delivery_notes: str = '',
) -> UserMealSubscription:
    today = timezone.localdate()
    if start_date < today:
        raise ValidationError('Subscription start date cannot be in the past.')
    if start_date > today + timedelta(days=30):
        raise ValidationError('Start date can be at most 30 days from today.')

    end_date = start_date + timedelta(days=plan.duration_days - 1)
    sub = UserMealSubscription.objects.create(
        user=user,
        plan=plan,
        start_date=start_date,
        end_date=end_date,
        preferred_slot=preferred_slot,
        delivery_address=delivery_address,
        delivery_notes=delivery_notes.strip(),
        status=UserMealSubscription.Status.ACTIVE,
        meals_delivered=0,
        meals_remaining=plan.total_meals,
        total_paid_snapshot=plan.price,
    )

    rotation = SAMPLE_ROTATION.get(plan.dietary_type, SAMPLE_ROTATION['VEG'])
    created_count = 0
    for day_offset in range(plan.duration_days):
        d = start_date + timedelta(days=day_offset)
        slots = ['LUNCH', 'DINNER'] if plan.meals_per_day >= 2 else [preferred_slot]
        for s_idx, slot in enumerate(slots):
            if created_count >= plan.total_meals:
                break
            MealScheduleEntry.objects.create(
                subscription=sub,
                scheduled_date=d,
                meal_slot=slot,
                dish_summary=rotation[(day_offset + s_idx) % len(rotation)],
                status=MealScheduleEntry.Status.SCHEDULED,
            )
            created_count += 1

    Notification.objects.create(
        user=user,
        notif_type=Notification.NotificationType.SYSTEM,
        title=f'MealPass Active — {sub.subscription_code}',
        message=f'Your {plan.name} ({plan.total_meals} meals) starts on {start_date.strftime("%b %d")}. You can pause/resume anytime!',
        link_url='/loyalty/mealpass/',
    )
    return sub


@transaction.atomic
def pause_meal_subscription(sub: UserMealSubscription) -> UserMealSubscription:
    if sub.status != UserMealSubscription.Status.ACTIVE:
        raise ValidationError('Only active subscriptions can be paused.')
    sub.status = UserMealSubscription.Status.PAUSED
    sub.paused_at = timezone.now()
    sub.save(update_fields=['status', 'paused_at', 'updated_at'])
    sub.schedule_entries.filter(status=MealScheduleEntry.Status.SCHEDULED).update(status=MealScheduleEntry.Status.PAUSED)
    return sub


@transaction.atomic
def resume_meal_subscription(sub: UserMealSubscription) -> UserMealSubscription:
    if sub.status != UserMealSubscription.Status.PAUSED:
        raise ValidationError('Only paused subscriptions can be resumed.')
    today = timezone.localdate()
    paused_entries = list(sub.schedule_entries.filter(status=MealScheduleEntry.Status.PAUSED).order_by('scheduled_date', 'meal_slot'))
    new_start = today + timedelta(days=1)
    for idx, entry in enumerate(paused_entries):
        entry.scheduled_date = new_start + timedelta(days=idx // max(1, sub.plan.meals_per_day))
        entry.status = MealScheduleEntry.Status.SCHEDULED
        entry.save(update_fields=['scheduled_date', 'status'])
    if paused_entries:
        sub.end_date = paused_entries[-1].scheduled_date
    sub.status = UserMealSubscription.Status.ACTIVE
    sub.paused_at = None
    sub.save(update_fields=['status', 'paused_at', 'end_date', 'updated_at'])
    return sub
