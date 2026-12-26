import uuid
from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

from apps.core.models import TimeStampedModel


class DiningTable(TimeStampedModel):
    """
    Module 8 & 9 — Physical restaurant table with unique QR token for Scan2Dine
    and capacity/zone metadata for TableBook.
    """

    class Zone(models.TextChoices):
        INDOOR = 'INDOOR', 'Indoor AC Dining'
        COURTYARD = 'COURTYARD', 'Open Courtyard'
        FAMILY = 'FAMILY', 'Family Booth'
        PRIVATE = 'PRIVATE', 'Private Lounge'

    table_number = models.CharField(max_length=12, unique=True)
    label = models.CharField(max_length=60, help_text='e.g., Table T1 (Window Seat)')
    zone = models.CharField(max_length=15, choices=Zone.choices, default=Zone.INDOOR)
    capacity = models.PositiveSmallIntegerField(
        default=4, validators=[MinValueValidator(1), MaxValueValidator(20)]
    )
    qr_token = models.CharField(max_length=48, unique=True, db_index=True, editable=False)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = 'dining_tables'
        ordering = ['table_number']

    def __str__(self):
        return f'{self.table_number} — {self.label} ({self.capacity} seats)'

    def save(self, *args, **kwargs):
        if not self.qr_token:
            self.qr_token = f'fvtbl_{uuid.uuid4().hex[:14]}'
        super().save(*args, **kwargs)


class TableReservation(TimeStampedModel):
    """
    Module 9 — TableBook: Live table reservation with instant confirmation.
    """

    class Status(models.TextChoices):
        CONFIRMED = 'CONFIRMED', 'Confirmed'
        SEATED = 'SEATED', 'Seated'
        COMPLETED = 'COMPLETED', 'Completed'
        CANCELLED = 'CANCELLED', 'Cancelled'
        NO_SHOW = 'NO_SHOW', 'No Show'

    TIME_SLOT_CHOICES = [
        ('12:00 PM', '12:00 PM – 1:15 PM (Lunch)'),
        ('1:30 PM', '1:30 PM – 2:45 PM (Lunch)'),
        ('5:30 PM', '5:30 PM – 6:45 PM (Evening)'),
        ('7:00 PM', '7:00 PM – 8:15 PM (Dinner)'),
        ('8:30 PM', '8:30 PM – 9:45 PM (Dinner)'),
        ('9:45 PM', '9:45 PM – 11:00 PM (Late Dinner)'),
    ]

    booking_code = models.CharField(max_length=24, unique=True, db_index=True, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='table_reservations'
    )
    table = models.ForeignKey(
        DiningTable, on_delete=models.PROTECT, related_name='reservations'
    )
    reservation_date = models.DateField(db_index=True)
    time_slot = models.CharField(max_length=20, choices=TIME_SLOT_CHOICES, db_index=True)
    guest_count = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(20)])
    contact_name = models.CharField(max_length=120)
    contact_phone = models.CharField(max_length=20)
    special_request = models.CharField(max_length=255, blank=True, default='')
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.CONFIRMED, db_index=True)

    class Meta:
        db_table = 'dining_table_reservations'
        ordering = ['reservation_date', 'time_slot', '-created_at']
        indexes = [
            models.Index(fields=['reservation_date', 'time_slot', 'status'], name='idx_res_date_slot_st'),
        ]

    def __str__(self):
        return f'{self.booking_code} — {self.table.table_number} ({self.reservation_date} {self.time_slot})'

    def save(self, *args, **kwargs):
        if not self.booking_code:
            self.booking_code = f"TB-{timezone.now().strftime('%y%m%d')}-{uuid.uuid4().hex[:5].upper()}"
        super().save(*args, **kwargs)


class CelebrationPackage(TimeStampedModel):
    """
    Module 10 — CelebrationBox: Selectable birthday/anniversary packages.
    """

    class OccasionType(models.TextChoices):
        BIRTHDAY = 'BIRTHDAY', 'Birthday Celebration'
        ANNIVERSARY = 'ANNIVERSARY', 'Anniversary Dinner'
        FAMILY = 'FAMILY', 'Family Get-Together'
        DATE_NIGHT = 'DATE_NIGHT', 'Romantic Candlelight'
        CORPORATE = 'CORPORATE', 'Team Celebration'

    name = models.CharField(max_length=120)
    slug = models.SlugField(max_length=140, unique=True)
    occasion_type = models.CharField(max_length=20, choices=OccasionType.choices, default=OccasionType.BIRTHDAY)
    description = models.TextField()
    base_price = models.DecimalField(
        max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal('0.00'))]
    )
    max_guests = models.PositiveSmallIntegerField(default=6)
    decorations_included = models.TextField(help_text='Decorations & setup included.')
    cake_included = models.CharField(max_length=140, blank=True, default='Custom 500g Celebration Cake')
    meal_arrangement = models.TextField(help_text='Included courses/mocktails/table service.')
    is_active = models.BooleanField(default=True, db_index=True)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = 'dining_celebration_packages'
        ordering = ['display_order', 'base_price']

    def __str__(self):
        return f'{self.name} (₹{self.base_price})'


class CelebrationBooking(TimeStampedModel):
    """
    Module 10 — CelebrationBox customer advance booking.
    """

    class Status(models.TextChoices):
        REQUESTED = 'REQUESTED', 'Pending Confirmation'
        CONFIRMED = 'CONFIRMED', 'Confirmed'
        PREPARING = 'PREPARING', 'Setting Up'
        COMPLETED = 'COMPLETED', 'Completed'
        CANCELLED = 'CANCELLED', 'Cancelled'

    booking_code = models.CharField(max_length=24, unique=True, db_index=True, editable=False)
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='celebration_bookings'
    )
    package = models.ForeignKey(
        CelebrationPackage, on_delete=models.PROTECT, related_name='bookings'
    )
    event_date = models.DateField(db_index=True)
    event_time = models.CharField(max_length=20, choices=TableReservation.TIME_SLOT_CHOICES, default='7:00 PM')
    guest_count = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(30)])
    honoree_name = models.CharField(max_length=120, blank=True, default='', help_text='Birthday person / couple name.')
    cake_message = models.CharField(max_length=140, blank=True, default='')
    decoration_notes = models.TextField(blank=True, default='')
    contact_name = models.CharField(max_length=120)
    contact_phone = models.CharField(max_length=20)
    package_price_snapshot = models.DecimalField(max_digits=10, decimal_places=2)
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.CONFIRMED, db_index=True)

    class Meta:
        db_table = 'dining_celebration_bookings'
        ordering = ['event_date', 'event_time', '-created_at']

    def __str__(self):
        return f'{self.booking_code} — {self.package.name} ({self.event_date})'

    def save(self, *args, **kwargs):
        if not self.booking_code:
            self.booking_code = f"CB-{timezone.now().strftime('%y%m%d')}-{uuid.uuid4().hex[:5].upper()}"
        if not self.package_price_snapshot and self.package_id:
            self.package_price_snapshot = self.package.base_price
        super().save(*args, **kwargs)
