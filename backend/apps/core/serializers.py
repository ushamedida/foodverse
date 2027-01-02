from rest_framework import serializers

from .models import FAQItem, Notification, RestaurantSettings, SupportTicket


class RestaurantSettingsSerializer(serializers.ModelSerializer):
    class Meta:
        model = RestaurantSettings
        fields = [
            'id', 'name', 'tagline', 'description', 'phone', 'email',
            'address_line', 'city', 'state', 'pincode', 'latitude', 'longitude',
            'delivery_radius_km', 'delivery_fee', 'free_delivery_above',
            'tax_rate_percent', 'min_order_amount', 'opening_time', 'closing_time',
            'is_open', 'is_accepting_orders', 'estimated_prep_minutes',
        ]
        read_only_fields = fields


class NotificationSerializer(serializers.ModelSerializer):
    notif_type_display = serializers.CharField(source='get_notif_type_display', read_only=True)

    class Meta:
        model = Notification
        fields = [
            'id', 'notif_type', 'notif_type_display', 'title', 'message',
            'link_url', 'is_read', 'read_at', 'created_at',
        ]
        read_only_fields = ['id', 'notif_type', 'title', 'message', 'link_url', 'read_at', 'created_at']


class FAQItemSerializer(serializers.ModelSerializer):
    category_display = serializers.CharField(source='get_category_display', read_only=True)

    class Meta:
        model = FAQItem
        fields = ['id', 'category', 'category_display', 'question', 'answer', 'display_order']


class SupportTicketSerializer(serializers.ModelSerializer):
    category_display = serializers.CharField(source='get_category_display', read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    order_number = serializers.CharField(source='order.order_number', read_only=True, default=None)

    class Meta:
        model = SupportTicket
        fields = [
            'id', 'ticket_number', 'order', 'order_number', 'category', 'category_display',
            'subject', 'message', 'status', 'status_display', 'staff_response',
            'resolved_at', 'created_at', 'updated_at',
        ]
        read_only_fields = [
            'id', 'ticket_number', 'status', 'staff_response',
            'resolved_at', 'created_at', 'updated_at',
        ]

    def validate_order(self, order):
        request = self.context.get('request')
        if order and request and order.user_id != request.user.id:
            raise serializers.ValidationError('You can only link tickets to your own orders.')
        return order
