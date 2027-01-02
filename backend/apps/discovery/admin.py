from django.contrib import admin

from .models import FoodDNA, FoodRescueListing, MysteryMealLog, TimeSlot


@admin.register(FoodDNA)
class FoodDNAAdmin(admin.ModelAdmin):
    list_display = ('menu_item', 'calories_kcal', 'protein_g', 'carbs_g', 'fat_g', 'portion_weight_grams', 'allergens')
    search_fields = ('menu_item__name', 'ingredients', 'allergens', 'dietary_tags')


@admin.register(MysteryMealLog)
class MysteryMealLogAdmin(admin.ModelAdmin):
    list_display = ('menu_item', 'user', 'max_budget', 'dietary_filter', 'spice_filter', 'added_to_cart', 'created_at')
    list_filter = ('dietary_filter', 'spice_filter', 'added_to_cart')


@admin.register(FoodRescueListing)
class FoodRescueListingAdmin(admin.ModelAdmin):
    list_display = (
        'menu_item', 'original_price', 'rescue_price',
        'quantity_available', 'initial_quantity', 'collection_deadline', 'status',
    )
    list_filter = ('status',)
    list_editable = ('status',)
    search_fields = ('menu_item__name',)


@admin.register(TimeSlot)
class TimeSlotAdmin(admin.ModelAdmin):
    list_display = ('label', 'start_time', 'end_time', 'slot_type', 'max_orders', 'lead_time_minutes', 'is_active')
    list_filter = ('slot_type', 'is_active')
    list_editable = ('max_orders', 'is_active')
