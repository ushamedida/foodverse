from decimal import Decimal

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from apps.menu.models import Category, MenuItem

from .models import ChatSession, TasteProfile
from .services import get_or_create_taste_profile, get_personalized_recommendations


@login_required
def taste_profile_view(request):
    """Module 5: TasteProfile preferences & smart personalized menu recommendations."""
    profile = get_or_create_taste_profile(request.user)
    categories = Category.objects.filter(is_active=True)

    if request.method == 'POST':
        dietary = request.POST.get('dietary_preference', TasteProfile.DietaryPref.ANY)
        spice = request.POST.get('spice_preference', TasteProfile.SpicePref.MEDIUM)
        max_budget_raw = request.POST.get('preferred_max_budget', '').strip()
        avoid_allergens = request.POST.get('avoid_allergens', '').strip()
        cat_ids = request.POST.getlist('preferred_categories')

        if dietary in TasteProfile.DietaryPref.values:
            profile.dietary_preference = dietary
        if spice in TasteProfile.SpicePref.values:
            profile.spice_preference = spice
        profile.avoid_allergens = avoid_allergens
        if max_budget_raw:
            try:
                val = Decimal(max_budget_raw)
                profile.preferred_max_budget = val if val > 0 else None
            except Exception:
                profile.preferred_max_budget = None
        else:
            profile.preferred_max_budget = None
        profile.save()
        profile.preferred_categories.set(Category.objects.filter(id__in=cat_ids))
        messages.success(request, 'Your TasteProfile has been saved! Recommendations updated below.')
        return redirect('experience:taste_profile')

    recommendations = get_personalized_recommendations(request.user, limit=8)
    favorites = profile.favorite_items.select_related('category')
    selected_cat_ids = set(profile.preferred_categories.values_list('id', flat=True))

    return render(request, 'experience/taste_profile.html', {
        'profile': profile,
        'categories': categories,
        'selected_cat_ids': selected_cat_ids,
        'dietary_choices': TasteProfile.DietaryPref.choices,
        'spice_choices': TasteProfile.SpicePref.choices,
        'recommendations': recommendations,
        'favorites': favorites,
    })


@login_required
@require_POST
def toggle_favorite_view(request, item_id):
    profile = get_or_create_taste_profile(request.user)
    item = get_object_or_404(MenuItem, pk=item_id)
    if profile.favorite_items.filter(pk=item.pk).exists():
        profile.favorite_items.remove(item)
        favorited = False
        msg = f'Removed {item.name} from favorites.'
    else:
        profile.favorite_items.add(item)
        favorited = True
        msg = f'Saved {item.name} to your TasteProfile favorites!'

    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return JsonResponse({'ok': True, 'favorited': favorited, 'message': msg})
    messages.success(request, msg)
    return redirect(request.META.get('HTTP_REFERER', 'experience:taste_profile'))


def foodbot_view(request):
    """Module 7: Dedicated full-screen FoodBot AI assistant page."""
    recent_messages = []
    if request.user.is_authenticated:
        last_session = ChatSession.objects.filter(user=request.user).prefetch_related('messages').first()
        if last_session:
            recent_messages = list(last_session.messages.all())
    return render(request, 'experience/foodbot.html', {'recent_messages': recent_messages})
