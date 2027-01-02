from django.urls import path

from . import views

app_name = 'loyalty'

urlpatterns = [
    path('rewards/', views.rewards_view, name='rewards'),
    path('mealpass/', views.mealpass_view, name='mealpass'),
    path('mealpass/<int:pk>/toggle/', views.mealpass_toggle_pause, name='mealpass_toggle'),
]
