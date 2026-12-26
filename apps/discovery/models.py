from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q
from django.utils import timezone

from apps.core.models import TimeStampedModel


class FoodDNA(TimeStampedModel):
    """
    Module 1 — FoodDNA: Complete dish transparency before ordering.
    Stores ingredients, nutrition facts, allergens, dietary tags, and prep details.
    """

    menu_item = models.OneToOneField(
        'menu.MenuItem',
        on_delete=models.CASCADE,
        related_name='food_dna',
    )
    ingredients = models.TextField(
        help_text='Comma-separated list of key ingredients.'
    )
    allergens = models.CharField(
        max_length=255,
        blank=True,
        default='',
        help_text='e.g., Dairy, Nuts, Gluten, Soy (leave blank if none).',
    )
    dietary_tags = models.CharField(
        max_length=255,
        blank=True,
        default='',
        help_text='e.g., Gluten-Free, High-Protein, Chef-Special, Nut-Free.',
    )

    # Nutrition facts (per serving)
    portion_weight_grams = models.PositiveIntegerField(default=300)
    calories_kcal = models.PositiveIntegerField(default=0)
    protein_g = models.DecimalField(max_digits=6, decimal_places=1, default=Decimal('0.0'))
    carbs_g = models.DecimalField(max_digits=6, decimal_places=1, default=Decimal('0.0'))
    fat_g = models.DecimalField(max_digits=6, decimal_places=1, default=Decimal('0.0'))
    fiber_g = models.DecimalField(max_digits=6, decimal_places=1, default=Decimal('0.0'))
    sugar_g = models.DecimalField(max_digits=6, decimal_places=1, default=Decimal('0.0'))
    sodium_mg = models.PositiveIntegerField(default=0)

    # Preparation transparency
    cooking_method = models.CharField(max_length=120, blank=True, default='Freshly cooked to order')
    preparation_notes = models.TextField(blank=True, default='')
    oil_type = models.CharField(max_length=80, blank=True, default='Cold-pressed / Pure Ghee')
    shelf_life_hours = models.PositiveSmallIntegerField(default=4, help_text='Best consumed within (hours).')

    class Meta:
        db_table = 'menu_food_dna'
        verbose_name = 'FoodDNA Profile'
        verbose_name_plural = 'FoodDNA Profiles'

    def __str__(self):
        return f'FoodDNA: {self.menu_item.name}'

    @property
    def ingredients_list(self):
        return [i.strip() for i in self.ingredients.split(',') if i.strip()]

    @property
    def allergens_list(self):
        return [a.strip() for a in self.allergens.split(',') if a.strip()]

    @property
    def tags_list(self):
        return [t.strip() for t in self.dietary_tags.split(',') if t.strip()]


class MysteryMealLog(TimeStampedModel):
    """
    Module 2 — MysteryMeal: Audit/history log of surprise meal picks for a customer.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='mystery_picks',
        null=True,
        blank=True,
    )
    menu_item = models.ForeignKey(
        'menu.MenuItem',
        on_delete=models.CASCADE,
        related_name='mystery_logs',
    )
    max_budget = models.DecimalField(max_digits=10, decimal_places=2)
    dietary_filter = models.CharField(max_length=15, blank=True, default='')
    spice_filter = models.CharField(max_length=15, blank=True, default='')
    category_filter = models.CharField(max_length=80, blank=True, default='')
    added_to_cart = models.BooleanField(default=False)

    class Meta:
        db_table = 'discovery_mystery_logs'
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['user', '-created_at'], name='idx_mystery_user_dt'),
        ]

    def __str__(self):
        return f'MysteryMeal: {self.menu_item.name} (<=₹{self.max_budget})'


class FoodRescueListing(TimeStampedModel):
    """
    Module 3 — FoodRescue: Safe surplus food listings with live stock & countdown deadline.
    All stock decrements happen atomically with select_for_update().
    """

    class Status(models.TextChoices):
        ACTIVE = 'ACTIVE', 'Active'
        SOLD_OUT = 'SOLD_OUT', 'Sold Out'
        EXPIRED = 'EXPIRED', 'Expired'
        PAUSED = 'PAUSED', 'Paused'

    menu_item = models.ForeignKey(
        'menu.MenuItem',
        on_delete=models.CASCADE,
        related_name='rescue_listings',
    )
    original_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    rescue_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.01'))],
    )
    initial_quantity = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    quantity_available = models.PositiveIntegerField(default=1)

    prepared_at = models.DateTimeField(default=timezone.now)
    collection_deadline = models.DateTimeField(db_index=True)
    safety_note = models.CharField(
        max_length=255,
        default='Prepared fresh today, held at safe kitchen temperature. Best enjoyed before deadline.',
    )
    status = models.CharField(max_length=15, choices=Status.choices, default=Status.ACTIVE, db_index=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_rescue_listings',
    )

    class Meta:
        db_table = 'discovery_food_rescue'
        ordering = ['collection_deadline', '-created_at']
        indexes = [
            models.Index(fields=['status', 'collection_deadline'], name='idx_rescue_status_dl'),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(quantity_available__gte=0), name='chk_rescue_qty_nonneg'),
            models.CheckConstraint(condition=Q(rescue_price__gt=0), name='chk_rescue_price_pos'),
        ]

    def __str__(self):
        return f'Rescue: {self.menu_item.name} (₹{self.rescue_price}, {self.quantity_available} left)'

    def save(self, *args, **kwargs):
        if not self.original_price and self.menu_item_id:
            self.original_price = self.menu_item.price
        if self.quantity_available == 0 and self.status == self.Status.ACTIVE:
            self.status = self.Status.SOLD_OUT
        elif self.quantity_available > 0 and self.status == self.Status.SOLD_OUT and self.collection_deadline > timezone.now():
            self.status = self.Status.ACTIVE
        super().save(*args, **kwargs)

    @property
    def is_expired(self) -> bool:
        return timezone.now() >= self.collection_deadline

    @property
    def is_orderable(self) -> bool:
        return self.status == self.Status.ACTIVE and self.quantity_available > 0 and not self.is_expired

    @property
    def discount_percent(self) -> int:
        if self.original_price and self.original_price > self.rescue_price:
            return int(round(((self.original_price - self.rescue_price) / self.original_price) * 100))
        return 0

    @property
    def savings_amount(self) -> Decimal:
        if self.original_price and self.original_price > self.rescue_price:
            return (self.original_price - self.rescue_price).quantize(Decimal('0.01'))
        return Decimal('0.00')

    @property
    def sold_percent(self) -> int:
        if self.initial_quantity <= 0:
            return 0
        sold = self.initial_quantity - self.quantity_available
        return int(round((sold / self.initial_quantity) * 100))


class TimeSlot(TimeStampedModel):
    """
    Module 4 — Time2Eat: Configurable pickup/delivery advance ordering slots.
    """

    class SlotType(models.TextChoices):
        BOTH = 'BOTH', 'Delivery & Pickup'
        DELIVERY = 'DELIVERY', 'Delivery Only'
        PICKUP = 'PICKUP', 'Pickup Only'

    label = models.CharField(max_length=60, help_text='e.g., 12:30 PM – 1:00 PM')
    start_time = models.TimeField()
    end_time = models.TimeField()
    slot_type = models.CharField(max_length=15, choices=SlotType.choices, default=SlotType.BOTH)
    max_orders = models.PositiveIntegerField(default=15, validators=[MinValueValidator(1)])
    lead_time_minutes = models.PositiveIntegerField(
        default=45,
        help_text='Minimum minutes before slot start required to book.',
    )
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = 'discovery_time_slots'
        ordering = ['display_order', 'start_time']

    def __str__(self):
        return f'{self.label} ({self.get_slot_type_display()})'
