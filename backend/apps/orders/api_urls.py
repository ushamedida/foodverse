from django.urls import path

from . import api_views

urlpatterns = [
    path('cart/', api_views.CartAPIView.as_view(), name='api_cart'),
    path('cart/items/', api_views.CartItemCreateAPIView.as_view(), name='api_cart_add'),
    path('cart/items/<int:pk>/', api_views.CartItemDetailAPIView.as_view(), name='api_cart_item'),
    path('checkout/', api_views.CheckoutAPIView.as_view(), name='api_checkout'),
    path('', api_views.OrderListAPIView.as_view(), name='api_orders_list'),
    path('<str:order_number>/', api_views.OrderDetailAPIView.as_view(), name='api_order_detail'),
    path('<str:order_number>/pay/verify/', api_views.SandboxPaymentVerifyAPIView.as_view(), name='api_payment_verify'),
    path('<str:order_number>/cancel/', api_views.OrderCancelAPIView.as_view(), name='api_order_cancel'),
    path('<str:order_number>/reorder/', api_views.OrderReorderAPIView.as_view(), name='api_order_reorder'),
]
