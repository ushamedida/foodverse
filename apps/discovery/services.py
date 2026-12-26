from datetime import date, datetime, timedelta
from decimal import Decimal
import random

from django.core.exceptions import ValidationError
from django.db import transaction
from django.utils import timezone

from apps.menu.models import MenuItem
from apps.orders.models import Order

from .models import FoodRescueListing, MysteryMealLog, TimeSlot


def pick_mystery_meal(
    *,
    max_budget: Decimal,
    dietary: str = '',
    spice: str = '',
    category_slug: str = '',
    user=None,
    exclude_ids: list[int] | None = None,
) -> tuple[MenuItem, MysteryMealLog]:
    """Randomly pick an available dish matching the customer's criteria."""
    qs = MenuItem.objects.select_related('category').prefetch_related('food_dna').filter(
        is_available=True,
        category__is_active=True,
        price__lte=max_budget,
    )
    if dietary and dietary in MenuItem.DietaryType.values:
        qs = qs.filter(dietary_type=dietary)
    if spice and spice in MenuItem.SpiceLevel.values:
        qs = qs.filter(spice_level=spice)
    if category_slug:
        qs = qs.filter(category__slug=category_slug)

    candidates = list(qs)
    if not candidates:
        raise ValidationError('No available dishes matched your MysteryMeal preferences. Try increasing your budget or loosening filters.')

    if exclude_ids and len(candidates) > 1:
        filtered = [c for c in candidates if c.id not in exclude_ids]
        if filtered:
            candidates = filtered

    picked = random.choice(candidates)
    log = MysteryMealLog.objects.create(
        user=user if (user and user.is_authenticated) else None,
        menu_item=picked,
        max_budget=max_budget,
        dietary_filter=dietary,
        spice_filter=spice,
        category_filter=category_slug,
    )
    return picked, log


def get_active_rescue_listings():
    """Return currently active, unexpired, in-stock FoodRescue listings."""
    now = timezone.now()
    # Mark expired listings lazily so UI/API stay clean
    FoodRescueListing.objects.filter(
        status=FoodRescueListing.Status.ACTIVE,
        collection_deadline__lte=now,
    ).update(status=FoodRescueListing.Status.EXPIRED)

    return (
        FoodRescueListing.objects.select_related('menu_item', 'menu_item__category')
        .filter(
            status=FoodRescueListing.Status.ACTIVE,
            quantity_available__gt=0,
            collection_deadline__gt=now,
        )
        .order_by('collection_deadline')
    )


def get_available_timeslots(target_date: date, order_type: str = Order.OrderType.DELIVERY) -> list[dict]:
    """Return all active Time2Eat slots for `target_date` with live remaining capacity."""
    now_local = timezone.localtime(timezone.now())
    if target_date < now_local.date():
        return []

    allowed_types = [TimeSlot.SlotType.BOTH]
    if order_type == Order.OrderType.DELIVERY:
        allowed_types.append(TimeSlot.SlotType.DELIVERY)
    elif order_type == Order.OrderType.PICKUP:
        allowed_types.append(TimeSlot.SlotType.PICKUP)

    slots = TimeSlot.objects.filter(is_active=True, slot_type__in=allowed_types).order_by('display_order', 'start_time')

    # Count existing non-cancelled orders scheduled for target_date per slot
    day_start = timezone.make_aware(datetime.combine(target_date, datetime.min.time()))
    day_end = timezone.make_aware(datetime.combine(target_date, datetime.max.time()))

    counts = {}
    existing = (
        Order.objects.filter(
            is_scheduled=True,
            scheduled_for__range=(day_start, day_end),
            time_slot__isnull=False,
        )
        .exclude(status__in=[Order.Status.CANCELLED, Order.Status.REJECTED])
        .values_list('time_slot_id', flat=True)
    )
    for sid in existing:
        counts[sid] = counts.get(sid, 0) + 1

    result = []
    for slot in slots:
        slot_start_dt = timezone.make_aware(datetime.combine(target_date, slot.start_time))
        cutoff = slot_start_dt - timedelta(minutes=slot.lead_time_minutes)
        booked = counts.get(slot.id, 0)
        remaining = max(slot.max_orders - booked, 0)
        is_past = now_local >= cutoff
        result.append({
            'id': slot.id,
            'label': slot.label,
            'start_time': slot.start_time.strftime('%H:%M'),
            'end_time': slot.end_time.strftime('%H:%M'),
            'slot_type': slot.slot_type,
            'max_orders': slot.max_orders,
            'booked': booked,
            'remaining': remaining,
            'is_available': (not is_past) and (remaining > 0),
            'reason': 'Cutoff passed' if is_past else ('Slot full' if remaining == 0 else ''),
        })
    return result


def validate_timeslot_booking(target_date: date, slot_id: int, order_type: str) -> tuple[TimeSlot, datetime]:
    """Server-side validation when a customer schedules a Time2Eat order."""
    slot = TimeSlot.objects.filter(pk=slot_id, is_active=True).first()
    if not slot:
        raise ValidationError('Selected Time2Eat slot is not available.')

    if order_type == Order.OrderType.DELIVERY and slot.slot_type == TimeSlot.SlotType.PICKUP:
        raise ValidationError('This slot is only available for Self Pickup.')
    if order_type == Order.OrderType.PICKUP and slot.slot_type == TimeSlot.SlotType.DELIVERY:
        raise ValidationError('This slot is only available for Home Delivery.')

    now_local = timezone.localtime(timezone.now())
    if target_date < now_local.date():
        raise ValidationError('You cannot schedule an order in the past.')
    if target_date > now_local.date() + timedelta(days=7):
        raise ValidationError('Orders can be scheduled up to 7 days in advance.')

    slot_start_dt = timezone.make_aware(datetime.combine(target_date, slot.start_time))
    cutoff = slot_start_dt - timedelta(minutes=slot.lead_time_minutes)
    if now_local >= cutoff:
        raise ValidationError(f'The cutoff time for {slot.label} has passed. Please choose a later slot.')

    day_start = timezone.make_aware(datetime.combine(target_date, datetime.min.time()))
    day_end = timezone.make_aware(datetime.combine(target_date, datetime.max.time()))
    booked = (
        Order.objects.filter(
            is_scheduled=True,
            time_slot=slot,
            scheduled_for__range=(day_start, day_end),
        )
        .exclude(status__in=[Order.Status.CANCELLED, Order.Status.REJECTED])
        .count()
    )
    if booked >= slot.max_orders:
        raise ValidationError(f'Sorry, the {slot.label} slot is fully booked. Please pick another slot.')

    return slot, slot_start_dt


@transaction.atomic
def restore_rescue_stock_for_order(order: Order):
    """Restore FoodRescue stock if an order is cancelled or rejected."""
    for oi in order.items.filter(is_food_rescue=True, rescue_listing__isnull=False):
        listing = FoodRescueListing.objects.select_for_update().filter(pk=oi.rescue_listing_id).first()
        if listing:
            listing.quantity_available = min(listing.quantity_available + oi.quantity, listing.initial_quantity)
            if listing.quantity_available > 0 and not listing.is_expired and listing.status == FoodRescueListing.Status.SOLD_OUT:
                listing.status = FoodRescueListing.Status.ACTIVE
            listing.save(update_fields=['quantity_available', 'status', 'updated_at'])
