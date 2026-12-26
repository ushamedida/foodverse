from rest_framework import serializers

from apps.orders.models import Order
from apps.orders.serializers import OrderSerializer


class StaffOrderSerializer(OrderSerializer):
    customer_email = serializers.EmailField(source='user.email', read_only=True)
    next_statuses = serializers.SerializerMethodField()

    class Meta(OrderSerializer.Meta):
        fields = OrderSerializer.Meta.fields + ['customer_email', 'next_statuses']

    def get_next_statuses(self, obj):
        return [
            {'code': st, 'label': Order.Status(st).label}
            for st in Order.ALLOWED_TRANSITIONS.get(obj.status, [])
            if obj.can_transition_to(st)
        ]


class StaffOrderStatusUpdateSerializer(serializers.Serializer):
    status = serializers.ChoiceField(choices=Order.Status.choices)
    note = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')
    rejection_reason = serializers.CharField(max_length=255, required=False, allow_blank=True, default='')
