from rest_framework import serializers

from apps.menu.serializers import MenuItemListSerializer

from .models import FoodDNA, FoodRescueListing, MysteryMealLog, TimeSlot


class FoodDNASerializer(serializers.ModelSerializer):
    ingredients_list = serializers.ListField(child=serializers.CharField(), read_only=True)
    allergens_list = serializers.ListField(child=serializers.CharField(), read_only=True)
    tags_list = serializers.ListField(child=serializers.CharField(), read_only=True)

    class Meta:
        model = FoodDNA
        fields = [
            'ingredients', 'ingredients_list', 'allergens', 'allergens_list',
            'dietary_tags', 'tags_list', 'portion_weight_grams',
            'calories_kcal', 'protein_g', 'carbs_g', 'fat_g', 'fiber_g',
            'sugar_g', 'sodium_mg', 'cooking_method', 'preparation_notes',
            'oil_type', 'shelf_life_hours',
        ]


class MysteryMealRequestSerializer(serializers.Serializer):
    max_budget = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=1)
    dietary = serializers.CharField(required=False, allow_blank=True, default='')
    spice = serializers.CharField(required=False, allow_blank=True, default='')
    category = serializers.CharField(required=False, allow_blank=True, default='')
    exclude_ids = serializers.ListField(child=serializers.IntegerField(), required=False, default=list)


class MysteryMealLogSerializer(serializers.ModelSerializer):
    menu_item = MenuItemListSerializer(read_only=True)

    class Meta:
        model = MysteryMealLog
        fields = ['id', 'menu_item', 'max_budget', 'dietary_filter', 'spice_filter', 'added_to_cart', 'created_at']


class FoodRescueListingSerializer(serializers.ModelSerializer):
    menu_item = MenuItemListSerializer(read_only=True)
    discount_percent = serializers.IntegerField(read_only=True)
    savings_amount = serializers.DecimalField(max_digits=10, decimal_places=2, read_only=True)
    sold_percent = serializers.IntegerField(read_only=True)
    is_orderable = serializers.BooleanField(read_only=True)
    status_display = serializers.CharField(source='get_status_display', read_only=True)

    class Meta:
        model = FoodRescueListing
        fields = [
            'id', 'menu_item', 'original_price', 'rescue_price',
            'discount_percent', 'savings_amount',
            'initial_quantity', 'quantity_available', 'sold_percent',
            'prepared_at', 'collection_deadline', 'safety_note',
            'status', 'status_display', 'is_orderable',
        ]


class TimeSlotSerializer(serializers.ModelSerializer):
    slot_type_display = serializers.CharField(source='get_slot_type_display', read_only=True)

    class Meta:
        model = TimeSlot
        fields = ['id', 'label', 'start_time', 'end_time', 'slot_type', 'slot_type_display', 'max_orders', 'lead_time_minutes']
