from django.contrib import admin

from .models import Category, MenuItem, Review


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ('name', 'slug', 'display_order', 'is_active')
    list_editable = ('display_order', 'is_active')
    prepopulated_fields = {'slug': ('name',)}
    search_fields = ('name',)


@admin.register(MenuItem)
class MenuItemAdmin(admin.ModelAdmin):
    list_display = (
        'name', 'category', 'price', 'dietary_type', 'spice_level',
        'is_available', 'is_featured', 'is_bestseller', 'rating_avg',
    )
    list_filter = ('category', 'dietary_type', 'spice_level', 'is_available', 'is_featured', 'is_bestseller')
    list_editable = ('price', 'is_available', 'is_featured', 'is_bestseller')
    prepopulated_fields = {'slug': ('name',)}
    search_fields = ('name', 'short_description', 'description')


@admin.register(Review)
class ReviewAdmin(admin.ModelAdmin):
    list_display = ('menu_item', 'user', 'rating', 'is_verified_purchase', 'is_visible', 'created_at')
    list_filter = ('rating', 'is_verified_purchase', 'is_visible')
    search_fields = ('menu_item__name', 'user__email', 'title', 'comment')
