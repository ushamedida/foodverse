from datetime import date, timedelta

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.core.models import Notification

from .models import CelebrationBooking, CelebrationPackage, DiningTable, TableReservation


def find_available_tables(target_date: date, time_slot: str, guest_count: int, zone: str = ''):
    """Return active tables meeting guest capacity that are not already booked for that slot."""
    booked_ids = (
        TableReservation.objects.filter(
            reservation_date=target_date,
            time_slot=time_slot,
        )
        .exclude(status__in=[TableReservation.Status.CANCELLED, TableReservation.Status.NO_SHOW])
        .values_list('table_id', flat=True)
    )
    qs = (
        DiningTable.objects.filter(is_active=True, capacity__gte=guest_count)
        .exclude(id__in=booked_ids)
        .order_by('capacity', 'table_number')
    )
    if zone and zone in DiningTable.Zone.values:
        qs = qs.filter(zone=zone)
    return list(qs)


@transaction.atomic
def create_table_reservation(
    *,
    user,
    reservation_date: date,
    time_slot: str,
    guest_count: int,
    contact_name: str,
    contact_phone: str,
    table_id: int | None = None,
    zone: str = '',
    special_request: str = '',
) -> TableReservation:
    today = timezone.localdate()
    if reservation_date < today:
        raise ValidationError('Reservation date cannot be in the past.')
    if reservation_date > today + timedelta(days=30):
        raise ValidationError('Tables can be reserved up to 30 days in advance.')
    if time_slot not in dict(TableReservation.TIME_SLOT_CHOICES):
        raise ValidationError('Please choose a valid dining time slot.')
    if guest_count < 1 or guest_count > 20:
        raise ValidationError('Guest count must be between 1 and 20.')

    available = find_available_tables(reservation_date, time_slot, guest_count, zone)
    if not available:
        raise ValidationError(f'No tables available for {guest_count} guests on {reservation_date} at {time_slot}. Try another slot or zone.')

    if table_id:
        selected = next((t for t in available if t.id == int(table_id)), None)
        if not selected:
            raise ValidationError('Selected table is no longer available for this slot.')
    else:
        selected = available[0]

    # Re-check locked row to prevent race-condition double booking
    DiningTable.objects.select_for_update().get(pk=selected.pk)
    conflict = TableReservation.objects.filter(
        table=selected, reservation_date=reservation_date, time_slot=time_slot
    ).exclude(status__in=[TableReservation.Status.CANCELLED, TableReservation.Status.NO_SHOW]).exists()
    if conflict:
        raise ValidationError('That table was just booked. Please pick another slot.')

    res = TableReservation.objects.create(
        user=user,
        table=selected,
        reservation_date=reservation_date,
        time_slot=time_slot,
        guest_count=guest_count,
        contact_name=contact_name.strip() or user.get_full_name() or user.username,
        contact_phone=contact_phone.strip() or user.phone,
        special_request=special_request.strip(),
        status=TableReservation.Status.CONFIRMED,
    )
    Notification.objects.create(
        user=user,
        notif_type=Notification.NotificationType.BOOKING,
        title=f'Table Reserved — {res.booking_code}',
        message=f'{selected.table_number} ({selected.get_zone_display()}) reserved for {guest_count} guests on {reservation_date.strftime("%b %d")} at {time_slot}.',
        link_url='/dine/tablebook/',
    )
    return res


@transaction.atomic
def create_celebration_booking(
    *,
    user,
    package: CelebrationPackage,
    event_date: date,
    event_time: str,
    guest_count: int,
    honoree_name: str = '',
    cake_message: str = '',
    decoration_notes: str = '',
    contact_name: str = '',
    contact_phone: str = '',
) -> CelebrationBooking:
    today = timezone.localdate()
    if event_date < today + timedelta(days=1):
        raise ValidationError('CelebrationBox bookings require at least 1 day advance notice.')
    if event_date > today + timedelta(days=60):
        raise ValidationError('CelebrationBox can be booked up to 60 days in advance.')
    if guest_count < 1 or guest_count > package.max_guests:
        raise ValidationError(f'The {package.name} package supports up to {package.max_guests} guests.')

    booking = CelebrationBooking.objects.create(
        user=user,
        package=package,
        event_date=event_date,
        event_time=event_time,
        guest_count=guest_count,
        honoree_name=honoree_name.strip(),
        cake_message=cake_message.strip(),
        decoration_notes=decoration_notes.strip(),
        contact_name=contact_name.strip() or user.get_full_name() or user.username,
        contact_phone=contact_phone.strip() or user.phone,
        package_price_snapshot=package.base_price,
        status=CelebrationBooking.Status.REQUESTED,
    )
    Notification.objects.create(
        user=user,
        notif_type=Notification.NotificationType.BOOKING,
        title=f'CelebrationBox Received — {booking.booking_code}',
        message=f'Your {package.name} booking for {event_date.strftime("%b %d")} at {event_time} (₹{booking.package_price_snapshot}) is awaiting final confirmation.',
        link_url='/dine/celebration-box/',
    )
    return booking
