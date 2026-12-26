"""
FOODVERSE Order & Payment Domain Services
All prices, taxes, delivery fees, stock/availability checks, and status transitions
are strictly enforced server-side inside database transactions.
"""
import hashlib
import hmac
import uuid
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import transaction
from django.urls import reverse
from django.utils import timezone

from apps.accounts.models import Address
from apps.core.models import Notification, RestaurantSettings

from .models import Cart, Order, OrderItem, OrderStatusHistory, Payment


TWO_PLACES = Decimal('0.01')


def round_money(value: Decimal) -> Decimal:
    return Decimal(value).quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


def get_or_create_cart(user) -> Cart:
    cart, _ = Cart.objects.get_or_create(user=user)
    return cart


def calculate_order_totals(
    subtotal: Decimal,
    order_type: str,
    restaurant: RestaurantSettings | None = None,
    coupon_discount: Decimal = Decimal('0.00'),
    points_discount: Decimal = Decimal('0.00'),
) -> dict:
    """Calculate subtotal, discounts, tax, delivery fee, and grand total strictly server-side."""
    restaurant = restaurant or RestaurantSettings.get_solo()
    subtotal = round_money(max(subtotal, Decimal('0.00')))
    coupon_discount = round_money(min(max(coupon_discount, Decimal('0.00')), subtotal))
    points_discount = round_money(min(max(points_discount, Decimal('0.00')), max(subtotal - coupon_discount, Decimal('0.00'))))
    discount_amount = round_money(coupon_discount + points_discount)
    taxable_amount = max(subtotal - discount_amount, Decimal('0.00'))

    tax_rate = restaurant.tax_rate_percent / Decimal('100')
    tax_amount = round_money(taxable_amount * tax_rate)

    delivery_fee = Decimal('0.00')
    if order_type == Order.OrderType.DELIVERY and subtotal > 0:
        if subtotal < restaurant.free_delivery_above:
            delivery_fee = round_money(restaurant.delivery_fee)

    total_amount = round_money(taxable_amount + tax_amount + delivery_fee)
    return {
        'subtotal': subtotal,
        'coupon_discount': coupon_discount,
        'points_discount': points_discount,
        'discount_amount': discount_amount,
        'tax_rate_percent': restaurant.tax_rate_percent,
        'tax_amount': tax_amount,
        'delivery_fee': delivery_fee,
        'free_delivery_above': restaurant.free_delivery_above,
        'total_amount': total_amount,
    }


def _create_notification(user, title: str, message: str, link_url: str = '', notif_type=Notification.NotificationType.ORDER):
    return Notification.objects.create(
        user=user,
        notif_type=notif_type,
        title=title,
        message=message,
        link_url=link_url,
    )


@transaction.atomic
def create_order_from_cart(
    *,
    user,
    order_type: str,
    payment_method: str,
    address: Address | None = None,
    contact_name: str = '',
    contact_phone: str = '',
    customer_notes: str = '',
    is_scheduled: bool = False,
    scheduled_date=None,
    time_slot_id: int | None = None,
    dining_table=None,
    coupon_code: str = '',
    redeem_points: int = 0,
) -> tuple[Order, Payment]:
    """Convert the user's cart into an Order + Payment inside an atomic transaction."""
    from apps.discovery.models import FoodRescueListing
    from apps.discovery.services import validate_timeslot_booking

    restaurant = RestaurantSettings.get_solo()
    if not restaurant.is_accepting_orders:
        raise ValidationError('Sorry, the kitchen is currently paused and not accepting new orders.')

    cart = get_or_create_cart(user)
    cart_items = list(cart.items.select_related('menu_item', 'rescue_listing').select_for_update())

    if not cart_items:
        raise ValidationError('Your cart is empty. Add delicious dishes before checking out.')

    # Time2Eat validation if scheduled
    time_slot = None
    scheduled_for = None
    time_slot_label = ''
    if is_scheduled:
        if not scheduled_date or not time_slot_id:
            raise ValidationError('Please select both a date and a Time2Eat slot for scheduled orders.')
        time_slot, scheduled_for = validate_timeslot_booking(scheduled_date, int(time_slot_id), order_type)
        time_slot_label = f"{scheduled_date.strftime('%b %d')} • {time_slot.label}"

    # Re-validate every dish (and lock FoodRescue surplus stock atomically!)
    subtotal = Decimal('0.00')
    unavailable = []
    locked_rescue_listings = {}

    for ci in cart_items:
        if ci.rescue_listing_id:
            listing = FoodRescueListing.objects.select_for_update().get(pk=ci.rescue_listing_id)
            if listing.status != FoodRescueListing.Status.ACTIVE or listing.is_expired:
                raise ValidationError(f'FoodRescue offer for {ci.menu_item.name} has expired or is paused. Please remove it.')
            if listing.quantity_available < ci.quantity:
                raise ValidationError(
                    f'Only {listing.quantity_available} left for FoodRescue {ci.menu_item.name}. Please lower your quantity.'
                )
            locked_rescue_listings[ci.id] = listing
            subtotal += listing.rescue_price * ci.quantity
        else:
            if not ci.menu_item.is_available:
                unavailable.append(ci.menu_item.name)
            subtotal += (ci.menu_item.price + ci.customization_extra_price) * ci.quantity

    if unavailable:
        raise ValidationError(
            f"Some dishes in your cart are currently unavailable: {', '.join(unavailable)}. Please remove them to continue."
        )

    if subtotal < restaurant.min_order_amount:
        raise ValidationError(
            f'Minimum order amount is ₹{restaurant.min_order_amount}. Add ₹{round_money(restaurant.min_order_amount - subtotal)} more.'
        )

    # Validate delivery address ownership & presence
    address_snapshot = ''
    if order_type == Order.OrderType.DELIVERY:
        if not address or address.user_id != user.id:
            raise ValidationError('Please select a valid delivery address.')
        address_snapshot = address.formatted()
        contact_name = contact_name or address.recipient_name
        contact_phone = contact_phone or address.phone
    else:
        address = None
        contact_name = contact_name or user.get_full_name() or user.username
        contact_phone = contact_phone or user.phone

    if not contact_phone:
        raise ValidationError('Please provide a contact phone number for order updates.')

    # Phase 5: Strict server-side coupon & RewardLoop points validation
    applied_coupon = None
    coupon_discount = Decimal('0.00')
    if coupon_code and coupon_code.strip():
        from apps.loyalty.services import validate_coupon_for_order
        applied_coupon, coupon_discount = validate_coupon_for_order(coupon_code, user, subtotal)

    loyalty_acc = None
    points_to_redeem = 0
    points_discount = Decimal('0.00')
    if redeem_points and int(redeem_points) > 0:
        from apps.loyalty.services import validate_points_redemption
        loyalty_acc, points_to_redeem, points_discount = validate_points_redemption(
            user, int(redeem_points), max(subtotal - coupon_discount, Decimal('0.00'))
        )

    totals = calculate_order_totals(subtotal, order_type, restaurant, coupon_discount=coupon_discount, points_discount=points_discount)

    max_prep = max((ci.menu_item.prep_time_minutes for ci in cart_items), default=restaurant.estimated_prep_minutes)
    eta_minutes = max_prep + (15 if order_type == Order.OrderType.DELIVERY else 0)
    estimated_ready = scheduled_for if is_scheduled and scheduled_for else (timezone.now() + timedelta(minutes=eta_minutes))

    table_label_snapshot = ''
    if order_type == Order.OrderType.DINE_IN and dining_table:
        table_label_snapshot = f'{dining_table.table_number} ({dining_table.label})'
    elif order_type != Order.OrderType.DINE_IN:
        dining_table = None

    order = Order.objects.create(
        user=user,
        order_type=order_type,
        status=Order.Status.PLACED,
        payment_method=payment_method,
        payment_status=Order.PaymentStatus.PENDING,
        delivery_address=address,
        delivery_address_snapshot=address_snapshot,
        contact_name=contact_name.strip(),
        contact_phone=contact_phone.strip(),
        subtotal=totals['subtotal'],
        discount_amount=totals['discount_amount'],
        coupon_code=applied_coupon.code if applied_coupon else '',
        coupon_discount=totals['coupon_discount'],
        points_redeemed=points_to_redeem,
        points_discount=totals['points_discount'],
        tax_amount=totals['tax_amount'],
        delivery_fee=totals['delivery_fee'],
        total_amount=totals['total_amount'],
        customer_notes=customer_notes.strip(),
        is_scheduled=is_scheduled,
        scheduled_for=scheduled_for,
        time_slot=time_slot,
        time_slot_label_snapshot=time_slot_label,
        dining_table=dining_table,
        table_label_snapshot=table_label_snapshot,
        estimated_ready_at=estimated_ready,
    )

    if applied_coupon:
        from apps.loyalty.models import Coupon, CouponUsage
        locked_coupon = Coupon.objects.select_for_update().get(pk=applied_coupon.pk)
        locked_coupon.used_count += 1
        locked_coupon.save(update_fields=['used_count', 'updated_at'])
        CouponUsage.objects.create(
            coupon=locked_coupon, user=user, order=order, discount_applied=totals['coupon_discount']
        )

    if loyalty_acc and points_to_redeem > 0:
        from apps.loyalty.services import debit_redeemed_points
        debit_redeemed_points(loyalty_acc, points_to_redeem, order)

    for ci in cart_items:
        listing = locked_rescue_listings.get(ci.id)
        if listing:
            unit_price = listing.rescue_price
        else:
            # Re-verify customization option prices strictly from DB if present
            extra = Decimal('0.00')
            if ci.selected_options_snapshot:
                from apps.experience.services import validate_and_compute_customizations
                opt_ids = [o.get('id') for o in ci.selected_options_snapshot if o.get('id')]
                _, summary, extra, _ = validate_and_compute_customizations(ci.menu_item, opt_ids)
                ci.customization_summary = summary
                ci.customization_extra_price = extra
            unit_price = round_money(ci.menu_item.price + extra)
        OrderItem.objects.create(
            order=order,
            menu_item=ci.menu_item,
            item_name_snapshot=ci.menu_item.name,
            unit_price_snapshot=unit_price,
            dietary_type_snapshot=ci.menu_item.dietary_type,
            quantity=ci.quantity,
            line_total=round_money(unit_price * ci.quantity),
            special_instructions=ci.special_instructions,
            is_food_rescue=bool(listing),
            rescue_listing=listing,
            customizations_snapshot=ci.selected_options_snapshot if not listing else [],
            customization_summary=ci.customization_summary if not listing else '',
            customization_extra_price=ci.customization_extra_price if not listing else Decimal('0.00'),
        )
        if listing:
            listing.quantity_available -= ci.quantity
            if listing.quantity_available == 0:
                listing.status = FoodRescueListing.Status.SOLD_OUT
            listing.save(update_fields=['quantity_available', 'status', 'updated_at'])

    OrderStatusHistory.objects.create(
        order=order,
        from_status='',
        to_status=Order.Status.PLACED,
        changed_by=user,
        note='Order placed by customer.',
    )

    # Create Payment record
    if payment_method == Order.PaymentMethod.COD:
        payment = Payment.objects.create(
            order=order,
            gateway=Payment.Gateway.COD,
            amount=order.total_amount,
            status=Payment.Status.PENDING,
            raw_response={'mode': 'cash_on_delivery'},
        )
    else:
        gateway = (
            Payment.Gateway.RAZORPAY_TEST
            if settings.PAYMENT_GATEWAY_MODE == 'razorpay_test'
            else Payment.Gateway.MOCK
        )
        gateway_order_id = f"order_fv_{uuid.uuid4().hex[:14]}"
        payment = Payment.objects.create(
            order=order,
            gateway=gateway,
            gateway_order_id=gateway_order_id,
            amount=order.total_amount,
            status=Payment.Status.INITIATED,
            raw_response={'mode': settings.PAYMENT_GATEWAY_MODE, 'gateway_order_id': gateway_order_id},
        )

    # Clear cart atomically
    cart.items.all().delete()
    cart.notes = ''
    cart.save(update_fields=['notes', 'updated_at'])

    order_url = reverse('orders:order_detail', kwargs={'order_number': order.order_number})
    _create_notification(
        user=user,
        title=f'Order {order.order_number} Placed!',
        message=f'We received your order worth ₹{order.total_amount}. Our kitchen will confirm it shortly.',
        link_url=order_url,
    )

    return order, payment


def generate_sandbox_signature(gateway_order_id: str, gateway_payment_id: str) -> str:
    """Generate HMAC-SHA256 signature mimicking Razorpay server-side verification."""
    secret = (settings.RAZORPAY_KEY_SECRET or settings.SECRET_KEY).encode('utf-8')
    payload = f'{gateway_order_id}|{gateway_payment_id}'.encode('utf-8')
    return hmac.new(secret, payload, hashlib.sha256).hexdigest()


@transaction.atomic
def process_sandbox_payment(
    *,
    order: Order,
    outcome: str,
    gateway_payment_id: str = '',
    provided_signature: str = '',
) -> Payment:
    """
    Validate and finalize a sandbox online payment strictly on the backend.
    `outcome` must be 'success' or 'failed'.
    """
    payment = order.payments.select_for_update().first()
    if not payment:
        raise ValidationError('No payment record found for this order.')

    if order.payment_method != Order.PaymentMethod.ONLINE:
        raise ValidationError('This order uses Cash on Delivery.')

    if payment.status == Payment.Status.SUCCESS:
        return payment  # Idempotent

    # Never allow paying a cancelled/rejected order
    if order.status in (Order.Status.CANCELLED, Order.Status.REJECTED):
        raise ValidationError('Cannot process payment for a cancelled or rejected order.')

    if outcome == 'success':
        pid = gateway_payment_id or f"pay_fv_{uuid.uuid4().hex[:14]}"
        expected_sig = generate_sandbox_signature(payment.gateway_order_id, pid)
        if provided_signature and not hmac.compare_digest(expected_sig, provided_signature):
            payment.status = Payment.Status.FAILED
            payment.raw_response = {**payment.raw_response, 'error': 'Signature verification failed'}
            payment.save(update_fields=['status', 'raw_response', 'updated_at'])
            order.payment_status = Order.PaymentStatus.FAILED
            order.save(update_fields=['payment_status', 'updated_at'])
            raise ValidationError('Payment signature verification failed.')

        payment.gateway_payment_id = pid
        payment.gateway_signature = expected_sig
        payment.status = Payment.Status.SUCCESS
        payment.verified_at = timezone.now()
        payment.raw_response = {
            **payment.raw_response,
            'status': 'captured',
            'verified_server_side': True,
            'gateway_payment_id': pid,
        }
        payment.save()

        order.payment_status = Order.PaymentStatus.PAID
        order.save(update_fields=['payment_status', 'updated_at'])

        order_url = reverse('orders:order_detail', kwargs={'order_number': order.order_number})
        _create_notification(
            user=order.user,
            notif_type=Notification.NotificationType.PAYMENT,
            title=f'Payment Received — {order.order_number}',
            message=f'₹{payment.amount} paid successfully via Sandbox Gateway (Ref: {pid}).',
            link_url=order_url,
        )
    else:
        payment.status = Payment.Status.FAILED
        payment.raw_response = {
            **payment.raw_response,
            'status': 'failed',
            'reason': 'Simulated payment failure in sandbox',
        }
        payment.save()

        order.payment_status = Order.PaymentStatus.FAILED
        order.save(update_fields=['payment_status', 'updated_at'])

        order_url = reverse('orders:order_detail', kwargs={'order_number': order.order_number})
        _create_notification(
            user=order.user,
            notif_type=Notification.NotificationType.PAYMENT,
            title=f'Payment Failed — {order.order_number}',
            message='Your sandbox payment did not complete. You can retry payment or switch to Cash on Delivery.',
            link_url=order_url,
        )

    return payment


@transaction.atomic
def transition_order_status(
    *,
    order: Order,
    new_status: str,
    actor,
    note: str = '',
    rejection_reason: str = '',
) -> Order:
    """Safely transition order status enforcing the state machine & logging audit history."""
    order = Order.objects.select_for_update().get(pk=order.pk)

    if new_status not in Order.Status.values:
        raise ValidationError(f'Invalid status: {new_status}')

    if not order.can_transition_to(new_status):
        raise ValidationError(
            f'Cannot move order from "{order.get_status_display()}" to "{Order.Status(new_status).label}".'
        )

    # Customer can only cancel their own PLACED order
    if actor and not actor.is_restaurant_staff:
        if new_status != Order.Status.CANCELLED or order.user_id != actor.id or not order.is_cancellable_by_customer:
            raise ValidationError('You are not authorized to perform this status update.')

    old_status = order.status
    order.status = new_status
    now = timezone.now()

    timestamp_map = {
        Order.Status.CONFIRMED: 'confirmed_at',
        Order.Status.PREPARING: 'preparing_at',
        Order.Status.READY: 'ready_at',
        Order.Status.OUT_FOR_DELIVERY: 'out_for_delivery_at',
        Order.Status.COMPLETED: 'completed_at',
        Order.Status.CANCELLED: 'cancelled_at',
        Order.Status.REJECTED: 'cancelled_at',
    }
    ts_field = timestamp_map.get(new_status)
    if ts_field:
        setattr(order, ts_field, now)

    if new_status == Order.Status.REJECTED and rejection_reason:
        order.rejection_reason = rejection_reason.strip()

    # Auto-mark COD paid on completion
    if new_status == Order.Status.COMPLETED and order.payment_method == Order.PaymentMethod.COD:
        order.payment_status = Order.PaymentStatus.PAID
        order.payments.filter(status=Payment.Status.PENDING).update(
            status=Payment.Status.SUCCESS,
            verified_at=now,
        )

    # Auto-mark refund pending/refunded note for online paid rejected/cancelled orders
    if new_status in (Order.Status.CANCELLED, Order.Status.REJECTED):
        from apps.discovery.services import restore_rescue_stock_for_order
        from apps.loyalty.services import refund_points_for_order
        restore_rescue_stock_for_order(order)
        refund_points_for_order(order)
        if order.payment_status == Order.PaymentStatus.PAID:
            order.payment_status = Order.PaymentStatus.REFUNDED
            order.payments.filter(status=Payment.Status.SUCCESS).update(status=Payment.Status.REFUNDED)

    order.save()

    # Phase 5: Award RewardLoop points when order is COMPLETED
    if new_status == Order.Status.COMPLETED:
        from apps.loyalty.services import award_points_for_completed_order
        award_points_for_completed_order(order)

    OrderStatusHistory.objects.create(
        order=order,
        from_status=old_status,
        to_status=new_status,
        changed_by=actor,
        note=note or rejection_reason or f'Status updated to {order.get_status_display()}.',
    )

    order_url = reverse('orders:order_detail', kwargs={'order_number': order.order_number})
    ready_msg = (
        f'Your Time2Eat scheduled order {order.order_number} ({order.time_slot_label_snapshot}) is freshly READY!'
        if order.is_scheduled
        else f'Your order {order.order_number} is hot and ready!'
    )
    status_messages = {
        Order.Status.CONFIRMED: f'Great news! Our restaurant confirmed order {order.order_number}.',
        Order.Status.PREPARING: f'Our chefs are freshly preparing your order {order.order_number}.',
        Order.Status.READY: ready_msg,
        Order.Status.OUT_FOR_DELIVERY: f'Order {order.order_number} is out for delivery to you!',
        Order.Status.COMPLETED: f'Order {order.order_number} is complete. Enjoy your meal & leave a review!',
        Order.Status.CANCELLED: f'Order {order.order_number} has been cancelled.',
        Order.Status.REJECTED: f'Order {order.order_number} could not be accepted. {rejection_reason}'.strip(),
    }
    _create_notification(
        user=order.user,
        title=f'{order.order_number}: {order.get_status_display()}',
        message=status_messages.get(new_status, f'Order status changed to {order.get_status_display()}.'),
        link_url=order_url,
    )
    return order
