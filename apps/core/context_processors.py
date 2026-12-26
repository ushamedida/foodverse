from django.conf import settings

from .models import Notification, RestaurantSettings


def foodverse_globals(request):
    """Expose restaurant branding, unread notification count, and cart count to all templates."""
    restaurant = None
    try:
        restaurant = RestaurantSettings.get_solo()
    except Exception:
        # Before initial migrations run
        restaurant = None

    cart_count = 0
    unread_notif_count = 0

    if request.user.is_authenticated:
        try:
            cart = getattr(request.user, 'cart', None)
            if cart is not None:
                cart_count = sum(item.quantity for item in cart.items.all())
        except Exception:
            cart_count = 0

        try:
            unread_notif_count = Notification.objects.filter(user=request.user, is_read=False).count()
        except Exception:
            unread_notif_count = 0

    return {
        'restaurant': restaurant,
        'brand_name': getattr(settings, 'FOODVERSE_BRAND_NAME', 'FOODVERSE'),
        'brand_tagline': getattr(settings, 'FOODVERSE_TAGLINE', 'Your Restaurant. Your Food. Your Experience.'),
        'currency_symbol': getattr(settings, 'FOODVERSE_CURRENCY_SYMBOL', '₹'),
        'cart_count': cart_count,
        'unread_notif_count': unread_notif_count,
        'active_dine_in_table': request.session.get('dine_in_table_label', ''),
    }
