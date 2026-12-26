from datetime import date as dt_date, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.accounts.models import Address

from .models import Coupon, LoyaltyAccount, MealPlan, UserMealSubscription
from .services import (
    get_or_create_loyalty_account,
    pause_meal_subscription,
    resume_meal_subscription,
    subscribe_to_meal_plan,
)


@login_required
def rewards_view(request):
    """Module 11: RewardLoop wallet, tier progress, coupons, and ledger."""
    account = get_or_create_loyalty_account(request.user)
    transactions = account.transactions.all()[:30]
    now = timezone.now()
    coupons = Coupon.objects.filter(is_active=True, valid_from__lte=now, valid_until__gte=now).order_by('min_order_amount')
    next_tier = account.next_tier_info
    progress_pct = 100
    if next_tier['needed'] > 0 and next_tier['target'] > 0:
        progress_pct = min(99, int((account.lifetime_points / next_tier['target']) * 100))

    tiers = [
        ('Bronze', 0, '1.0x', 'Earn 1 pt per ₹20 spent'),
        ('Silver', 500, '1.25x', '25% bonus points + early Rescue deals'),
        ('Gold', 1500, '1.5x', '50% bonus points + birthday surprise'),
        ('Platinum', 3500, '2.0x', 'Double points + priority kitchen prep'),
    ]

    return render(request, 'loyalty/rewards.html', {
        'account': account,
        'transactions': transactions,
        'coupons': coupons,
        'next_tier': next_tier,
        'progress_pct': progress_pct,
        'tiers': tiers,
    })


def mealpass_view(request):
    """Module 12: MealPass weekly & monthly subscriptions with pause/resume."""
    plans = MealPlan.objects.filter(is_active=True)
    tomorrow = timezone.localdate() + timedelta(days=1)

    if request.method == 'POST':
        if not request.user.is_authenticated:
            messages.warning(request, 'Please sign in to subscribe to MealPass.')
            return redirect('accounts:login')
        plan = get_object_or_404(MealPlan, pk=request.POST.get('plan_id'), is_active=True)
        try:
            start_date = dt_date.fromisoformat(request.POST.get('start_date', tomorrow.isoformat()))
        except ValueError:
            messages.error(request, 'Invalid start date.')
            return redirect('loyalty:mealpass')
        addr_id = request.POST.get('address_id') or None
        addr = Address.objects.filter(pk=addr_id, user=request.user).first() if addr_id else None
        try:
            sub = subscribe_to_meal_plan(
                user=request.user,
                plan=plan,
                start_date=start_date,
                preferred_slot=request.POST.get('preferred_slot', 'LUNCH'),
                delivery_address=addr,
                delivery_notes=request.POST.get('delivery_notes', ''),
            )
            messages.success(request, f'Subscribed! MealPass {sub.subscription_code} is now active.')
            return redirect('loyalty:mealpass')
        except ValidationError as exc:
            messages.error(request, ' '.join(exc.messages))

    my_subs = []
    addresses = []
    if request.user.is_authenticated:
        my_subs = list(
            UserMealSubscription.objects.filter(user=request.user)
            .select_related('plan')
            .prefetch_related('schedule_entries')
        )
        addresses = list(request.user.addresses.all())

    return render(request, 'loyalty/mealpass.html', {
        'plans': plans,
        'my_subs': my_subs,
        'addresses': addresses,
        'tomorrow_iso': tomorrow.isoformat(),
    })


@login_required
@require_POST
def mealpass_toggle_pause(request, pk):
    sub = get_object_or_404(UserMealSubscription, pk=pk, user=request.user)
    action = request.POST.get('action', '')
    try:
        if action == 'pause':
            pause_meal_subscription(sub)
            messages.info(request, f'MealPass {sub.subscription_code} paused. Remaining meals are safely held.')
        elif action == 'resume':
            resume_meal_subscription(sub)
            messages.success(request, f'MealPass {sub.subscription_code} resumed starting tomorrow!')
    except ValidationError as exc:
        messages.error(request, ' '.join(exc.messages))
    return redirect('loyalty:mealpass')
