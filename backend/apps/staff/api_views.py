from django.core.exceptions import ValidationError
from django.shortcuts import get_object_or_404
from rest_framework import generics, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.permissions import IsRestaurantStaff
from apps.menu.models import MenuItem
from apps.orders.models import Order

from .serializers import StaffOrderSerializer, StaffOrderStatusUpdateSerializer
from apps.orders.services import transition_order_status


class StaffOrderListAPIView(generics.ListAPIView):
    permission_classes = [IsRestaurantStaff]
    serializer_class = StaffOrderSerializer

    def get_queryset(self):
        qs = Order.objects.select_related('user').prefetch_related('items', 'status_history__changed_by', 'payments')
        st = self.request.query_params.get('status', '').upper()
        if st == 'ACTIVE':
            qs = qs.filter(status__in=[
                Order.Status.PLACED, Order.Status.CONFIRMED,
                Order.Status.PREPARING, Order.Status.READY, Order.Status.OUT_FOR_DELIVERY,
            ])
        elif st in Order.Status.values:
            qs = qs.filter(status=st)
        return qs


class StaffOrderStatusUpdateAPIView(APIView):
    permission_classes = [IsRestaurantStaff]

    def post(self, request, order_number):
        order = get_object_or_404(Order, order_number=order_number)
        serializer = StaffOrderStatusUpdateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            order = transition_order_status(
                order=order,
                new_status=serializer.validated_data['status'],
                actor=request.user,
                note=serializer.validated_data.get('note', ''),
                rejection_reason=serializer.validated_data.get('rejection_reason', ''),
            )
        except ValidationError as exc:
            return Response({'detail': ' '.join(exc.messages)}, status=status.HTTP_400_BAD_REQUEST)
        return Response(StaffOrderSerializer(order).data)


class StaffMenuAvailabilityAPIView(APIView):
    permission_classes = [IsRestaurantStaff]

    def patch(self, request, pk):
        item = get_object_or_404(MenuItem, pk=pk)
        is_available = request.data.get('is_available')
        if not isinstance(is_available, bool):
            return Response({'detail': 'Provide boolean is_available.'}, status=status.HTTP_400_BAD_REQUEST)
        item.is_available = is_available
        item.save(update_fields=['is_available', 'updated_at'])
        return Response({'id': item.id, 'name': item.name, 'is_available': item.is_available})
