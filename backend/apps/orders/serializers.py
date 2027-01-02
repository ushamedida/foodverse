from rest_framework import serializers

from apps.accounts.models import Address
from apps.menu.models import MenuItem

from .models import Cart, CartItem, Order, OrderItem, OrderStatusHistory, Payment
from .services import calculate_order_totals


class CartItemSerializer(serializers.ModelSerializer):
    menu_item_name = serializers.CharField(source='menu_item.name', read_only=True)
    menu_item_slug = serializers.CharField(source='menu_item.slug', read_only=True)
    unit_price = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    dietary_type = serializers.CharField(source='menu_item.dietary_type', read_only=True)
    is_available = serializers.BooleanField(source='menu_item.is_available', read_only=True)
    display_image = serializers.CharField(source='menu_item.display_image', read_only=True)
    is_food_rescue = serializers.BooleanField(read_only=True)
    line_total = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)

    option_ids = serializers.ListField(
        child=serializers.IntegerField(), required=False, write_only=True, default=list
    )

    class Meta:
        model = CartItem
        fields = [
            'id', 'menu_item', 'menu_item_name', 'menu_item_slug',
            'rescue_listing', 'is_food_rescue',
            'option_ids', 'customization_summary', 'customization_extra_price', 'selected_options_snapshot',
            'unit_price', 'dietary_type', 'is_available', 'display_image',
            'quantity', 'special_instructions', 'line_total',
        ]
        read_only_fields = ['id', 'is_food_rescue', 'customization_summary', 'customization_extra_price', 'selected_options_snapshot', 'line_total']

    def validate_quantity(self, value):
        if value < 1 or value > 50:
            raise serializers.ValidationError('Quantity must be between 1 and 50.')
        return value

    def validate_menu_item(self, item: MenuItem):
        if not item.is_available:
            raise serializers.ValidationError(f'{item.name} is currently out of stock.')
        return item


class CartSerializer(serializers.ModelSerializer):
    items = CartItemSerializer(many=True, read_only=True)
    item_count = serializers.IntegerField(read_only=True)
    totals = serializers.SerializerMethodField()

    class Meta:
        model = Cart
        fields = ['id', 'notes', 'item_count', 'items', 'totals', 'updated_at']

    def get_totals(self, obj):
        order_type = self.context.get('order_type', Order.OrderType.DELIVERY)
        return calculate_order_totals(obj.subtotal, order_type)


class OrderItemSerializer(serializers.ModelSerializer):
    class Meta:
        model = OrderItem
        fields = [
            'id', 'menu_item', 'item_name_snapshot', 'unit_price_snapshot',
            'dietary_type_snapshot', 'quantity', 'line_total', 'special_instructions',
            'is_food_rescue', 'rescue_listing',
            'customizations_snapshot', 'customization_summary', 'customization_extra_price',
        ]


class OrderStatusHistorySerializer(serializers.ModelSerializer):
    changed_by_name = serializers.SerializerMethodField()

    class Meta:
        model = OrderStatusHistory
        fields = ['id', 'from_status', 'to_status', 'changed_by_name', 'note', 'created_at']

    def get_changed_by_name(self, obj):
        if not obj.changed_by:
            return 'System'
        return obj.changed_by.get_full_name() or obj.changed_by.username


class PaymentSerializer(serializers.ModelSerializer):
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    gateway_display = serializers.CharField(source='get_gateway_display', read_only=True)

    class Meta:
        model = Payment
        fields = [
            'id', 'transaction_id', 'gateway', 'gateway_display',
            'gateway_order_id', 'gateway_payment_id', 'amount', 'currency',
            'status', 'status_display', 'verified_at', 'created_at',
        ]


class OrderSerializer(serializers.ModelSerializer):
    items = OrderItemSerializer(many=True, read_only=True)
    status_history = OrderStatusHistorySerializer(many=True, read_only=True)
    payments = PaymentSerializer(many=True, read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)
    order_type_display = serializers.CharField(source='get_order_type_display', read_only=True)
    payment_method_display = serializers.CharField(source='get_payment_method_display', read_only=True)
    payment_status_display = serializers.CharField(source='get_payment_status_display', read_only=True)
    is_cancellable = serializers.BooleanField(source='is_cancellable_by_customer', read_only=True)

    class Meta:
        model = Order
        fields = [
            'id', 'order_number', 'order_type', 'order_type_display',
            'status', 'status_display', 'payment_method', 'payment_method_display',
            'payment_status', 'payment_status_display',
            'delivery_address_snapshot', 'contact_name', 'contact_phone',
            'subtotal', 'discount_amount', 'coupon_code', 'coupon_discount',
            'points_redeemed', 'points_discount', 'tax_amount', 'delivery_fee', 'total_amount',
            'customer_notes', 'kitchen_notes', 'rejection_reason',
            'is_scheduled', 'scheduled_for', 'time_slot_label_snapshot',
            'dining_table', 'table_label_snapshot',
            'estimated_ready_at', 'confirmed_at', 'preparing_at', 'ready_at',
            'out_for_delivery_at', 'completed_at', 'cancelled_at',
            'is_cancellable', 'items', 'status_history', 'payments',
            'created_at', 'updated_at',
        ]


class CheckoutSerializer(serializers.Serializer):
    order_type = serializers.ChoiceField(choices=Order.OrderType.choices, default=Order.OrderType.DELIVERY)
    payment_method = serializers.ChoiceField(choices=Order.PaymentMethod.choices, default=Order.PaymentMethod.COD)
    address_id = serializers.IntegerField(required=False, allow_null=True)
    contact_name = serializers.CharField(max_length=120, required=False, allow_blank=True, default='')
    contact_phone = serializers.CharField(max_length=20, required=False, allow_blank=True, default='')
    customer_notes = serializers.CharField(max_length=500, required=False, allow_blank=True, default='')
    is_scheduled = serializers.BooleanField(required=False, default=False)
    scheduled_date = serializers.DateField(required=False, allow_null=True)
    time_slot_id = serializers.IntegerField(required=False, allow_null=True)
    table_qr_token = serializers.CharField(max_length=48, required=False, allow_blank=True, default='')
    coupon_code = serializers.CharField(max_length=32, required=False, allow_blank=True, default='')
    redeem_points = serializers.IntegerField(required=False, min_value=0, default=0)

    def validate(self, attrs):
        request = self.context['request']
        if attrs['order_type'] == Order.OrderType.DELIVERY:
            address_id = attrs.get('address_id')
            if not address_id:
                raise serializers.ValidationError({'address_id': 'Delivery address is required for home delivery.'})
            address = Address.objects.filter(pk=address_id, user=request.user).first()
            if not address:
                raise serializers.ValidationError({'address_id': 'Selected address not found.'})
            attrs['address'] = address
        else:
            attrs['address'] = None
        return attrs


class SandboxPaymentVerifySerializer(serializers.Serializer):
    outcome = serializers.ChoiceField(choices=['success', 'failed'])
    gateway_payment_id = serializers.CharField(required=False, allow_blank=True, default='')
    gateway_signature = serializers.CharField(required=False, allow_blank=True, default='')
