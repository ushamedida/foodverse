from django.contrib import admin

from .models import Cart, CartItem, Order, OrderItem, OrderStatusHistory, Payment


class CartItemInline(admin.TabularInline):
    model = CartItem
    extra = 0


@admin.register(Cart)
class CartAdmin(admin.ModelAdmin):
    list_display = ('user', 'item_count', 'subtotal', 'updated_at')
    inlines = [CartItemInline]


class OrderItemInline(admin.TabularInline):
    model = OrderItem
    extra = 0
    readonly_fields = ('item_name_snapshot', 'unit_price_snapshot', 'dietary_type_snapshot', 'quantity', 'line_total')


class OrderStatusHistoryInline(admin.TabularInline):
    model = OrderStatusHistory
    extra = 0
    readonly_fields = ('from_status', 'to_status', 'changed_by', 'note', 'created_at')


class PaymentInline(admin.TabularInline):
    model = Payment
    extra = 0
    readonly_fields = ('transaction_id', 'gateway', 'amount', 'status', 'verified_at', 'created_at')


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    list_display = (
        'order_number', 'user', 'order_type', 'status',
        'payment_method', 'payment_status', 'total_amount', 'created_at',
    )
    list_filter = ('status', 'order_type', 'payment_method', 'payment_status')
    search_fields = ('order_number', 'user__email', 'contact_name', 'contact_phone')
    readonly_fields = (
        'order_number', 'subtotal', 'discount_amount', 'tax_amount',
        'delivery_fee', 'total_amount', 'created_at', 'updated_at',
    )
    inlines = [OrderItemInline, OrderStatusHistoryInline, PaymentInline]


@admin.register(Payment)
class PaymentAdmin(admin.ModelAdmin):
    list_display = ('transaction_id', 'order', 'gateway', 'amount', 'status', 'verified_at', 'created_at')
    list_filter = ('gateway', 'status')
    search_fields = ('transaction_id', 'gateway_payment_id', 'order__order_number')
    readonly_fields = ('transaction_id', 'raw_response', 'created_at', 'updated_at')
