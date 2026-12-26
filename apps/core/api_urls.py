from django.urls import path

from . import api_views

urlpatterns = [
    path('restaurant/', api_views.RestaurantInfoAPIView.as_view(), name='api_restaurant_info'),
    path('faqs/', api_views.FAQListAPIView.as_view(), name='api_faqs'),
    path('notifications/', api_views.NotificationListAPIView.as_view(), name='api_notifications'),
    path('notifications/read-all/', api_views.NotificationMarkAllReadAPIView.as_view(), name='api_notifications_read_all'),
    path('notifications/<int:pk>/read/', api_views.NotificationMarkReadAPIView.as_view(), name='api_notification_read'),
    path('tickets/', api_views.SupportTicketListCreateAPIView.as_view(), name='api_tickets'),
]
