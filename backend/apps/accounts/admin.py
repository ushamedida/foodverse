from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

from .models import Address, User


class AddressInline(admin.TabularInline):
    model = Address
    extra = 0
    fields = ('label', 'recipient_name', 'phone', 'address_line1', 'city', 'pincode', 'is_default')


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = ('username', 'email', 'first_name', 'last_name', 'phone', 'role', 'is_staff', 'is_active')
    list_filter = ('role', 'is_staff', 'is_active')
    search_fields = ('username', 'email', 'first_name', 'last_name', 'phone')
    inlines = [AddressInline]
    fieldsets = BaseUserAdmin.fieldsets + (
        ('FOODVERSE Profile', {'fields': ('phone', 'role', 'avatar', 'date_of_birth', 'email_verified')}),
    )


@admin.register(Address)
class AddressAdmin(admin.ModelAdmin):
    list_display = ('user', 'label', 'recipient_name', 'city', 'pincode', 'is_default')
    list_filter = ('label', 'city', 'is_default')
    search_fields = ('user__email', 'recipient_name', 'address_line1', 'city', 'pincode')
