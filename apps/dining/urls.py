from django.urls import path

from . import views

app_name = 'dining'

urlpatterns = [
    path('scan2dine/', views.scan2dine_hub_view, name='scan2dine'),
    path('scan/<str:qr_token>/', views.scan_table_qr_view, name='scan_table_qr'),
    path('scan-clear/', views.clear_dine_in_table, name='clear_dine_in_table'),
    path('tablebook/', views.table_book_view, name='table_book'),
    path('tablebook/<int:pk>/cancel/', views.cancel_reservation_view, name='cancel_reservation'),
    path('celebration-box/', views.celebration_box_view, name='celebration_box'),
]
