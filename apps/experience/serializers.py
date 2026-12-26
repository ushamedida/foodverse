from rest_framework import serializers

from apps.menu.models import Category, MenuItem
from apps.menu.serializers import MenuItemListSerializer

from .models import ChatMessage, ChatSession, CustomizationGroup, CustomizationOption, TasteProfile


class TasteProfileSerializer(serializers.ModelSerializer):
    preferred_categories = serializers.PrimaryKeyRelatedField(
        many=True, queryset=Category.objects.all(), required=False
    )
    favorite_items = serializers.PrimaryKeyRelatedField(
        many=True, queryset=MenuItem.objects.all(), required=False
    )
    favorite_items_detail = MenuItemListSerializer(source='favorite_items', many=True, read_only=True)

    class Meta:
        model = TasteProfile
        fields = [
            'id', 'dietary_preference', 'spice_preference', 'preferred_max_budget',
            'avoid_allergens', 'preferred_categories', 'favorite_items', 'favorite_items_detail',
            'updated_at',
        ]
        read_only_fields = ['id', 'updated_at']


class CustomizationOptionSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomizationOption
        fields = ['id', 'name', 'extra_price', 'is_default', 'is_available']


class CustomizationGroupSerializer(serializers.ModelSerializer):
    options = serializers.SerializerMethodField()

    class Meta:
        model = CustomizationGroup
        fields = ['id', 'name', 'description', 'selection_type', 'is_required', 'max_selections', 'options']

    def get_options(self, obj):
        return CustomizationOptionSerializer(obj.options.filter(is_available=True), many=True).data


class ChatMessageSerializer(serializers.ModelSerializer):
    class Meta:
        model = ChatMessage
        fields = ['id', 'sender', 'message', 'recommended_items', 'created_at']


class ChatSessionSerializer(serializers.ModelSerializer):
    messages = ChatMessageSerializer(many=True, read_only=True)

    class Meta:
        model = ChatSession
        fields = ['id', 'title', 'messages', 'created_at', 'updated_at']
