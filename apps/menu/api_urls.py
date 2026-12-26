from django.urls import path

from . import api_views

urlpatterns = [
    path('categories/', api_views.CategoryListAPIView.as_view(), name='api_categories'),
    path('items/', api_views.MenuItemListAPIView.as_view(), name='api_menu_items'),
    path('items/<slug:slug>/', api_views.MenuItemDetailAPIView.as_view(), name='api_menu_item_detail'),
    path('reviews/', api_views.ReviewListCreateAPIView.as_view(), name='api_reviews'),
]
