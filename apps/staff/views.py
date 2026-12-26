from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.db.models import Sum
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.http import require_POST

from apps.core.models import Notification, RestaurantSettings, SupportTicket
from apps.menu.models import MenuItem
from apps.orders.models import Order
from apps.orders.services import transition_order_status


def staff_required(view_func):
    """Restrict view strictly to restaurant staff and admins."""
    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not request.user.is_restaurant_staff:
            messages.error(request, 'Access restricted to FOODVERSE restaurant staff.')
            return redirect('core:home')
        return view_func(request, *args, **kwargs)
    return _wrapped


@staff_required
def dashboard_view(request):
    """Simple, fast staff order-processing screen."""
    status_filter = request.GET.get('status', 'ACTIVE').upper()
    orders_qs = Order.objects.select_related('user').prefetch_related('items', 'payments')

    if status_filter == 'ACTIVE':
        orders = orders_qs.filter(
            status__in=[
                Order.Status.PLACED,
                Order.Status.CONFIRMED,
                Order.Status.PREPARING,
                Order.Status.READY,
                Order.Status.OUT_FOR_DELIVERY,
            ]
        ).order_by('created_at')
    elif status_filter == 'ALL':
        orders = orders_qs.order_by('-created_at')[:60]
    elif status_filter in Order.Status.values:
        orders = orders_qs.filter(status=status_filter).order_by('-created_at')[:60]
    else:
        orders = orders_qs.order_by('-created_at')[:60]

    today = timezone.localdate()
    today_orders = Order.objects.filter(created_at__date=today)
    stats = {
        'new_count': Order.objects.filter(status=Order.Status.PLACED).count(),
        'kitchen_count': Order.objects.filter(status__in=[Order.Status.CONFIRMED, Order.Status.PREPARING]).count(),
        'ready_count': Order.objects.filter(status__in=[Order.Status.READY, Order.Status.OUT_FOR_DELIVERY]).count(),
        'today_count': today_orders.count(),
        'today_revenue': today_orders.exclude(status__in=[Order.Status.CANCELLED, Order.Status.REJECTED]).aggregate(
            total=Sum('total_amount')
        )['total'] or 0,
        'open_tickets': SupportTicket.objects.filter(status__in=[SupportTicket.Status.OPEN, SupportTicket.Status.IN_PROGRESS]).count(),
    }

    # Build quick action list per order
    order_cards = []
    for o in orders:
        next_actions = []
        for target in Order.ALLOWED_TRANSITIONS.get(o.status, []):
            if o.can_transition_to(target) and target != Order.Status.CANCELLED:
                next_actions.append((target, Order.Status(target).label))
        order_cards.append({'order': o, 'next_actions': next_actions})

    restaurant = RestaurantSettings.get_solo()
    return render(request, 'staff/dashboard.html', {
        'order_cards': order_cards,
        'stats': stats,
        'status_filter': status_filter,
        'restaurant': restaurant,
    })


@staff_required
@require_POST
def update_order_status_view(request, order_number):
    order = get_object_or_404(Order, order_number=order_number)
    new_status = request.POST.get('status', '').upper()
    rejection_reason = request.POST.get('rejection_reason', '').strip()
    note = request.POST.get('note', '').strip()

    try:
        transition_order_status(
            order=order,
            new_status=new_status,
            actor=request.user,
            note=note,
            rejection_reason=rejection_reason,
        )
        messages.success(request, f'Order {order.order_number} moved to {order.get_status_display()}.')
    except ValidationError as exc:
        messages.error(request, ' '.join(exc.messages))

    return redirect(request.META.get('HTTP_REFERER', reverse('staff:dashboard')))


@staff_required
@require_POST
def toggle_accepting_orders(request):
    restaurant = RestaurantSettings.get_solo()
    restaurant.is_accepting_orders = not restaurant.is_accepting_orders
    restaurant.save(update_fields=['is_accepting_orders', 'updated_at'])
    state = 'NOW ACCEPTING' if restaurant.is_accepting_orders else 'PAUSED'
    messages.info(request, f'Restaurant ordering status: {state}.')
    return redirect('staff:dashboard')


@staff_required
def menu_stock_view(request):
    items = MenuItem.objects.select_related('category').order_by('category__display_order', 'name')
    if request.method == 'POST':
        item_id = request.POST.get('item_id')
        item = get_object_or_404(MenuItem, pk=item_id)
        item.is_available = not item.is_available
        item.save(update_fields=['is_available', 'updated_at'])
        messages.success(request, f'{item.name} marked as {"Available" if item.is_available else "Out of Stock"}.')
        return redirect('staff:menu_stock')

    return render(request, 'staff/menu_stock.html', {'items': items})


@staff_required
def tickets_view(request):
    if request.method == 'POST':
        ticket = get_object_or_404(SupportTicket, pk=request.POST.get('ticket_id'))
        new_status = request.POST.get('status', ticket.status)
        response_text = request.POST.get('staff_response', '').strip()
        if new_status in SupportTicket.Status.values:
            ticket.status = new_status
        if response_text:
            ticket.staff_response = response_text
        ticket.save()
        Notification.objects.create(
            user=ticket.user,
            notif_type=Notification.NotificationType.SUPPORT,
            title=f'Support Ticket {ticket.ticket_number} Updated',
            message=f'Status: {ticket.get_status_display()}. {response_text[:140]}',
            link_url=reverse('core:help_support'),
        )
        messages.success(request, f'Ticket {ticket.ticket_number} updated.')
        return redirect('staff:tickets')

    tickets = SupportTicket.objects.select_related('user', 'order').order_by('-created_at')
    return render(request, 'staff/tickets.html', {
        'tickets': tickets,
        'status_choices': SupportTicket.Status.choices,
    })


@staff_required
def food_rescue_manage_view(request):
    """Manage surplus FoodRescue stock listings (create, pause/resume, adjust qty, delete)."""
    from datetime import timedelta
    from decimal import Decimal
    from apps.discovery.models import FoodRescueListing

    if request.method == 'POST':
        action = request.POST.get('action', '')
        if action == 'create':
            item = get_object_or_404(MenuItem, pk=request.POST.get('menu_item_id'))
            try:
                rescue_price = Decimal(request.POST.get('rescue_price', '0'))
                qty = int(request.POST.get('quantity', '1'))
                hours = int(request.POST.get('valid_hours', '4'))
            except Exception:
                messages.error(request, 'Invalid price, quantity, or duration.')
                return redirect('staff:food_rescue')

            if rescue_price <= 0 or rescue_price >= item.price:
                messages.error(request, f'Rescue price must be greater than ₹0 and less than regular price (₹{item.price}).')
                return redirect('staff:food_rescue')
            qty = max(1, min(qty, 200))
            hours = max(1, min(hours, 24))
            safety_note = request.POST.get('safety_note', '').strip() or (
                'Prepared fresh today, held at safe kitchen temperature. Best enjoyed before deadline.'
            )
            FoodRescueListing.objects.create(
                menu_item=item,
                original_price=item.price,
                rescue_price=rescue_price,
                initial_quantity=qty,
                quantity_available=qty,
                prepared_at=timezone.now(),
                collection_deadline=timezone.now() + timedelta(hours=hours),
                safety_note=safety_note,
                status=FoodRescueListing.Status.ACTIVE,
                created_by=request.user,
            )
            messages.success(request, f'FoodRescue listing created for {item.name} ({qty} portions at ₹{rescue_price}).')
        elif action == 'toggle_pause':
            listing = get_object_or_404(FoodRescueListing, pk=request.POST.get('listing_id'))
            if listing.status == FoodRescueListing.Status.ACTIVE:
                listing.status = FoodRescueListing.Status.PAUSED
            elif listing.status == FoodRescueListing.Status.PAUSED and listing.quantity_available > 0 and not listing.is_expired:
                listing.status = FoodRescueListing.Status.ACTIVE
            listing.save(update_fields=['status', 'updated_at'])
            messages.info(request, f'{listing.menu_item.name} rescue listing marked {listing.get_status_display()}.')
        elif action == 'adjust_qty':
            listing = get_object_or_404(FoodRescueListing, pk=request.POST.get('listing_id'))
            try:
                new_qty = max(0, int(request.POST.get('quantity_available', listing.quantity_available)))
            except ValueError:
                new_qty = listing.quantity_available
            listing.quantity_available = new_qty
            if new_qty > listing.initial_quantity:
                listing.initial_quantity = new_qty
            if new_qty == 0:
                listing.status = FoodRescueListing.Status.SOLD_OUT
            elif listing.status == FoodRescueListing.Status.SOLD_OUT and not listing.is_expired:
                listing.status = FoodRescueListing.Status.ACTIVE
            listing.save()
            messages.success(request, f'Updated {listing.menu_item.name} remaining stock to {new_qty}.')
        return redirect('staff:food_rescue')

    listings = FoodRescueListing.objects.select_related('menu_item', 'menu_item__category').order_by('-created_at')
    menu_items = MenuItem.objects.filter(is_available=True).order_by('name')
    return render(request, 'staff/food_rescue.html', {
        'listings': listings,
        'menu_items': menu_items,
    })


@staff_required
def bookings_manage_view(request):
    """Manage TableBook reservations, CelebrationBox bookings, and Scan2Dine QR tables."""
    from apps.dining.models import CelebrationBooking, DiningTable, TableReservation

    if request.method == 'POST':
        kind = request.POST.get('kind', '')
        new_status = request.POST.get('status', '')
        if kind == 'table':
            res = get_object_or_404(TableReservation, pk=request.POST.get('booking_id'))
            if new_status in TableReservation.Status.values:
                res.status = new_status
                res.save(update_fields=['status', 'updated_at'])
                Notification.objects.create(
                    user=res.user,
                    notif_type=Notification.NotificationType.BOOKING,
                    title=f'Table Reservation {res.booking_code}: {res.get_status_display()}',
                    message=f'{res.table.table_number} on {res.reservation_date.strftime("%b %d")} at {res.time_slot}.',
                    link_url='/dine/tablebook/',
                )
                messages.success(request, f'Reservation {res.booking_code} updated to {res.get_status_display()}.')
        elif kind == 'celebration':
            cb = get_object_or_404(CelebrationBooking, pk=request.POST.get('booking_id'))
            if new_status in CelebrationBooking.Status.values:
                cb.status = new_status
                cb.save(update_fields=['status', 'updated_at'])
                Notification.objects.create(
                    user=cb.user,
                    notif_type=Notification.NotificationType.BOOKING,
                    title=f'CelebrationBox {cb.booking_code}: {cb.get_status_display()}',
                    message=f'{cb.package.name} on {cb.event_date.strftime("%b %d")} at {cb.event_time}.',
                    link_url='/dine/celebration-box/',
                )
                messages.success(request, f'CelebrationBox {cb.booking_code} updated to {cb.get_status_display()}.')
        return redirect('staff:bookings')

    reservations = TableReservation.objects.select_related('user', 'table').order_by('reservation_date', 'time_slot')
    celebrations = CelebrationBooking.objects.select_related('user', 'package').order_by('event_date', 'event_time')
    tables = DiningTable.objects.all().order_by('table_number')

    return render(request, 'staff/bookings.html', {
        'reservations': reservations,
        'celebrations': celebrations,
        'tables': tables,
        'table_statuses': TableReservation.Status.choices,
        'celebration_statuses': CelebrationBooking.Status.choices,
    })
