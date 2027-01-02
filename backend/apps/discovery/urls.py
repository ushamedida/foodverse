from django.urls import path

from . import views

app_name = 'discovery'

urlpatterns = [
    path('mystery-meal/', views.mystery_meal_view, name='mystery_meal'),
    path('food-rescue/', views.food_rescue_view, name='food_rescue'),
    path('food-rescue/<int:pk>/claim/', views.claim_food_rescue_view, name='claim_food_rescue'),
    path('time2eat/', views.time2eat_view, name='time2eat'),
]
