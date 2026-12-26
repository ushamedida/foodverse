from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone


class TimeStampedModel(models.Model):
    """Abstract base model providing created/updated audit timestamps."""

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True


class RestaurantSettings(TimeStampedModel):
    """Single-restaurant operational profile and checkout fee rules."""

    name = models.CharField(max_length=120, default='FOODVERSE')
    tagline = models.CharField(max_length=200, default='Your Restaurant. Your Food. Your Experience.')
    description = models.TextField(
        blank=True,
        default='Crafted Indian dining & smart ordering, straight from our kitchen to your table.',
    )
    phone = models.CharField(max_length=20, default='+91 98765 43210')
    email = models.EmailField(default='hello@foodverse.local')
    address_line = models.CharField(max_length=255, default='42 Spice Courtyard, MG Road')
    city = models.CharField(max_length=80, default='Bengaluru')
    state = models.CharField(max_length=80, default='Karnataka')
    pincode = models.CharField(max_length=12, default='560001')
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True, default=Decimal('12.971599'))
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True, default=Decimal('77.594566'))

    # Pricing & delivery rules (server-side source of truth)
    delivery_radius_km = models.DecimalField(max_digits=5, decimal_places=2, default=Decimal('10.00'))
    delivery_fee = models.DecimalField(
        max_digits=8, decimal_places=2, default=Decimal('40.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    free_delivery_above = models.DecimalField(
        max_digits=10, decimal_places=2, default=Decimal('499.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    tax_rate_percent = models.DecimalField(
        max_digits=5, decimal_places=2, default=Decimal('5.00'),
        validators=[MinValueValidator(Decimal('0.00')), MaxValueValidator(Decimal('30.00'))],
        help_text='GST percentage applied to order subtotal after discounts.',
    )
    min_order_amount = models.DecimalField(
        max_digits=8, decimal_places=2, default=Decimal('99.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )

    # Hours & availability
    opening_time = models.TimeField(default='10:00:00')
    closing_time = models.TimeField(default='23:00:00')
    is_open = models.BooleanField(default=True)
    is_accepting_orders = models.BooleanField(default=True)
    estimated_prep_minutes = models.PositiveIntegerField(default=25)

    class Meta:
        db_table = 'core_restaurant_settings'
        verbose_name = 'Restaurant Settings'
        verbose_name_plural = 'Restaurant Settings'

    def __str__(self):
        return f'{self.name} ({self.city})'

    @classmethod
    def get_solo(cls):
        """Return the singleton restaurant config, creating defaults if missing."""
        obj, _ = cls.objects.get_or_create(pk=1)
        return obj


class Notification(TimeStampedModel):
    """In-app notifications for order, booking, loyalty, and support updates."""

    class NotificationType(models.TextChoices):
        ORDER = 'ORDER', 'Order Update'
        PAYMENT = 'PAYMENT', 'Payment Update'
        SUPPORT = 'SUPPORT', 'Support Update'
        BOOKING = 'BOOKING', 'Booking Update'
        REWARD = 'REWARD', 'Reward Update'
        SYSTEM = 'SYSTEM', 'System'

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='notifications',
    )
    notif_type = models.CharField(
        max_length=20,
        choices=NotificationType.choices,
        default=NotificationType.ORDER,
        db_index=True,
    )
    title = models.CharField(max_length=140)
    message = models.TextField()
    link_url = models.CharField(max_length=255, blank=True, default='')
    is_read = models.BooleanField(default=False, db_index=True)
    read_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'core_notifications'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', 'is_read', '-created_at'], name='idx_notif_user_read_dt'),
        ]

    def __str__(self):
        return f'{self.user} - {self.title}'

    def mark_read(self):
        if not self.is_read:
            self.is_read = True
            self.read_at = timezone.now()
            self.save(update_fields=['is_read', 'read_at', 'updated_at'])


class FAQItem(TimeStampedModel):
    """Frequently Asked Questions shown on the Help & Support page."""

    class FAQCategory(models.TextChoices):
        ORDERING = 'ORDERING', 'Ordering'
        DELIVERY = 'DELIVERY', 'Delivery & Pickup'
        PAYMENT = 'PAYMENT', 'Payments & Refunds'
        ACCOUNT = 'ACCOUNT', 'Account'
        OTHER = 'OTHER', 'Other'

    category = models.CharField(max_length=20, choices=FAQCategory.choices, default=FAQCategory.ORDERING)
    question = models.CharField(max_length=255)
    answer = models.TextField()
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = 'core_faq_items'
        ordering = ['display_order', 'id']

    def __str__(self):
        return self.question


class SupportTicket(TimeStampedModel):
    """Customer Help/Support tickets linked optionally to an order."""

    class Category(models.TextChoices):
        ORDER_ISSUE = 'ORDER_ISSUE', 'Order Issue'
        PAYMENT = 'PAYMENT', 'Payment / Refund'
        DELIVERY = 'DELIVERY', 'Delivery Delay'
        QUALITY = 'QUALITY', 'Food Quality'
        FEEDBACK = 'FEEDBACK', 'Feedback'
        OTHER = 'OTHER', 'Other'

    class Status(models.TextChoices):
        OPEN = 'OPEN', 'Open'
        IN_PROGRESS = 'IN_PROGRESS', 'In Progress'
        RESOLVED = 'RESOLVED', 'Resolved'
        CLOSED = 'CLOSED', 'Closed'

    ticket_number = models.CharField(max_length=24, unique=True, db_index=True, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='support_tickets',
    )
    order = models.ForeignKey(
        'orders.Order',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='support_tickets',
    )
    category = models.CharField(max_length=20, choices=Category.choices, default=Category.ORDER_ISSUE)
    subject = models.CharField(max_length=160)
    message = models.TextField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.OPEN, db_index=True)
    staff_response = models.TextField(blank=True, default='')
    resolved_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        db_table = 'core_support_tickets'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['status', '-created_at'], name='idx_ticket_status_dt'),
        ]

    def __str__(self):
        return f'{self.ticket_number} - {self.subject}'

    def save(self, *args, **kwargs):
        if not self.ticket_number:
            import uuid
            self.ticket_number = f"TKT-{timezone.now().strftime('%y%m%d')}-{uuid.uuid4().hex[:5].upper()}"
        if self.status in (self.Status.RESOLVED, self.Status.CLOSED) and not self.resolved_at:
            self.resolved_at = timezone.now()
        super().save(*args, **kwargs)
