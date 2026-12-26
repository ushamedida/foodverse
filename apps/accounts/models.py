from django.contrib.auth.models import AbstractUser
from django.core.validators import RegexValidator
from django.db import models

from apps.core.models import TimeStampedModel

phone_validator = RegexValidator(
    regex=r'^\+?[0-9\s\-]{8,15}$',
    message='Enter a valid phone number (8-15 digits).',
)


class User(AbstractUser):
    """Custom user supporting Customer, Staff, and Admin roles."""

    class Role(models.TextChoices):
        CUSTOMER = 'CUSTOMER', 'Customer'
        STAFF = 'STAFF', 'Restaurant Staff'
        ADMIN = 'ADMIN', 'Restaurant Admin'

    email = models.EmailField(unique=True, db_index=True)
    phone = models.CharField(max_length=20, blank=True, default='', validators=[phone_validator])
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.CUSTOMER, db_index=True)
    avatar = models.ImageField(upload_to='avatars/', null=True, blank=True)
    date_of_birth = models.DateField(null=True, blank=True)
    email_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    REQUIRED_FIELDS = ['email']

    class Meta:
        db_table = 'accounts_users'
        verbose_name = 'User'
        verbose_name_plural = 'Users'

    def __str__(self):
        return self.get_full_name() or self.username

    @property
    def is_restaurant_staff(self) -> bool:
        return self.is_superuser or self.is_staff or self.role in (self.Role.STAFF, self.Role.ADMIN)

    def save(self, *args, **kwargs):
        if self.email:
            self.email = self.email.strip().lower()
        if self.is_superuser:
            self.role = self.Role.ADMIN
            self.is_staff = True
        elif self.role in (self.Role.STAFF, self.Role.ADMIN):
            self.is_staff = True
        super().save(*args, **kwargs)


class Address(TimeStampedModel):
    """Customer saved delivery addresses."""

    class Label(models.TextChoices):
        HOME = 'HOME', 'Home'
        WORK = 'WORK', 'Work'
        OTHER = 'OTHER', 'Other'

    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name='addresses')
    label = models.CharField(max_length=15, choices=Label.choices, default=Label.HOME)
    recipient_name = models.CharField(max_length=120)
    phone = models.CharField(max_length=20, validators=[phone_validator])
    address_line1 = models.CharField(max_length=255)
    address_line2 = models.CharField(max_length=255, blank=True, default='')
    landmark = models.CharField(max_length=150, blank=True, default='')
    city = models.CharField(max_length=80)
    state = models.CharField(max_length=80)
    pincode = models.CharField(max_length=12)
    latitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    longitude = models.DecimalField(max_digits=9, decimal_places=6, null=True, blank=True)
    is_default = models.BooleanField(default=False)

    class Meta:
        db_table = 'accounts_addresses'
        verbose_name = 'Address'
        verbose_name_plural = 'Addresses'
        ordering = ['-is_default', '-created_at']
        indexes = [
            models.Index(fields=['user', 'is_default'], name='idx_addr_user_default'),
        ]

    def __str__(self):
        return f'{self.label}: {self.address_line1}, {self.city}'

    def formatted(self) -> str:
        parts = [self.address_line1, self.address_line2, self.landmark, f'{self.city}, {self.state} - {self.pincode}']
        return ', '.join([p for p in parts if p])

    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if self.is_default:
            Address.objects.filter(user=self.user).exclude(pk=self.pk).update(is_default=False)
        elif not Address.objects.filter(user=self.user, is_default=True).exists():
            Address.objects.filter(pk=self.pk).update(is_default=True)
            self.is_default = True
