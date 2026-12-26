from decimal import Decimal

from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models
from django.db.models import Q

from apps.core.models import TimeStampedModel


class TasteProfile(TimeStampedModel):
    """
    Module 5 — TasteProfile: Saved food preferences & favorites for smart recommendations.
    """

    class DietaryPref(models.TextChoices):
        ANY = 'ANY', 'No Restriction (All)'
        VEG = 'VEG', 'Vegetarian Only'
        VEGAN = 'VEGAN', 'Vegan Only'
        EGG = 'EGG', 'Veg + Egg'
        NON_VEG = 'NON_VEG', 'Non-Vegetarian'

    class SpicePref(models.TextChoices):
        ANY = 'ANY', 'Any Spice'
        NONE = 'NONE', 'No Spice'
        MILD = 'MILD', 'Mild'
        MEDIUM = 'MEDIUM', 'Medium'
        SPICY = 'SPICY', 'Spicy'
        EXTRA_SPICY = 'EXTRA_SPICY', 'Extra Spicy'

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='taste_profile',
    )
    dietary_preference = models.CharField(max_length=15, choices=DietaryPref.choices, default=DietaryPref.ANY)
    spice_preference = models.CharField(max_length=15, choices=SpicePref.choices, default=SpicePref.MEDIUM)
    preferred_max_budget = models.DecimalField(
        max_digits=10, decimal_places=2, null=True, blank=True,
        validators=[MinValueValidator(Decimal('1.00'))],
    )
    avoid_allergens = models.CharField(
        max_length=255, blank=True, default='',
        help_text='Comma-separated allergens to avoid, e.g. Dairy, Tree Nuts, Gluten.',
    )
    preferred_categories = models.ManyToManyField(
        'menu.Category', blank=True, related_name='taste_profiles',
    )
    favorite_items = models.ManyToManyField(
        'menu.MenuItem', blank=True, related_name='favorited_by',
    )

    class Meta:
        db_table = 'experience_taste_profiles'

    def __str__(self):
        return f'TasteProfile({self.user})'

    @property
    def avoid_allergens_list(self):
        return [a.strip().lower() for a in self.avoid_allergens.split(',') if a.strip()]


class CustomizationGroup(TimeStampedModel):
    """
    Module 6 — BuildMyMeal: Restaurant-configured customization group
    (e.g., Portion Size, Spice Level, Add-ons & Toppings).
    """

    class SelectionType(models.TextChoices):
        SINGLE = 'SINGLE', 'Single Choice'
        MULTI = 'MULTI', 'Multiple Choice'

    name = models.CharField(max_length=100)
    description = models.CharField(max_length=200, blank=True, default='')
    selection_type = models.CharField(max_length=10, choices=SelectionType.choices, default=SelectionType.MULTI)
    is_required = models.BooleanField(default=False)
    max_selections = models.PositiveSmallIntegerField(default=4)
    menu_items = models.ManyToManyField(
        'menu.MenuItem', related_name='customization_groups', blank=True,
    )
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = 'experience_customization_groups'
        ordering = ['display_order', 'name']

    def __str__(self):
        return f'{self.name} ({self.get_selection_type_display()})'


class CustomizationOption(TimeStampedModel):
    """Individual choice inside a BuildMyMeal CustomizationGroup."""

    group = models.ForeignKey(CustomizationGroup, on_delete=models.CASCADE, related_name='options')
    name = models.CharField(max_length=100)
    extra_price = models.DecimalField(
        max_digits=8, decimal_places=2, default=Decimal('0.00'),
        validators=[MinValueValidator(Decimal('0.00'))],
    )
    is_default = models.BooleanField(default=False)
    is_available = models.BooleanField(default=True, db_index=True)
    display_order = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = 'experience_customization_options'
        ordering = ['display_order', 'extra_price', 'name']
        constraints = [
            models.CheckConstraint(condition=Q(extra_price__gte=0), name='chk_custopt_price_nonneg'),
        ]

    def __str__(self):
        price_str = f' (+₹{self.extra_price})' if self.extra_price > 0 else ' (Free)'
        return f'{self.group.name}: {self.name}{price_str}'


class ChatSession(TimeStampedModel):
    """Module 7 — FoodBot conversation session."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE,
        null=True, blank=True, related_name='foodbot_sessions',
    )
    session_key = models.CharField(max_length=64, blank=True, default='', db_index=True)
    title = models.CharField(max_length=120, default='FoodBot Chat')

    class Meta:
        db_table = 'experience_chat_sessions'
        ordering = ['-updated_at']

    def __str__(self):
        return f'FoodBot Session #{self.pk}'


class ChatMessage(TimeStampedModel):
    """Individual message in a FoodBot session."""

    class Sender(models.TextChoices):
        USER = 'USER', 'User'
        BOT = 'BOT', 'FoodBot'

    session = models.ForeignKey(ChatSession, on_delete=models.CASCADE, related_name='messages')
    sender = models.CharField(max_length=10, choices=Sender.choices)
    message = models.TextField()
    recommended_items = models.JSONField(default=list, blank=True)

    class Meta:
        db_table = 'experience_chat_messages'
        ordering = ['created_at']

    def __str__(self):
        return f'{self.sender}: {self.message[:40]}'
