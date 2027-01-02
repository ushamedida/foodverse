from django.contrib import messages
from django.core.paginator import Paginator
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render

from apps.orders.models import Order

from .models import Category, MenuItem, Review


def menu_list_view(request):
    """Dynamic food menu with search & advanced multi-criteria filtering."""
    items = MenuItem.objects.select_related('category').filter(category__is_active=True)

    q = request.GET.get('q', '').strip()
    category_slug = request.GET.get('category', '').strip()
    dietary = request.GET.get('dietary', '').strip().upper()
    spice = request.GET.get('spice', '').strip().upper()
    min_price = request.GET.get('min_price', '').strip()
    max_price = request.GET.get('max_price', '').strip()
    sort = request.GET.get('sort', 'popular').strip()
    only_available = request.GET.get('available', '')

    if q:
        items = items.filter(
            Q(name__icontains=q)
            | Q(short_description__icontains=q)
            | Q(description__icontains=q)
            | Q(category__name__icontains=q)
        )
    if category_slug:
        items = items.filter(category__slug=category_slug)
    if dietary in MenuItem.DietaryType.values:
        items = items.filter(dietary_type=dietary)
    if spice in MenuItem.SpiceLevel.values:
        items = items.filter(spice_level=spice)
    if min_price:
        try:
            items = items.filter(price__gte=float(min_price))
        except ValueError:
            pass
    if max_price:
        try:
            items = items.filter(price__lte=float(max_price))
        except ValueError:
            pass
    if only_available == '1':
        items = items.filter(is_available=True)

    sort_map = {
        'popular': ['-is_bestseller', '-rating_avg', 'display_order'],
        'price_asc': ['price', 'name'],
        'price_desc': ['-price', 'name'],
        'rating': ['-rating_avg', '-rating_count'],
        'name': ['name'],
    }
    items = items.order_by(*sort_map.get(sort, sort_map['popular']))

    paginator = Paginator(items, 12)
    page_obj = paginator.get_page(request.GET.get('page'))

    categories = Category.objects.filter(is_active=True).annotate(
        active_items=Count('items', filter=Q(items__is_available=True))
    )

    return render(request, 'menu/menu_list.html', {
        'page_obj': page_obj,
        'categories': categories,
        'dietary_choices': MenuItem.DietaryType.choices,
        'spice_choices': MenuItem.SpiceLevel.choices,
        'filters': {
            'q': q,
            'category': category_slug,
            'dietary': dietary,
            'spice': spice,
            'min_price': min_price,
            'max_price': max_price,
            'sort': sort,
            'available': only_available,
        },
        'total_count': paginator.count,
    })


def dish_detail_view(request, slug):
    """Dish detail page with reviews (Phase 2 attaches FoodDNA panel here)."""
    item = get_object_or_404(MenuItem.objects.select_related('category', 'food_dna'), slug=slug)
    active_rescue = item.rescue_listings.filter(status='ACTIVE', quantity_available__gt=0).first()
    customization_groups = list(item.customization_groups.filter(is_active=True).prefetch_related('options'))
    is_favorite = False
    if request.user.is_authenticated and hasattr(request.user, 'taste_profile'):
        is_favorite = request.user.taste_profile.favorite_items.filter(pk=item.pk).exists()
    related_items = (
        MenuItem.objects.filter(category=item.category, is_available=True)
        .exclude(pk=item.pk)[:4]
    )
    reviews = item.reviews.filter(is_visible=True).select_related('user')
    user_review = None
    has_ordered = False

    if request.user.is_authenticated:
        user_review = reviews.filter(user=request.user).first()
        has_ordered = Order.objects.filter(
            user=request.user,
            status=Order.Status.COMPLETED,
            items__menu_item=item,
        ).exists()

        if request.method == 'POST':
            try:
                rating = int(request.POST.get('rating', 0))
            except ValueError:
                rating = 0
            title = request.POST.get('title', '').strip()
            comment = request.POST.get('comment', '').strip()

            if not (1 <= rating <= 5):
                messages.error(request, 'Please select a star rating between 1 and 5.')
            else:
                Review.objects.update_or_create(
                    user=request.user,
                    menu_item=item,
                    defaults={
                        'rating': rating,
                        'title': title,
                        'comment': comment,
                        'is_verified_purchase': has_ordered,
                    },
                )
                messages.success(request, 'Thank you! Your review has been saved.')
                return redirect('menu:dish_detail', slug=item.slug)

    return render(request, 'menu/dish_detail.html', {
        'item': item,
        'food_dna': getattr(item, 'food_dna', None),
        'active_rescue': active_rescue if (active_rescue and active_rescue.is_orderable) else None,
        'customization_groups': customization_groups,
        'is_favorite': is_favorite,
        'related_items': related_items,
        'reviews': reviews,
        'user_review': user_review,
        'has_ordered': has_ordered,
    })
