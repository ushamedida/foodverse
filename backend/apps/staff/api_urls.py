from django.urls import path

from . import api_views

urlpatterns = [
    path('orders/', api_views.StaffOrderListAPIView.as_view(), name='api_staff_orders'),
    path('orders/<str:order_number>/status/', api_views.StaffOrderStatusUpdateAPIView.as_view(), name='api_staff_order_status'),
    path('menu/<int:pk>/availability/', api_views.StaffMenuAvailabilityAPIView.as_view(), name='api_staff_menu_availability'),
]
