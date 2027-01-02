import django_filters

from .models import MenuItem


class MenuItemFilter(django_filters.FilterSet):
    """Advanced filtering for FOODVERSE menu (reused across Web & REST API)."""

    category = django_filters.CharFilter(field_name='category__slug', lookup_expr='iexact')
    dietary = django_filters.CharFilter(field_name='dietary_type', lookup_expr='iexact')
    spice = django_filters.CharFilter(field_name='spice_level', lookup_expr='iexact')
    min_price = django_filters.NumberFilter(field_name='price', lookup_expr='gte')
    max_price = django_filters.NumberFilter(field_name='price', lookup_expr='lte')
    featured = django_filters.BooleanFilter(field_name='is_featured')
    bestseller = django_filters.BooleanFilter(field_name='is_bestseller')
    available = django_filters.BooleanFilter(field_name='is_available')

    class Meta:
        model = MenuItem
        fields = [
            'category', 'dietary', 'spice', 'min_price',
            'max_price', 'featured', 'bestseller', 'available',
        ]
