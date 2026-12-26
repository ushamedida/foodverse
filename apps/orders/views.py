from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.accounts.forms import AddressForm
from apps.accounts.models import Address
from apps.core.models import RestaurantSettings
from apps.menu.models import MenuItem

from .models import CartItem, Order, Payment
from .services import (
    calculate_order_totals,
    create_order_from_cart,
    get_or_create_cart,
    process_sandbox_payment,
    transition_order_status,
)


def _is_ajax(request) -> bool:
    return request.headers.get('X-Requested-With') == 'XMLHttpRequest' or 'application/json' in request.headers.get('Accept', '')


@login_required
def cart_view(request):
    cart = get_or_create_cart(request.user)
    items = list(cart.items.select_related('menu_item', 'menu_item__category', 'rescue_listing'))
    restaurant = RestaurantSettings.get_solo()
    totals = calculate_order_totals(cart.subtotal, Order.OrderType.DELIVERY, restaurant)
    pickup_totals = calculate_order_totals(cart.subtotal, Order.OrderType.PICKUP, restaurant)

    return render(request, 'orders/cart.html', {
        'cart': cart,
        'items': items,
        'totals': totals,
        'pickup_totals': pickup_totals,
        'restaurant': restaurant,
    })


@login_required
@require_POST
def cart_add_view(request):
    menu_item_id = request.POST.get('menu_item_id')
    try:
        quantity = int(request.POST.get('quantity', 1))
    except ValueError:
        quantity = 1
    quantity = max(1, min(quantity, 25))
    instructions = request.POST.get('special_instructions', '').strip()[:200]

    item = get_object_or_404(MenuItem, pk=menu_item_id)
    if not item.is_available:
        msg = f'{item.name} is currently out of stock.'
        if _is_ajax(request):
            return JsonResponse({'ok': False, 'message': msg}, status=400)
        messages.error(request, msg)
        return redirect(request.META.get('HTTP_REFERER', 'menu:menu_list'))

    from apps.experience.services import validate_and_compute_customizations
    raw_option_ids = request.POST.getlist('option_ids')
    try:
        snapshot, summary, extra_price, signature = validate_and_compute_customizations(item, raw_option_ids)
    except ValidationError as exc:
        msg = ' '.join(exc.messages)
        if _is_ajax(request):
            return JsonResponse({'ok': False, 'message': msg}, status=400)
        messages.error(request, msg)
        return redirect(request.META.get('HTTP_REFERER', 'menu:menu_list'))

    cart = get_or_create_cart(request.user)
    ci, created = CartItem.objects.get_or_create(
        cart=cart,
        menu_item=item,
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

    cart_count = sum(i.quantity for i in cart.items.all())
    msg = f'Added {item.name} to your cart.'
    if _is_ajax(request):
        return JsonResponse({
            'ok': True,
            'message': msg,
            'cart_count': cart_count,
            'item_qty': ci.quantity,
            'subtotal': str(cart.subtotal),
        })
    messages.success(request, msg)
    return redirect(request.META.get('HTTP_REFERER', 'orders:cart'))


@login_required
@require_POST
def cart_update_view(request, item_id):
    cart = get_or_create_cart(request.user)
    ci = get_object_or_404(CartItem, pk=item_id, cart=cart)
    action = request.POST.get('action', '')

    if action == 'inc':
        max_qty = ci.rescue_listing.quantity_available if ci.rescue_listing_id and ci.rescue_listing else 50
        if ci.quantity + 1 > max_qty:
            messages.warning(request, f'Only {max_qty} available for this FoodRescue offer.')
        else:
            ci.quantity = ci.quantity + 1
            ci.save()
    elif action == 'dec':
        if ci.quantity <= 1:
            ci.delete()
        else:
            ci.quantity -= 1
            ci.save()
    else:
        try:
            qty = int(request.POST.get('quantity', ci.quantity))
        except ValueError:
            qty = ci.quantity
        if qty <= 0:
            ci.delete()
        else:
            ci.quantity = min(qty, 50)
            ci.save()

    if _is_ajax(request):
        cart.refresh_from_db()
        totals = calculate_order_totals(cart.subtotal, Order.OrderType.DELIVERY)
        return JsonResponse({
            'ok': True,
            'cart_count': cart.item_count,
            'totals': {k: str(v) for k, v in totals.items()},
        })
    return redirect('orders:cart')


@login_required
@require_POST
def cart_remove_view(request, item_id):
    cart = get_or_create_cart(request.user)
    ci = get_object_or_404(CartItem, pk=item_id, cart=cart)
    name = ci.menu_item.name
    ci.delete()
    messages.info(request, f'Removed {name} from cart.')
    return redirect('orders:cart')


@login_required
def checkout_view(request):
    from datetime import date as dt_date, timedelta
    from django.utils import timezone
    from apps.discovery.services import get_available_timeslots

    cart = get_or_create_cart(request.user)
    items = list(cart.items.select_related('menu_item', 'rescue_listing'))
    if not items:
        messages.warning(request, 'Your cart is empty. Browse our menu to add dishes.')
        return redirect('menu:menu_list')

    restaurant = RestaurantSettings.get_solo()
    addresses = list(request.user.addresses.all())
    delivery_totals = calculate_order_totals(cart.subtotal, Order.OrderType.DELIVERY, restaurant)
    pickup_totals = calculate_order_totals(cart.subtotal, Order.OrderType.PICKUP, restaurant)
    address_form = AddressForm(initial={
        'recipient_name': request.user.get_full_name() or request.user.username,
        'phone': request.user.phone,
    })

    # Time2Eat defaults (pre-fill from query param or session)
    today = timezone.localdate()
    default_date_str = request.GET.get('date') or request.session.get('time2eat_date') or today.isoformat()
    try:
        selected_date = dt_date.fromisoformat(default_date_str)
    except ValueError:
        selected_date = today
    schedule_mode = request.GET.get('schedule') == '1' or request.session.get('time2eat_enabled', False)
    selected_slot_id = request.GET.get('slot') or request.session.get('time2eat_slot_id') or ''
    date_options = [(today + timedelta(days=i)) for i in range(0, 7)]
    today_slots = get_available_timeslots(selected_date, Order.OrderType.DELIVERY)

    # Scan2Dine active table from session (if scanned)
    from apps.dining.models import DiningTable
    active_table = None
    active_table_id = request.session.get('dine_in_table_id')
    if active_table_id:
        active_table = DiningTable.objects.filter(pk=active_table_id, is_active=True).first()

    # Phase 5: RewardLoop balance & active coupons preview
    from apps.loyalty.models import Coupon
    from apps.loyalty.services import MAX_REDEEM_FRACTION, get_or_create_loyalty_account
    loyalty_account = get_or_create_loyalty_account(request.user)
    max_redeem_points = min(loyalty_account.points_balance, int(cart.subtotal * MAX_REDEEM_FRACTION))
    now_ts = timezone.now()
    available_coupons = Coupon.objects.filter(
        is_active=True, valid_from__lte=now_ts, valid_until__gte=now_ts
    ).order_by('min_order_amount')[:6]

    if request.method == 'POST':
        # Inline quick address save from checkout page
        if request.POST.get('action') == 'add_address':
            address_form = AddressForm(request.POST)
            if address_form.is_valid():
                addr = address_form.save(commit=False)
                addr.user = request.user
                addr.save()
                messages.success(request, 'New address saved and selected.')
                return redirect('orders:checkout')
        else:
            order_type = request.POST.get('order_type', Order.OrderType.DELIVERY)
            payment_method = request.POST.get('payment_method', Order.PaymentMethod.COD)
            address_id = request.POST.get('address_id') or None
            contact_name = request.POST.get('contact_name', '').strip()
            contact_phone = request.POST.get('contact_phone', '').strip()
            customer_notes = request.POST.get('customer_notes', '').strip()

            is_scheduled = request.POST.get('schedule_mode') == 'SCHEDULED'
            scheduled_date_obj = None
            time_slot_id_val = None
            if is_scheduled:
                try:
                    scheduled_date_obj = dt_date.fromisoformat(request.POST.get('scheduled_date', ''))
                except ValueError:
                    scheduled_date_obj = None
                try:
                    time_slot_id_val = int(request.POST.get('time_slot_id', 0)) or None
                except ValueError:
                    time_slot_id_val = None

            if order_type not in Order.OrderType.values:
                order_type = Order.OrderType.DELIVERY
            if payment_method not in Order.PaymentMethod.values:
                payment_method = Order.PaymentMethod.COD

            address = None
            if order_type == Order.OrderType.DELIVERY and address_id:
                address = Address.objects.filter(pk=address_id, user=request.user).first()

            coupon_code = request.POST.get('coupon_code', '').strip()
            try:
                redeem_points = max(0, int(request.POST.get('redeem_points', '0') or 0))
            except ValueError:
                redeem_points = 0

            try:
                order, payment = create_order_from_cart(
                    user=request.user,
                    order_type=order_type,
                    payment_method=payment_method,
                    address=address,
                    contact_name=contact_name,
                    contact_phone=contact_phone,
                    customer_notes=customer_notes,
                    is_scheduled=is_scheduled,
                    scheduled_date=scheduled_date_obj,
                    time_slot_id=time_slot_id_val,
                    dining_table=active_table if order_type == Order.OrderType.DINE_IN else None,
                    coupon_code=coupon_code,
                    redeem_points=redeem_points,
                )
            except ValidationError as exc:
                messages.error(request, ' '.join(exc.messages))
                return redirect('orders:checkout')

            # Clear Time2Eat session selection once placed
            for k in ('time2eat_date', 'time2eat_enabled', 'time2eat_slot_id'):
                request.session.pop(k, None)

            if payment_method == Order.PaymentMethod.ONLINE:
                return redirect('orders:payment_sandbox', order_number=order.order_number)

            messages.success(request, f'Order {order.order_number} placed successfully!')
            return redirect('orders:order_detail', order_number=order.order_number)

    return render(request, 'orders/checkout.html', {
        'cart': cart,
        'items': items,
        'addresses': addresses,
        'address_form': address_form,
        'delivery_totals': delivery_totals,
        'pickup_totals': pickup_totals,
        'restaurant': restaurant,
        'schedule_mode': schedule_mode,
        'selected_date': selected_date,
        'date_options': date_options,
        'today_slots': today_slots,
        'selected_slot_id': str(selected_slot_id),
        'active_table': active_table,
        'loyalty_account': loyalty_account,
        'max_redeem_points': max_redeem_points,
        'available_coupons': available_coupons,
    })


@login_required
def payment_sandbox_view(request, order_number):
    order = get_object_or_404(Order.objects.prefetch_related('items', 'payments'), order_number=order_number, user=request.user)
    if order.payment_method != Order.PaymentMethod.ONLINE:
        return redirect('orders:order_detail', order_number=order.order_number)
    if order.payment_status == Order.PaymentStatus.PAID:
        messages.info(request, 'This order has already been paid.')
        return redirect('orders:order_detail', order_number=order.order_number)

    payment = order.payments.first()

    if request.method == 'POST':
        action = request.POST.get('outcome', '')
        if action == 'switch_cod':
            order.payment_method = Order.PaymentMethod.COD
            order.payment_status = Order.PaymentStatus.PENDING
            order.save(update_fields=['payment_method', 'payment_status', 'updated_at'])
            Payment.objects.create(
                order=order,
                gateway=Payment.Gateway.COD,
                amount=order.total_amount,
                status=Payment.Status.PENDING,
                raw_response={'switched_from': 'sandbox_online'},
            )
            messages.success(request, 'Switched to Cash on Delivery.')
            return redirect('orders:order_detail', order_number=order.order_number)

        outcome = 'success' if action == 'success' else 'failed'
        try:
            process_sandbox_payment(order=order, outcome=outcome)
        except ValidationError as exc:
            messages.error(request, ' '.join(exc.messages))
            return redirect('orders:payment_sandbox', order_number=order.order_number)

        if outcome == 'success':
            messages.success(request, f'Sandbox payment confirmed for {order.order_number}!')
            return redirect('orders:order_detail', order_number=order.order_number)
        messages.error(request, 'Payment failed (simulated). Retry or switch to Cash on Delivery.')

    return render(request, 'orders/payment_sandbox.html', {
        'order': order,
        'payment': payment,
    })


@login_required
def order_detail_view(request, order_number):
    qs = Order.objects.select_related('user').prefetch_related('items__menu_item', 'status_history__changed_by', 'payments')
    if request.user.is_restaurant_staff:
        order = get_object_or_404(qs, order_number=order_number)
    else:
        order = get_object_or_404(qs, order_number=order_number, user=request.user)

    steps = order.tracking_steps
    step_codes = [s[0] for s in steps]
    current_idx = step_codes.index(order.status) if order.status in step_codes else -1

    return render(request, 'orders/order_detail.html', {
        'order': order,
        'steps': steps,
        'current_idx': current_idx,
        'payment': order.payments.first(),
    })


@login_required
@require_POST
def cancel_order_view(request, order_number):
    order = get_object_or_404(Order, order_number=order_number, user=request.user)
    try:
        transition_order_status(
            order=order,
            new_status=Order.Status.CANCELLED,
            actor=request.user,
            note='Cancelled by customer before confirmation.',
        )
        messages.info(request, f'Order {order.order_number} has been cancelled.')
    except ValidationError as exc:
        messages.error(request, ' '.join(exc.messages))
    return redirect('orders:order_detail', order_number=order.order_number)


@login_required
@require_POST
def reorder_view(request, order_number):
    order = get_object_or_404(Order.objects.prefetch_related('items__menu_item'), order_number=order_number, user=request.user)
    cart = get_or_create_cart(request.user)
    added = 0
    skipped = []

    for oi in order.items.all():
        if oi.menu_item and oi.menu_item.is_available:
            ci, created = CartItem.objects.get_or_create(
                cart=cart,
                menu_item=oi.menu_item,
                rescue_listing=None,
                defaults={'quantity': oi.quantity, 'special_instructions': oi.special_instructions},
            )
            if not created:
                ci.quantity = min(ci.quantity + oi.quantity, 50)
                ci.save()
            added += 1
        else:
            skipped.append(oi.item_name_snapshot)

    if added:
        messages.success(request, f'Added {added} item(s) from {order.order_number} back to your cart.')
    if skipped:
        messages.warning(request, f"Skipped unavailable item(s): {', '.join(skipped)}.")
    return redirect('orders:cart')


@login_required
def order_history_view(request):
    status_filter = request.GET.get('status', '').strip().upper()
    orders = Order.objects.filter(user=request.user).prefetch_related('items')
    if status_filter in Order.Status.values:
        orders = orders.filter(status=status_filter)

    return render(request, 'orders/order_history.html', {
        'orders': orders,
        'status_filter': status_filter,
        'status_choices': Order.Status.choices,
    })
