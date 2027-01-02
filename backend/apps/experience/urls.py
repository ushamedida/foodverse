from django.urls import path

from . import views

app_name = 'experience'

urlpatterns = [
    path('taste-profile/', views.taste_profile_view, name='taste_profile'),
    path('favorites/<int:item_id>/toggle/', views.toggle_favorite_view, name='toggle_favorite'),
    path('foodbot/', views.foodbot_view, name='foodbot'),
]
