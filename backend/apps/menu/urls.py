from django.urls import path

from . import views

app_name = 'menu'

urlpatterns = [
    path('', views.menu_list_view, name='menu_list'),
    path('<slug:slug>/', views.dish_detail_view, name='dish_detail'),
]
