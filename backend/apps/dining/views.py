from datetime import date as dt_date, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .models import CelebrationBooking, CelebrationPackage, DiningTable, TableReservation
from .services import create_celebration_booking, create_table_reservation, find_available_tables


def scan2dine_hub_view(request):
    """Module 8: Scan2Dine QR table ordering showcase & table selector."""
    tables = DiningTable.objects.filter(is_active=True)
    return render(request, 'dining/scan2dine.html', {'tables': tables})


def scan_table_qr_view(request, qr_token):
    """QR target endpoint: activates dine-in table mode in session and opens Menu."""
    table = get_object_or_404(DiningTable, qr_token=qr_token, is_active=True)
    request.session['dine_in_table_id'] = table.id
    request.session['dine_in_table_label'] = f'{table.table_number} — {table.label}'
    messages.success(request, f'Scan2Dine active! You are ordering directly from {table.table_number} ({table.label}).')
    return redirect('menu:menu_list')


def clear_dine_in_table(request):
    request.session.pop('dine_in_table_id', None)
    request.session.pop('dine_in_table_label', None)
    messages.info(request, 'Switched out of Scan2Dine table mode.')
    return redirect(request.META.get('HTTP_REFERER', 'core:home'))


def table_book_view(request):
    """Module 9: TableBook reservation form with live availability check."""
    today = timezone.localdate()
    date_str = request.GET.get('date') or today.isoformat()
    time_slot = request.GET.get('time_slot', '7:00 PM')
    zone = request.GET.get('zone', '')
    try:
        selected_date = dt_date.fromisoformat(date_str)
    except ValueError:
        selected_date = today
    try:
        guest_count = max(1, min(int(request.GET.get('guests', 2)), 20))
    except ValueError:
        guest_count = 2

    if request.method == 'POST':
        if not request.user.is_authenticated:
            messages.warning(request, 'Please sign in to confirm your table reservation.')
            return redirect('accounts:login')
        try:
            r_date = dt_date.fromisoformat(request.POST.get('reservation_date', today.isoformat()))
            r_guests = int(request.POST.get('guest_count', 2))
            table_id = int(request.POST.get('table_id', 0)) or None
        except ValueError:
            messages.error(request, 'Invalid date or guest count.')
            return redirect('dining:table_book')

        try:
            res = create_table_reservation(
                user=request.user,
                reservation_date=r_date,
                time_slot=request.POST.get('time_slot', '7:00 PM'),
                guest_count=r_guests,
                table_id=table_id,
                zone=request.POST.get('zone', ''),
                contact_name=request.POST.get('contact_name', ''),
                contact_phone=request.POST.get('contact_phone', ''),
                special_request=request.POST.get('special_request', ''),
            )
            messages.success(request, f'Confirmed! {res.table.table_number} reserved ({res.booking_code}) for {r_date.strftime("%b %d")} at {res.time_slot}.')
            return redirect('dining:table_book')
        except ValidationError as exc:
            messages.error(request, ' '.join(exc.messages))

    available_tables = find_available_tables(selected_date, time_slot, guest_count, zone)
    my_reservations = []
    if request.user.is_authenticated:
        my_reservations = TableReservation.objects.filter(user=request.user).select_related('table').order_by('-reservation_date', '-created_at')[:10]

    return render(request, 'dining/table_book.html', {
        'selected_date': selected_date,
        'today_iso': today.isoformat(),
        'time_slot': time_slot,
        'guest_count': guest_count,
        'zone': zone,
        'time_slot_choices': TableReservation.TIME_SLOT_CHOICES,
        'zone_choices': DiningTable.Zone.choices,
        'available_tables': available_tables,
        'my_reservations': my_reservations,
    })


@login_required
@require_POST
def cancel_reservation_view(request, pk):
    res = get_object_or_404(TableReservation, pk=pk, user=request.user)
    if res.status == TableReservation.Status.CONFIRMED:
        res.status = TableReservation.Status.CANCELLED
        res.save(update_fields=['status', 'updated_at'])
        messages.info(request, f'Reservation {res.booking_code} cancelled.')
    return redirect('dining:table_book')


def celebration_box_view(request):
    """Module 10: CelebrationBox advance special occasion bookings."""
    packages = CelebrationPackage.objects.filter(is_active=True)
    tomorrow = timezone.localdate() + timedelta(days=1)

    if request.method == 'POST':
        if not request.user.is_authenticated:
            messages.warning(request, 'Please sign in to book a CelebrationBox package.')
            return redirect('accounts:login')
        pkg = get_object_or_404(CelebrationPackage, pk=request.POST.get('package_id'), is_active=True)
        try:
            event_date = dt_date.fromisoformat(request.POST.get('event_date', tomorrow.isoformat()))
            guests = int(request.POST.get('guest_count', 4))
        except ValueError:
            messages.error(request, 'Invalid date or guest count.')
            return redirect('dining:celebration_box')

        try:
            booking = create_celebration_booking(
                user=request.user,
                package=pkg,
                event_date=event_date,
                event_time=request.POST.get('event_time', '7:00 PM'),
                guest_count=guests,
                honoree_name=request.POST.get('honoree_name', ''),
                cake_message=request.POST.get('cake_message', ''),
                decoration_notes=request.POST.get('decoration_notes', ''),
                contact_name=request.POST.get('contact_name', ''),
                contact_phone=request.POST.get('contact_phone', ''),
            )
            messages.success(request, f'CelebrationBox booked! Reference {booking.booking_code} — our events team will confirm shortly.')
            return redirect('dining:celebration_box')
        except ValidationError as exc:
            messages.error(request, ' '.join(exc.messages))

    my_bookings = []
    if request.user.is_authenticated:
        my_bookings = CelebrationBooking.objects.filter(user=request.user).select_related('package').order_by('-event_date')[:10]

    return render(request, 'dining/celebration_box.html', {
        'packages': packages,
        'tomorrow_iso': tomorrow.isoformat(),
        'time_slot_choices': TableReservation.TIME_SLOT_CHOICES,
        'my_bookings': my_bookings,
    })
