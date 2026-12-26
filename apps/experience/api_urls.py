from django.urls import path

from . import api_views

urlpatterns = [
    path('taste-profile/', api_views.TasteProfileAPIView.as_view(), name='api_taste_profile'),
    path('favorites/<int:item_id>/toggle/', api_views.TasteProfileFavoriteToggleAPIView.as_view(), name='api_favorite_toggle'),
    path('recommendations/', api_views.RecommendationsAPIView.as_view(), name='api_recommendations'),
    path('build-my-meal/<slug:slug>/', api_views.BuildMyMealOptionsAPIView.as_view(), name='api_build_my_meal'),
    path('foodbot/chat/', api_views.FoodBotChatAPIView.as_view(), name='api_foodbot_chat'),
]
