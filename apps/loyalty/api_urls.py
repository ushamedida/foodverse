from django.urls import path

from . import api_views

urlpatterns = [
    path('rewards/', api_views.RewardLoopAccountAPIView.as_view(), name='api_rewards'),
    path('coupons/', api_views.CouponListAPIView.as_view(), name='api_coupons'),
    path('coupons/validate/', api_views.CouponValidateAPIView.as_view(), name='api_coupon_validate'),
    path('mealpass/plans/', api_views.MealPlanListAPIView.as_view(), name='api_mealpass_plans'),
    path('mealpass/subscriptions/', api_views.MealSubscriptionListCreateAPIView.as_view(), name='api_mealpass_subs'),
    path('mealpass/subscriptions/<int:pk>/toggle/', api_views.MealSubscriptionTogglePauseAPIView.as_view(), name='api_mealpass_toggle'),
]
