from django.contrib import admin

from .models import FAQItem, Notification, RestaurantSettings, SupportTicket


@admin.register(RestaurantSettings)
class RestaurantSettingsAdmin(admin.ModelAdmin):
    list_display = ('name', 'city', 'phone', 'is_open', 'is_accepting_orders', 'delivery_fee', 'tax_rate_percent')

    def has_add_permission(self, request):
        # Singleton record
        return not RestaurantSettings.objects.exists()


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('title', 'user', 'notif_type', 'is_read', 'created_at')
    list_filter = ('notif_type', 'is_read')
    search_fields = ('title', 'message', 'user__email', 'user__username')


@admin.register(FAQItem)
class FAQItemAdmin(admin.ModelAdmin):
    list_display = ('question', 'category', 'display_order', 'is_active')
    list_filter = ('category', 'is_active')
    list_editable = ('display_order', 'is_active')
    search_fields = ('question', 'answer')


@admin.register(SupportTicket)
class SupportTicketAdmin(admin.ModelAdmin):
    list_display = ('ticket_number', 'subject', 'user', 'category', 'status', 'created_at')
    list_filter = ('status', 'category')
    search_fields = ('ticket_number', 'subject', 'message', 'user__email')
    readonly_fields = ('ticket_number', 'created_at', 'updated_at', 'resolved_at')
