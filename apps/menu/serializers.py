from rest_framework import serializers

from apps.orders.models import Order

from .models import Category, MenuItem, Review


class CategorySerializer(serializers.ModelSerializer):
    item_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Category
        fields = ['id', 'name', 'slug', 'description', 'icon_class', 'image', 'display_order', 'is_active', 'item_count']


class ReviewSerializer(serializers.ModelSerializer):
    user_name = serializers.SerializerMethodField()
    menu_item_name = serializers.CharField(source='menu_item.name', read_only=True)

    class Meta:
        model = Review
        fields = [
            'id', 'menu_item', 'menu_item_name', 'user_name', 'rating',
            'title', 'comment', 'is_verified_purchase', 'created_at', 'updated_at',
        ]
        read_only_fields = ['id', 'user_name', 'menu_item_name', 'is_verified_purchase', 'created_at', 'updated_at']

    def get_user_name(self, obj):
        return obj.user.get_full_name() or obj.user.username

    def create(self, validated_data):
        user = self.context['request'].user
        menu_item = validated_data['menu_item']
        has_ordered = Order.objects.filter(
            user=user,
            status=Order.Status.COMPLETED,
            items__menu_item=menu_item,
        ).exists()
        review, _ = Review.objects.update_or_create(
            user=user,
            menu_item=menu_item,
            defaults={
                'rating': validated_data['rating'],
                'title': validated_data.get('title', ''),
                'comment': validated_data.get('comment', ''),
                'is_verified_purchase': has_ordered,
            },
        )
        return review


class MenuItemListSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source='category.name', read_only=True)
    category_slug = serializers.CharField(source='category.slug', read_only=True)
    dietary_display = serializers.CharField(source='get_dietary_type_display', read_only=True)
    spice_display = serializers.CharField(source='get_spice_level_display', read_only=True)
    display_image = serializers.CharField(read_only=True)
    discount_percent = serializers.IntegerField(read_only=True)

    class Meta:
        model = MenuItem
        fields = [
            'id', 'name', 'slug', 'category', 'category_name', 'category_slug',
            'short_description', 'price', 'compare_at_price', 'discount_percent',
            'dietary_type', 'dietary_display', 'spice_level', 'spice_display',
            'prep_time_minutes', 'serving_size', 'display_image',
            'is_available', 'is_featured', 'is_bestseller',
            'rating_avg', 'rating_count',
        ]


class MenuItemDetailSerializer(MenuItemListSerializer):
    reviews = serializers.SerializerMethodField()
    food_dna = serializers.SerializerMethodField()
    customization_groups = serializers.SerializerMethodField()

    class Meta(MenuItemListSerializer.Meta):
        fields = MenuItemListSerializer.Meta.fields + ['description', 'food_dna', 'customization_groups', 'reviews', 'created_at', 'updated_at']

    def get_reviews(self, obj):
        qs = obj.reviews.filter(is_visible=True).select_related('user')[:10]
        return ReviewSerializer(qs, many=True).data

    def get_food_dna(self, obj):
        dna = getattr(obj, 'food_dna', None)
        if not dna:
            return None
        from apps.discovery.serializers import FoodDNASerializer
        return FoodDNASerializer(dna).data

    def get_customization_groups(self, obj):
        from apps.experience.serializers import CustomizationGroupSerializer
        groups = obj.customization_groups.filter(is_active=True).prefetch_related('options')
        return CustomizationGroupSerializer(groups, many=True).data
