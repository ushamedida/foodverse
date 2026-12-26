from django.urls import path

from . import views

app_name = 'orders'

urlpatterns = [
    path('cart/', views.cart_view, name='cart'),
    path('cart/add/', views.cart_add_view, name='cart_add'),
    path('cart/update/<int:item_id>/', views.cart_update_view, name='cart_update'),
    path('cart/remove/<int:item_id>/', views.cart_remove_view, name='cart_remove'),
    path('checkout/', views.checkout_view, name='checkout'),
    path('history/', views.order_history_view, name='order_history'),
    path('<str:order_number>/pay/', views.payment_sandbox_view, name='payment_sandbox'),
    path('<str:order_number>/cancel/', views.cancel_order_view, name='cancel_order'),
    path('<str:order_number>/reorder/', views.reorder_view, name='reorder'),
    path('<str:order_number>/', views.order_detail_view, name='order_detail'),
]
