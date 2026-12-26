from django.urls import path

from . import views

app_name = 'accounts'

urlpatterns = [
    path('register/', views.register_view, name='register'),
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('profile/', views.profile_view, name='profile'),
    path('addresses/<int:pk>/default/', views.set_default_address, name='set_default_address'),
    path('addresses/<int:pk>/delete/', views.delete_address, name='delete_address'),
]
