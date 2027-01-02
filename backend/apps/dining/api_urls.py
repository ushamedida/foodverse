from django.urls import path

from . import api_views

urlpatterns = [
    path('tables/scan/<str:qr_token>/', api_views.Scan2DineResolveAPIView.as_view(), name='api_scan_table'),
    path('tablebook/availability/', api_views.AvailableTablesAPIView.as_view(), name='api_table_availability'),
    path('tablebook/reservations/', api_views.TableReservationListCreateAPIView.as_view(), name='api_table_reservations'),
    path('celebration-box/packages/', api_views.CelebrationPackageListAPIView.as_view(), name='api_celebration_packages'),
    path('celebration-box/bookings/', api_views.CelebrationBookingListCreateAPIView.as_view(), name='api_celebration_bookings'),
]
