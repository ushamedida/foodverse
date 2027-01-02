from django.urls import path

from . import api_views

urlpatterns = [
    path('food-dna/<slug:slug>/', api_views.FoodDNADetailAPIView.as_view(), name='api_food_dna'),
    path('mystery-meal/pick/', api_views.MysteryMealPickAPIView.as_view(), name='api_mystery_pick'),
    path('mystery-meal/history/', api_views.MysteryMealHistoryAPIView.as_view(), name='api_mystery_history'),
    path('food-rescue/', api_views.FoodRescueListAPIView.as_view(), name='api_food_rescue_list'),
    path('food-rescue/<int:pk>/claim/', api_views.FoodRescueClaimAPIView.as_view(), name='api_food_rescue_claim'),
    path('time2eat/slots/', api_views.Time2EatSlotsAPIView.as_view(), name='api_time2eat_slots'),
]
