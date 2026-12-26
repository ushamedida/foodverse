from django.contrib import admin

from .models import ChatMessage, ChatSession, CustomizationGroup, CustomizationOption, TasteProfile


class CustomizationOptionInline(admin.TabularInline):
    model = CustomizationOption
    extra = 1


@admin.register(CustomizationGroup)
class CustomizationGroupAdmin(admin.ModelAdmin):
    list_display = ('name', 'selection_type', 'is_required', 'max_selections', 'display_order', 'is_active')
    list_filter = ('selection_type', 'is_required', 'is_active')
    filter_horizontal = ('menu_items',)
    inlines = [CustomizationOptionInline]


@admin.register(TasteProfile)
class TasteProfileAdmin(admin.ModelAdmin):
    list_display = ('user', 'dietary_preference', 'spice_preference', 'preferred_max_budget')
    filter_horizontal = ('preferred_categories', 'favorite_items')


@admin.register(ChatSession)
class ChatSessionAdmin(admin.ModelAdmin):
    list_display = ('id', 'user', 'title', 'updated_at')


@admin.register(ChatMessage)
class ChatMessageAdmin(admin.ModelAdmin):
    list_display = ('session', 'sender', 'message', 'created_at')
    list_filter = ('sender',)
