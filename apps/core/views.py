from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import redirect, render
from django.views.decorators.http import require_POST

from apps.menu.models import Category, MenuItem, Review
from apps.orders.models import Order

from .models import FAQItem, Notification, RestaurantSettings, SupportTicket


def home_view(request):
    """Branded single-restaurant FOODVERSE landing page."""
    restaurant = RestaurantSettings.get_solo()
    categories = Category.objects.filter(is_active=True)[:8]
    featured_items = MenuItem.objects.filter(is_available=True, is_featured=True).select_related('category')[:6]
    bestsellers = MenuItem.objects.filter(is_available=True, is_bestseller=True).select_related('category')[:8]
    recent_reviews = Review.objects.filter(is_visible=True, rating__gte=4).select_related('user', 'menu_item')[:3]

    # Roadmap summary for the 12 smart modules (upcoming phases clearly labeled)
    smart_modules = [
        ('Food Discovery & Ordering', 'bi-compass', [
            ('FoodDNA', 'Ingredients, nutrition, allergens & prep details', 'LIVE'),
            ('MysteryMeal', 'Budget & spice-matched surprise dish picker', 'LIVE'),
            ('FoodRescue', 'Discounted surplus meals with live countdown', 'LIVE'),
            ('Time2Eat', 'Scheduled pickup & delivery time slots', 'LIVE'),
        ]),
        ('Personal Food Experience', 'bi-person-heart', [
            ('TasteProfile', 'Saved preferences & smart recommendations', 'LIVE'),
            ('BuildMyMeal', 'Add-ons, toppings & dynamic price builder', 'LIVE'),
            ('FoodBot', 'AI food assistant powered by live menu', 'LIVE'),
        ]),
        ('Restaurant Experience', 'bi-shop', [
            ('Scan2Dine', 'QR table ordering right inside the app', 'LIVE'),
            ('TableBook', 'Live table availability & instant booking', 'LIVE'),
            ('CelebrationBox', 'Birthday & anniversary celebration packages', 'LIVE'),
        ]),
        ('Customer Loyalty', 'bi-award', [
            ('RewardLoop', 'Points, coupons, tiers & checkout redemption', 'LIVE'),
            ('MealPass', 'Weekly & monthly flexible meal subscriptions', 'LIVE'),
        ]),
    ]

    return render(request, 'core/home.html', {
        'restaurant': restaurant,
        'categories': categories,
        'featured_items': featured_items,
        'bestsellers': bestsellers,
        'recent_reviews': recent_reviews,
        'smart_modules': smart_modules,
    })


@login_required
def notifications_view(request):
    notifications = Notification.objects.filter(user=request.user)[:60]
    unread_count = Notification.objects.filter(user=request.user, is_read=False).count()
    return render(request, 'core/notifications.html', {
        'notifications': notifications,
        'unread_count': unread_count,
    })


@login_required
@require_POST
def mark_all_notifications_read(request):
    from django.utils import timezone
    Notification.objects.filter(user=request.user, is_read=False).update(is_read=True, read_at=timezone.now())
    messages.success(request, 'All notifications marked as read.')
    return redirect('core:notifications')


def help_support_view(request):
    faqs = FAQItem.objects.filter(is_active=True)
    user_orders = []
    user_tickets = []

    if request.user.is_authenticated:
        user_orders = Order.objects.filter(user=request.user).order_by('-created_at')[:15]
        user_tickets = SupportTicket.objects.filter(user=request.user).select_related('order')[:20]

        if request.method == 'POST':
            subject = request.POST.get('subject', '').strip()
            category = request.POST.get('category', SupportTicket.Category.ORDER_ISSUE)
            message_body = request.POST.get('message', '').strip()
            order_id = request.POST.get('order_id') or None

            if not subject or not message_body:
                messages.error(request, 'Please provide both a subject and message for your ticket.')
            else:
                order = None
                if order_id:
                    order = Order.objects.filter(pk=order_id, user=request.user).first()
                if category not in SupportTicket.Category.values:
                    category = SupportTicket.Category.OTHER
                ticket = SupportTicket.objects.create(
                    user=request.user,
                    order=order,
                    category=category,
                    subject=subject,
                    message=message_body,
                )
                messages.success(request, f'Support ticket {ticket.ticket_number} submitted. Our team will respond shortly.')
                return redirect('core:help_support')

    return render(request, 'core/help_support.html', {
        'faqs': faqs,
        'user_orders': user_orders,
        'user_tickets': user_tickets,
        'ticket_categories': SupportTicket.Category.choices,
    })
