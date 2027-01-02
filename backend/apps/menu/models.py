from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Avg, Count, Q
from django.utils.text import slugify

from apps.core.models import TimeStampedModel


class Category(TimeStampedModel):
    """Dynamic food menu categories managed by the restaurant."""

    name = models.CharField(max_length=80, unique=True)
    slug = models.SlugField(max_length=95, unique=True, blank=True)
    description = models.CharField(max_length=255, blank=True, default='')
    icon_class = models.CharField(max_length=60, default='bi-grid')
    image = models.ImageField(upload_to='categories/', null=True, blank=True)
    display_order = models.PositiveIntegerField(default=0)
    is_active = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = 'menu_categories'
        verbose_name = 'Category'
        verbose_name_plural = 'Categories'
        ordering = ['display_order', 'name']

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            self.slug = slugify(self.name)
        super().save(*args, **kwargs)


class MenuItem(TimeStampedModel):
    """Single-restaurant dish catalog item. FoodDNA & BuildMyMeal attach via 1:1/FK in Phases 2-3."""

    class DietaryType(models.TextChoices):
        VEG = 'VEG', 'Vegetarian'
        NON_VEG = 'NON_VEG', 'Non-Vegetarian'
        VEGAN = 'VEGAN', 'Vegan'
        EGG = 'EGG', 'Egg'

    class SpiceLevel(models.TextChoices):
        NONE = 'NONE', 'No Spice'
        MILD = 'MILD', 'Mild'
        MEDIUM = 'MEDIUM', 'Medium'
        SPICY = 'SPICY', 'Spicy'
        EXTRA_SPICY = 'EXTRA_SPICY', 'Extra Spicy'

    category = models.ForeignKey(Category, on_delete=models.PROTECT, related_name='items')
    name = models.CharField(max_length=140, db_index=True)
    slug = models.SlugField(max_length=160, unique=True, blank=True)
    short_description = models.CharField(max_length=220, blank=True, default='')
    description = models.TextField(blank=True, default='')

    price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0.00'))],
        db_index=True,
    )
    compare_at_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        null=True,
        blank=True,
        validators=[MinValueValidator(Decimal('0.00'))],
        help_text='Optional original price to show savings badge.',
    )

    dietary_type = models.CharField(
        max_length=15, choices=DietaryType.choices, default=DietaryType.VEG, db_index=True
    )
    spice_level = models.CharField(
        max_length=15, choices=SpiceLevel.choices, default=SpiceLevel.MEDIUM, db_index=True
    )
    prep_time_minutes = models.PositiveIntegerField(default=20)
    serving_size = models.CharField(max_length=60, default='1 plate (Serves 1)')

    image = models.ImageField(upload_to='dishes/', null=True, blank=True)
    image_url = models.CharField(
        max_length=255,
        blank=True,
        default='',
        help_text='Optional static or external image URL fallback.',
    )

    is_available = models.BooleanField(default=True, db_index=True)
    is_featured = models.BooleanField(default=False, db_index=True)
    is_bestseller = models.BooleanField(default=False, db_index=True)
    display_order = models.PositiveIntegerField(default=0)

    # Cached aggregate ratings updated atomically on review save/delete
    rating_avg = models.DecimalField(max_digits=3, decimal_places=2, default=Decimal('0.00'))
    rating_count = models.PositiveIntegerField(default=0)

    class Meta:
        db_table = 'menu_items'
        ordering = ['display_order', '-is_bestseller', 'name']
        indexes = [
            models.Index(fields=['category', 'is_available'], name='idx_item_cat_avail'),
            models.Index(fields=['dietary_type', 'spice_level', 'price'], name='idx_item_filter'),
            models.Index(fields=['is_featured', 'is_available'], name='idx_item_featured'),
        ]
        constraints = [
            models.CheckConstraint(condition=Q(price__gte=0), name='chk_menuitem_price_nonneg'),
        ]

    def __str__(self):
        return self.name

    def save(self, *args, **kwargs):
        if not self.slug:
            base_slug = slugify(self.name)
            slug = base_slug
            counter = 1
            while MenuItem.objects.filter(slug=slug).exclude(pk=self.pk).exists():
                slug = f'{base_slug}-{counter}'
                counter += 1
            self.slug = slug
        super().save(*args, **kwargs)

    @property
    def display_image(self) -> str:
        if self.image:
            return self.image.url
        if self.image_url:
            return self.image_url
        return '/static/img/dishes/default-dish.svg'

    @property
    def discount_percent(self) -> int:
        if self.compare_at_price and self.compare_at_price > self.price:
            diff = self.compare_at_price - self.price
            return int(round((diff / self.compare_at_price) * 100))
        return 0

    def recalculate_rating(self):
        stats = self.reviews.filter(is_visible=True).aggregate(
            avg=Avg('rating'),
            cnt=Count('id'),
        )
        self.rating_avg = Decimal(str(round(stats['avg'] or 0, 2)))
        self.rating_count = stats['cnt'] or 0
        self.save(update_fields=['rating_avg', 'rating_count', 'updated_at'])


class Review(TimeStampedModel):
    """Customer rating and review for a menu item."""

    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='reviews')
    menu_item = models.ForeignKey(MenuItem, on_delete=models.CASCADE, related_name='reviews')
    order = models.ForeignKey(
        'orders.Order',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='reviews',
    )
    rating = models.PositiveSmallIntegerField(validators=[MinValueValidator(1), MaxValueValidator(5)])
    title = models.CharField(max_length=120, blank=True, default='')
    comment = models.TextField(blank=True, default='')
    is_verified_purchase = models.BooleanField(default=False)
    is_visible = models.BooleanField(default=True, db_index=True)

    class Meta:
        db_table = 'menu_reviews'
        ordering = ['-created_at']
        constraints = [
            models.UniqueConstraint(fields=['user', 'menu_item'], name='uniq_review_user_item'),
            models.CheckConstraint(
                condition=Q(rating__gte=1) & Q(rating__lte=5),
                name='chk_review_rating_1_5',
            ),
        ]
        indexes = [
            models.Index(fields=['menu_item', 'is_visible', '-created_at'], name='idx_review_item_vis'),
        ]

    def __str__(self):
        return f'{self.menu_item.name} - {self.rating}★ by {self.user}'

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        self.menu_item.recalculate_rating()

    def delete(self, *args, **kwargs):
        item = self.menu_item
        super().delete(*args, **kwargs)
        item.recalculate_rating()
