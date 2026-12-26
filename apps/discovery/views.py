from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from datetime import date as dt_date, timedelta
from decimal import Decimal
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.menu.models import Category, MenuItem
from apps.orders.models import CartItem, Order
from apps.orders.services import get_or_create_cart

from .models import FoodRescueListing, MysteryMealLog
from .services import get_active_rescue_listings, get_available_timeslots, pick_mystery_meal


def mystery_meal_view(request):
    """Module 2: MysteryMeal surprise dish picker."""
    categories = Category.objects.filter(is_active=True)
    picked_item = None
    picked_log = None
    max_budget = request.GET.get('max_budget', '350')
    dietary = request.GET.get('dietary', '')
    spice = request.GET.get('spice', '')
    category_slug = request.GET.get('category', '')

    if request.method == 'POST':
        max_budget = request.POST.get('max_budget', '350')
        dietary = request.POST.get('dietary', '').upper()
        spice = request.POST.get('spice', '').upper()
        category_slug = request.POST.get('category', '')
        exclude_raw = request.POST.get('exclude_id', '')
        exclude_ids = [int(exclude_raw)] if exclude_raw.isdigit() else []

        try:
            budget_dec = Decimal(max_budget)
            if budget_dec <= 0:
                raise ValueError()
        except Exception:
            messages.error(request, 'Please enter a valid positive budget.')
            budget_dec = Decimal('350')

        try:
            picked_item, picked_log = pick_mystery_meal(
                max_budget=budget_dec,
                dietary=dietary,
                spice=spice,
                category_slug=category_slug,
                user=request.user,
                exclude_ids=exclude_ids,
            )
        except ValidationError as exc:
            messages.warning(request, ' '.join(exc.messages))

    recent_picks = []
    if request.user.is_authenticated:
        recent_picks = MysteryMealLog.objects.filter(user=request.user).select_related('menu_item')[:6]

    return render(request, 'discovery/mystery_meal.html', {
        'categories': categories,
        'dietary_choices': MenuItem.DietaryType.choices,
        'spice_choices': MenuItem.SpiceLevel.choices,
        'picked_item': picked_item,
        'picked_log': picked_log,
        'max_budget': max_budget,
        'dietary': dietary,
        'spice': spice,
        'category_slug': category_slug,
        'recent_picks': recent_picks,
    })


def food_rescue_view(request):
    """Module 3: FoodRescue discounted surplus listings with live countdowns."""
    listings = get_active_rescue_listings()
    total_saved_options = sum(l.quantity_available for l in listings)
    return render(request, 'discovery/food_rescue.html', {
        'listings': listings,
        'total_saved_options': total_saved_options,
    })


@login_required
@require_POST
def claim_food_rescue_view(request, pk):
    listing = get_object_or_404(FoodRescueListing.objects.select_related('menu_item'), pk=pk)
    try:
        qty = int(request.POST.get('quantity', 1))
    except ValueError:
        qty = 1
    qty = max(1, qty)

    if not listing.is_orderable:
        messages.error(request, 'Sorry, this FoodRescue deal has expired or sold out.')
        return redirect('discovery:food_rescue')

    cart = get_or_create_cart(request.user)
    existing = CartItem.objects.filter(cart=cart, rescue_listing=listing).first()
    new_qty = (existing.quantity if existing else 0) + qty

    if new_qty > listing.quantity_available:
        messages.warning(request, f'Only {listing.quantity_available} portion(s) remaining in this FoodRescue batch.')
        return redirect('discovery:food_rescue')

    if existing:
        existing.quantity = new_qty
        existing.save()
    else:
        CartItem.objects.create(
            cart=cart,
            menu_item=listing.menu_item,
            rescue_listing=listing,
            quantity=qty,
            special_instructions='FoodRescue Surplus Deal',
        )

    messages.success(request, f'Reserved {qty}× {listing.menu_item.name} at ₹{listing.rescue_price} (Saved ₹{listing.savings_amount * qty})!')
    return redirect('orders:cart')


def time2eat_view(request):
    """Module 4: Time2Eat advance order scheduler & slot selector."""
    today = timezone.localdate()
    date_str = request.GET.get('date') or today.isoformat()
    order_type = request.GET.get('order_type', Order.OrderType.DELIVERY).upper()
    if order_type not in (Order.OrderType.DELIVERY, Order.OrderType.PICKUP):
        order_type = Order.OrderType.DELIVERY

    try:
        selected_date = dt_date.fromisoformat(date_str)
    except ValueError:
        selected_date = today

    if selected_date < today:
        selected_date = today

    if request.method == 'POST':
        chosen_date = request.POST.get('date', today.isoformat())
        slot_id = request.POST.get('slot_id', '')
        request.session['time2eat_enabled'] = True
        request.session['time2eat_date'] = chosen_date
        request.session['time2eat_slot_id'] = slot_id
        messages.success(request, f'Time2Eat slot saved for {chosen_date}! Add dishes to your cart or proceed to checkout.')
        if request.user.is_authenticated and request.user.cart.items.exists() if hasattr(request.user, 'cart') else False:
            return redirect('orders:checkout')
        return redirect('menu:menu_list')

    date_options = [today + timedelta(days=i) for i in range(0, 7)]
    slots = get_available_timeslots(selected_date, order_type)
    scheduled_orders = []
    if request.user.is_authenticated:
        scheduled_orders = Order.objects.filter(user=request.user, is_scheduled=True).order_by('scheduled_for')[:5]

    return render(request, 'discovery/time2eat.html', {
        'selected_date': selected_date,
        'order_type': order_type,
        'date_options': date_options,
        'slots': slots,
        'scheduled_orders': scheduled_orders,
    })
