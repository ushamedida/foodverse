from django.contrib import admin

from .models import CelebrationBooking, CelebrationPackage, DiningTable, TableReservation


@admin.register(DiningTable)
class DiningTableAdmin(admin.ModelAdmin):
    list_display = ('table_number', 'label', 'zone', 'capacity', 'qr_token', 'is_active')
    list_filter = ('zone', 'is_active')
    list_editable = ('is_active',)


@admin.register(TableReservation)
class TableReservationAdmin(admin.ModelAdmin):
    list_display = ('booking_code', 'table', 'user', 'reservation_date', 'time_slot', 'guest_count', 'status')
    list_filter = ('status', 'reservation_date', 'time_slot')
    search_fields = ('booking_code', 'contact_name', 'contact_phone')


@admin.register(CelebrationPackage)
class CelebrationPackageAdmin(admin.ModelAdmin):
    list_display = ('name', 'occasion_type', 'base_price', 'max_guests', 'is_active')
    list_filter = ('occasion_type', 'is_active')
    prepopulated_fields = {'slug': ('name',)}


@admin.register(CelebrationBooking)
class CelebrationBookingAdmin(admin.ModelAdmin):
    list_display = ('booking_code', 'package', 'user', 'event_date', 'event_time', 'guest_count', 'package_price_snapshot', 'status')
    list_filter = ('status', 'event_date', 'package')
    search_fields = ('booking_code', 'honoree_name', 'contact_name')
