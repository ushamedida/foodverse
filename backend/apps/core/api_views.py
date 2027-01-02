from django.utils import timezone
from rest_framework import generics, permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import FAQItem, Notification, RestaurantSettings, SupportTicket
from .serializers import (
    FAQItemSerializer,
    NotificationSerializer,
    RestaurantSettingsSerializer,
    SupportTicketSerializer,
)


class RestaurantInfoAPIView(APIView):
    permission_classes = [permissions.AllowAny]

    def get(self, request):
        serializer = RestaurantSettingsSerializer(RestaurantSettings.get_solo())
        return Response(serializer.data)


class FAQListAPIView(generics.ListAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = FAQItemSerializer
    queryset = FAQItem.objects.filter(is_active=True)
    pagination_class = None


class NotificationListAPIView(generics.ListAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = NotificationSerializer

    def get_queryset(self):
        return Notification.objects.filter(user=self.request.user)


class NotificationMarkReadAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        notif = Notification.objects.filter(pk=pk, user=request.user).first()
        if not notif:
            return Response({'detail': 'Notification not found.'}, status=status.HTTP_404_NOT_FOUND)
        notif.mark_read()
        return Response(NotificationSerializer(notif).data)


class NotificationMarkAllReadAPIView(APIView):
    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        updated = Notification.objects.filter(user=request.user, is_read=False).update(
            is_read=True, read_at=timezone.now()
        )
        return Response({'marked_read': updated})


class SupportTicketListCreateAPIView(generics.ListCreateAPIView):
    permission_classes = [permissions.IsAuthenticated]
    serializer_class = SupportTicketSerializer

    def get_queryset(self):
        return SupportTicket.objects.filter(user=self.request.user).select_related('order')

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)
