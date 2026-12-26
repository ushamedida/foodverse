from django.db.models import Count, Q
from rest_framework import generics, permissions

from .filters import MenuItemFilter
from .models import Category, MenuItem, Review
from .serializers import (
    CategorySerializer,
    MenuItemDetailSerializer,
    MenuItemListSerializer,
    ReviewSerializer,
)


class CategoryListAPIView(generics.ListAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = CategorySerializer
    pagination_class = None

    def get_queryset(self):
        return Category.objects.filter(is_active=True).annotate(
            item_count=Count('items', filter=Q(items__is_available=True))
        )


class MenuItemListAPIView(generics.ListAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = MenuItemListSerializer
    filterset_class = MenuItemFilter
    search_fields = ['name', 'short_description', 'description', 'category__name']
    ordering_fields = ['price', 'rating_avg', 'name', 'display_order', 'created_at']
    ordering = ['display_order', '-is_bestseller', 'name']

    def get_queryset(self):
        return MenuItem.objects.select_related('category').filter(category__is_active=True)


class MenuItemDetailAPIView(generics.RetrieveAPIView):
    permission_classes = [permissions.AllowAny]
    serializer_class = MenuItemDetailSerializer
    lookup_field = 'slug'
    queryset = MenuItem.objects.select_related('category').prefetch_related('reviews__user')


class ReviewListCreateAPIView(generics.ListCreateAPIView):
    serializer_class = ReviewSerializer

    def get_permissions(self):
        if self.request.method == 'POST':
            return [permissions.IsAuthenticated()]
        return [permissions.AllowAny()]

    def get_queryset(self):
        qs = Review.objects.filter(is_visible=True).select_related('user', 'menu_item')
        menu_item_id = self.request.query_params.get('menu_item')
        if menu_item_id:
            qs = qs.filter(menu_item_id=menu_item_id)
        return qs
