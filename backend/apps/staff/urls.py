from django.urls import path

from . import views

app_name = 'staff'

urlpatterns = [
    path('', views.dashboard_view, name='dashboard'),
    path('orders/<str:order_number>/status/', views.update_order_status_view, name='update_order_status'),
    path('toggle-accepting/', views.toggle_accepting_orders, name='toggle_accepting'),
    path('menu/', views.menu_stock_view, name='menu_stock'),
    path('food-rescue/', views.food_rescue_manage_view, name='food_rescue'),
    path('bookings/', views.bookings_manage_view, name='bookings'),
    path('tickets/', views.tickets_view, name='tickets'),
]
