import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.models import TimeStampedModel


class Cart(TimeStampedModel):
    """Persistent shopping cart for each authenticated customer."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='cart',
    )
    notes = models.CharField(max_length=255, blank=True, default='')

    class Meta:
        db_table = 'orders_carts'

    def __str__(self):
        return f'Cart({self.user})'

    @property
    def item_count(self) -> int:
        return sum(ci.quantity for ci in self.items.all())

    @property
    def subtotal(self) -> Decimal:
        total = Decimal('0.00')
        for ci in self.items.select_related('menu_item', 'rescue_listing'):
            total += ci.line_total
        return total


class CartItem(TimeStampedModel):
    """Line item in a customer's shopping cart (supports regular & FoodRescue items)."""

    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name='items')
    menu_item = models.ForeignKey('menu.MenuItem', on_delete=models.CASCADE, related_name='cart_items')
    rescue_listing = models.ForeignKey(
        'discovery.FoodRescueListing',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='cart_items',
    )
    quantity = models.PositiveIntegerField(default=1, validators=[MinValueValidator(1)])
    special_instructions = models.CharField(max_length=200, blank=True, default='')
    # Phase 3: BuildMyMeal customizations
    selected_options_snapshot = models.JSONField(default=list, blank=True)
    customization_summary = models.CharField(max_length=255, blank=True, default='')
    customization_extra_price = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    options_signature = models.CharField(max_length=120, blank=True, default='')

    class Meta:
        db_table = 'orders_cart_items'
        ordering = ['created_at']
        constraints = [
            models.UniqueConstraint(
                fields=['cart', 'menu_item', 'options_signature'],
                condition=Q(rescue_listing__isnull=True),
                name='uniq_cart_regular_menuitem_opts',
            ),
            models.UniqueConstraint(
                fields=['cart', 'rescue_listing'],
                condition=Q(rescue_listing__isnull=False),
                name='uniq_cart_rescue_listing',
            ),
            models.CheckConstraint(condition=Q(quantity__gte=1), name='chk_cartitem_qty_pos'),
        ]

    def __str__(self):
        tag = ' [FoodRescue]' if self.rescue_listing_id else ''
        return f'{self.menu_item.name}{tag} x {self.quantity}'

    @property
    def is_food_rescue(self) -> bool:
        return self.rescue_listing_id is not None

    @property
    def unit_price(self) -> Decimal:
        base = self.rescue_listing.rescue_price if (self.rescue_listing_id and self.rescue_listing) else self.menu_item.price
        return (base + self.customization_extra_price).quantize(Decimal('0.01'))

    @property
    def line_total(self) -> Decimal:
        return (self.unit_price * self.quantity).quantize(Decimal('0.01'))


class Order(TimeStampedModel):
    """Customer order with immutable price/address snapshots and strict lifecycle transitions."""

    class OrderType(models.TextChoices):
        DELIVERY = 'DELIVERY', 'Home Delivery'
        PICKUP = 'PICKUP', 'Self Pickup'
        DINE_IN = 'DINE_IN', 'Dine-In'

    class Status(models.TextChoices):
        PLACED = 'PLACED', 'Placed'
        CONFIRMED = 'CONFIRMED', 'Confirmed'
        PREPARING = 'PREPARING', 'Preparing'
        READY = 'READY', 'Ready'
        OUT_FOR_DELIVERY = 'OUT_FOR_DELIVERY', 'Out for Delivery'
        COMPLETED = 'COMPLETED', 'Completed'
        CANCELLED = 'CANCELLED', 'Cancelled'
        REJECTED = 'REJECTED', 'Rejected'

    class PaymentMethod(models.TextChoices):
        ONLINE = 'ONLINE', 'Online Payment (Sandbox)'
        COD = 'COD', 'Cash on Delivery'

    class PaymentStatus(models.TextChoices):
        PENDING = 'PENDING', 'Pending'
        PAID = 'PAID', 'Paid'
        FAILED = 'FAILED', 'Failed'
        REFUNDED = 'REFUNDED', 'Refunded'

    # Allowed server-side state machine transitions
    ALLOWED_TRANSITIONS = {
        Status.PLACED: [Status.CONFIRMED, Status.REJECTED, Status.CANCELLED],
        Status.CONFIRMED: [Status.PREPARING, Status.CANCELLED, Status.REJECTED],
        Status.PREPARING: [Status.READY, Status.CANCELLED],
        Status.READY: [Status.OUT_FOR_DELIVERY, Status.COMPLETED],
        Status.OUT_FOR_DELIVERY: [Status.COMPLETED],
        Status.COMPLETED: [],
        Status.CANCELLED: [],
        Status.REJECTED: [],
    }

    order_number = models.CharField(max_length=28, unique=True, db_index=True, editable=False)
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name='orders')
    order_type = models.CharField(max_length=15, choices=OrderType.choices, default=OrderType.DELIVERY)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PLACED, db_index=True)

    payment_method = models.CharField(max_length=15, choices=PaymentMethod.choices, default=PaymentMethod.COD)
    payment_status = models.CharField(
        max_length=15, choices=PaymentStatus.choices, default=PaymentStatus.PENDING, db_index=True
    )

    # Delivery / contact snapshots (immutable historical record)
    delivery_address = models.ForeignKey(
        'accounts.Address',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='orders',
    )
    delivery_address_snapshot = models.TextField(blank=True, default='')
    contact_name = models.CharField(max_length=120, default='')
    contact_phone = models.CharField(max_length=20, default='')

    # Money fields (always calculated strictly on backend)
    subtotal = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    discount_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    coupon_code = models.CharField(max_length=32, blank=True, default='')
    coupon_discount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    points_redeemed = models.PositiveIntegerField(default=0)
    points_discount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    tax_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    delivery_fee = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))
    total_amount = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))

    customer_notes = models.TextField(blank=True, default='')
    kitchen_notes = models.TextField(blank=True, default='')
    rejection_reason = models.CharField(max_length=255, blank=True, default='')

    # Phase 2: Time2Eat Scheduled Ordering
    is_scheduled = models.BooleanField(default=False, db_index=True)
    scheduled_for = models.DateTimeField(null=True, blank=True, db_index=True)
    time_slot = models.ForeignKey(
        'discovery.TimeSlot',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='orders',
    )
    time_slot_label_snapshot = models.CharField(max_length=80, blank=True, default='')

    # Phase 4: Scan2Dine QR Table Ordering
    dining_table = models.ForeignKey(
        'dining.DiningTable',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='orders',
    )
    table_label_snapshot = models.CharField(max_length=80, blank=True, default='')

    # Lifecycle timestamps
    estimated_ready_at = models.DateTimeField(null=True, blank=True)
    confirmed_at = models.DateTimeField(null=True, blank=True)
    preparing_at = models.DateTimeField(null=True, blank=True)
    ready_at = models.DateTimeField(null=True, blank=True)
    out_for_delivery_at = models.DateTimeField(null=True, blank=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    cancelled_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'orders_orders'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', '-created_at'], name='idx_order_user_dt'),
            models.Index(fields=['status', '-created_at'], name='idx_order_status_dt'),
            models.Index(fields=['payment_status', 'payment_method'], name='idx_order_payment'),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(total_amount__gte=0), name='chk_order_total_nonneg'),
        ]

    def __str__(self):
        return f'{self.order_number} ({self.get_status_display()})'

    def save(self, *args, **kwargs):
        if not self.order_number:
            self.order_number = f"FV{timezone.now().strftime('%y%m%d')}{uuid.uuid4().hex[:6].upper()}"
        super().save(*args, **kwargs)

    def can_transition_to(self, new_status: str) -> bool:
        allowed = self.ALLOWED_TRANSITIONS.get(self.status, [])
        if new_status == self.Status.OUT_FOR_DELIVERY and self.order_type != self.OrderType.DELIVERY:
            return False
        return new_status in allowed

    @property
    def is_cancellable_by_customer(self) -> bool:
        return self.status in (self.Status.PLACED,)

    @property
    def tracking_steps(self):
        if self.order_type == self.OrderType.DELIVERY:
            return [
                (self.Status.PLACED, 'Placed', 'bi-receipt'),
                (self.Status.CONFIRMED, 'Confirmed', 'bi-check2-circle'),
                (self.Status.PREPARING, 'Preparing', 'bi-fire'),
                (self.Status.READY, 'Ready', 'bi-bag-check'),
                (self.Status.OUT_FOR_DELIVERY, 'Out for Delivery', 'bi-bicycle'),
                (self.Status.COMPLETED, 'Delivered', 'bi-house-check'),
            ]
        return [
            (self.Status.PLACED, 'Placed', 'bi-receipt'),
            (self.Status.CONFIRMED, 'Confirmed', 'bi-check2-circle'),
            (self.Status.PREPARING, 'Preparing', 'bi-fire'),
            (self.Status.READY, 'Ready', 'bi-bag-check'),
            (self.Status.COMPLETED, 'Completed', 'bi-emoji-smile'),
        ]


class OrderItem(models.Model):
    """Snapshot of a purchased dish at the moment of checkout."""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='items')
    menu_item = models.ForeignKey(
        'menu.MenuItem',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='order_items',
    )
    item_name_snapshot = models.CharField(max_length=140)
    unit_price_snapshot = models.DecimalField(max_digits=10, decimal_places=2)
    dietary_type_snapshot = models.CharField(max_length=15, default='VEG')
    quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    line_total = models.DecimalField(max_digits=10, decimal_places=2)
    special_instructions = models.CharField(max_length=200, blank=True, default='')
    # Phase 2: FoodRescue trace
    is_food_rescue = models.BooleanField(default=False)
    rescue_listing = models.ForeignKey(
        'discovery.FoodRescueListing',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='order_items',
    )
    # Phase 3: BuildMyMeal snapshot
    customizations_snapshot = models.JSONField(default=list, blank=True)
    customization_summary = models.CharField(max_length=255, blank=True, default='')
    customization_extra_price = models.DecimalField(max_digits=10, decimal_places=2, default=Decimal('0.00'))

    class Meta:
        db_table = 'orders_order_items'
        constraints = [
            models.CheckConstraint(condition=Q(quantity__gte=1), name='chk_orderitem_qty_pos'),
        ]

    def __str__(self):
        return f'{self.item_name_snapshot} x {self.quantity} ({self.order.order_number})'


class OrderStatusHistory(models.Model):
    """Immutable audit log of every order status change."""

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='status_history')
    from_status = models.CharField(max_length=20, blank=True, default='')
    to_status = models.CharField(max_length=20)
    changed_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='order_status_changes',
    )
    note = models.CharField(max_length=255, blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = 'orders_status_history'
        ordering = ['created_at']
        indexes = [
            models.Index(fields=['order', 'created_at'], name='idx_history_order_dt'),
        ]

    def __str__(self):
        return f'{self.order.order_number}: {self.from_status} -> {self.to_status}'


class Payment(TimeStampedModel):
    """Payment transaction record supporting Mock Sandbox, Razorpay Test Mode, and COD."""

    class Gateway(models.TextChoices):
        MOCK = 'MOCK', 'Mock Sandbox'
        RAZORPAY_TEST = 'RAZORPAY_TEST', 'Razorpay Test Mode'
        COD = 'COD', 'Cash on Delivery'

    class Status(models.TextChoices):
        INITIATED = 'INITIATED', 'Initiated'
        PENDING = 'PENDING', 'Pending'
        SUCCESS = 'SUCCESS', 'Success'
        FAILED = 'FAILED', 'Failed'
        REFUNDED = 'REFUNDED', 'Refunded'

    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name='payments')
    transaction_id = models.CharField(max_length=64, unique=True, db_index=True, editable=False)
    gateway = models.CharField(max_length=20, choices=Gateway.choices, default=Gateway.MOCK)
    gateway_order_id = models.CharField(max_length=120, blank=True, default='')
    gateway_payment_id = models.CharField(max_length=120, blank=True, default='')
    gateway_signature = models.CharField(max_length=255, blank=True, default='')
    amount = models.DecimalField(max_digits=10, decimal_places=2)
    currency = models.CharField(max_length=8, default='INR')
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.INITIATED, db_index=True)
    raw_response = models.JSONField(default=dict, blank=True)
    verified_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'orders_payments'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['order', 'status'], name='idx_payment_order_status'),
        ]

    def __str__(self):
        return f'{self.transaction_id} ({self.status}) - ₹{self.amount}'

    def save(self, *args, **kwargs):
        if not self.transaction_id:
            self.transaction_id = f"TXN-{timezone.now().strftime('%y%m%d%H%M')}-{uuid.uuid4().hex[:8].upper()}"
        super().save(*args, **kwargs)
