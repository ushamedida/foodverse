from decimal import Decimal
import re

from django.core.exceptions import ValidationError

from apps.core.models import RestaurantSettings
from apps.discovery.services import get_active_rescue_listings
from apps.menu.models import MenuItem

from .models import CustomizationOption, TasteProfile


def get_or_create_taste_profile(user) -> TasteProfile:
    profile, _ = TasteProfile.objects.get_or_create(user=user)
    return profile


def get_personalized_recommendations(user, limit: int = 8) -> list[dict]:
    """Score and rank live available dishes against the user's TasteProfile."""
    items = list(
        MenuItem.objects.select_related('category', 'food_dna')
        .filter(is_available=True, category__is_active=True)
    )
    if not user or not user.is_authenticated:
        top = sorted(items, key=lambda i: (i.is_bestseller, float(i.rating_avg)), reverse=True)[:limit]
        return [{'item': i, 'score': 50, 'reasons': ['Popular pick']} for i in top]

    profile = get_or_create_taste_profile(user)
    pref_cat_ids = set(profile.preferred_categories.values_list('id', flat=True))
    fav_ids = set(profile.favorite_items.values_list('id', flat=True))
    avoid_allergens = profile.avoid_allergens_list

    scored = []
    for item in items:
        # Hard filter dietary restriction
        if profile.dietary_preference == TasteProfile.DietaryPref.VEG and item.dietary_type not in ('VEG', 'VEGAN'):
            continue
        if profile.dietary_preference == TasteProfile.DietaryPref.VEGAN and item.dietary_type != 'VEGAN':
            continue
        if profile.dietary_preference == TasteProfile.DietaryPref.EGG and item.dietary_type not in ('VEG', 'VEGAN', 'EGG'):
            continue

        # Hard filter avoided allergens if FoodDNA exists
        dna = getattr(item, 'food_dna', None)
        if avoid_allergens and dna:
            item_allergens = [a.lower() for a in dna.allergens_list]
            if any(av in al for av in avoid_allergens for al in item_allergens):
                continue

        score = 20
        reasons = []
        if item.id in fav_ids:
            score += 35
            reasons.append('In your favorites')
        if item.category_id in pref_cat_ids:
            score += 25
            reasons.append(f'Matches {item.category.name}')
        if profile.spice_preference != TasteProfile.SpicePref.ANY and item.spice_level == profile.spice_preference:
            score += 20
            reasons.append(f'Your spice: {item.get_spice_level_display()}')
        if profile.preferred_max_budget and item.price <= profile.preferred_max_budget:
            score += 12
            reasons.append(f'Within ₹{profile.preferred_max_budget:.0f}')
        if item.is_bestseller:
            score += 8
            reasons.append('Bestseller')
        score += int(float(item.rating_avg) * 2)

        scored.append({'item': item, 'score': score, 'reasons': reasons[:3] or ['Recommended for you']})

    scored.sort(key=lambda x: x['score'], reverse=True)
    return scored[:limit]


def validate_and_compute_customizations(menu_item: MenuItem, option_ids: list[int]) -> tuple[list[dict], str, Decimal, str]:
    """
    Strictly validate BuildMyMeal selected option IDs server-side against the dish's
    active customization groups, and compute exact extra price from the database.

    Returns: (snapshot_list, summary_text, extra_price_decimal, sorted_signature)
    """
    clean_ids = []
    for oid in option_ids or []:
        try:
            clean_ids.append(int(oid))
        except (TypeError, ValueError):
            continue
    clean_ids = sorted(set(clean_ids))

    groups = list(
        menu_item.customization_groups.filter(is_active=True).prefetch_related('options')
    )
    selected_options_by_group = {}
    selected_option_objs = []

    if clean_ids:
        options_qs = CustomizationOption.objects.select_related('group').filter(
            id__in=clean_ids,
            is_available=True,
            group__is_active=True,
            group__menu_items=menu_item,
        )
        for opt in options_qs:
            selected_options_by_group.setdefault(opt.group_id, []).append(opt)
            selected_option_objs.append(opt)

    # Validate required groups & max selection counts
    for grp in groups:
        chosen = selected_options_by_group.get(grp.id, [])
        if grp.is_required and not chosen:
            raise ValidationError(f'Please select an option for "{grp.name}".')
        if grp.selection_type == 'SINGLE' and len(chosen) > 1:
            raise ValidationError(f'Select only one option for "{grp.name}".')
        if grp.selection_type == 'MULTI' and len(chosen) > grp.max_selections:
            raise ValidationError(f'You can select at most {grp.max_selections} options for "{grp.name}".')

    snapshot = []
    extra_total = Decimal('0.00')
    labels = []
    for opt in sorted(selected_option_objs, key=lambda o: (o.group.display_order, o.display_order, o.id)):
        snapshot.append({
            'id': opt.id,
            'group': opt.group.name,
            'name': opt.name,
            'extra_price': str(opt.extra_price),
        })
        extra_total += opt.extra_price
        labels.append(f'{opt.name}' if opt.extra_price == 0 else f'{opt.name} (+₹{opt.extra_price:.0f})')

    summary = ', '.join(labels)[:255]
    signature = ','.join(str(opt.id) for opt in sorted(selected_option_objs, key=lambda o: o.id))
    return snapshot, summary, extra_total.quantize(Decimal('0.01')), signature


def _serialize_bot_item(item: MenuItem) -> dict:
    dna = getattr(item, 'food_dna', None)
    return {
        'id': item.id,
        'name': item.name,
        'slug': item.slug,
        'price': str(item.price),
        'dietary_type': item.dietary_type,
        'spice_level': item.get_spice_level_display(),
        'rating_avg': str(item.rating_avg),
        'calories': dna.calories_kcal if dna else None,
        'protein_g': str(dna.protein_g) if dna else None,
        'image': item.display_image,
        'url': f'/menu/{item.slug}/',
    }


def generate_foodbot_reply(user_message: str, user=None) -> tuple[str, list[dict]]:
    """
    Module 7 — FoodBot AI Assistant powered by the LIVE database menu, FoodDNA,
    active FoodRescue deals, RestaurantSettings, and user TasteProfile.
    """
    msg = (user_message or '').strip()
    low = msg.lower()
    restaurant = RestaurantSettings.get_solo()
    qs = MenuItem.objects.select_related('category', 'food_dna').filter(is_available=True, category__is_active=True)

    # 1. Restaurant info / hours / delivery fee
    if any(k in low for k in ['hour', 'open', 'timing', 'close', 'delivery fee', 'free delivery', 'minimum order', 'contact', 'phone']):
        status_str = 'OPEN and accepting orders' if restaurant.is_accepting_orders else 'currently paused'
        return (
            f"We are **{status_str}**! Hours: {restaurant.opening_time.strftime('%I:%M %p')} – {restaurant.closing_time.strftime('%I:%M %p')}. "
            f"Delivery fee is ₹{restaurant.delivery_fee:.0f} (FREE above ₹{restaurant.free_delivery_above:.0f}), minimum order ₹{restaurant.min_order_amount:.0f}, "
            f"and average prep time is ~{restaurant.estimated_prep_minutes} mins.",
            [],
        )

    # 2. FoodRescue / discount / deal queries
    if any(k in low for k in ['rescue', 'discount', 'offer', 'deal', 'surplus', 'cheap', 'save']):
        rescues = list(get_active_rescue_listings()[:4])
        if rescues:
            lines = [f"• **{r.menu_item.name}** — ₹{r.rescue_price:.0f} (was ₹{r.original_price:.0f}, {r.discount_percent}% OFF, {r.quantity_available} left)" for r in rescues]
            return (
                "Here are our live **FoodRescue** surplus deals right now:\n" + '\n'.join(lines) +
                "\nTap **FoodRescue** in the menu to grab them before the countdown ends!",
                [_serialize_bot_item(r.menu_item) for r in rescues],
            )
        return ("All our FoodRescue surplus batches are currently claimed — great job fighting food waste! Check out our regular menu bestsellers instead.", [])

    # 3. Extract budget (e.g., "under 300", "below ₹250", "within 400")
    budget_match = re.search(r'(?:under|below|within|less than|max|budget|upto|up to)\s*₹?\s*(\d{2,4})', low)
    max_budget = Decimal(budget_match.group(1)) if budget_match else None

    # 4. Specific dish FoodDNA lookup
    for dish in qs:
        if dish.name.lower() in low:
            dna = getattr(dish, 'food_dna', None)
            if dna:
                allergen_txt = dna.allergens if dna.allergens else 'None reported'
                return (
                    f"**{dish.name}** (₹{dish.price:.0f} • {dish.get_dietary_type_display()} • {dish.get_spice_level_display()}):\n"
                    f"Calories: **{dna.calories_kcal} kcal** | Protein: **{dna.protein_g}g** | Carbs: **{dna.carbs_g}g** | Fat: **{dna.fat_g}g**.\n"
                    f"Allergens: {allergen_txt}.\nKey Ingredients: {dna.ingredients}.",
                    [_serialize_bot_item(dish)],
                )
            return (f"**{dish.name}** is ₹{dish.price:.0f} ({dish.get_dietary_type_display()}, {dish.get_spice_level_display()}). {dish.short_description}", [_serialize_bot_item(dish)])

    # 5. Apply smart menu filters from natural language
    filters_applied = []
    if max_budget:
        qs = qs.filter(price__lte=max_budget)
        filters_applied.append(f'under ₹{max_budget:.0f}')

    if 'vegan' in low:
        qs = qs.filter(dietary_type='VEGAN')
        filters_applied.append('Vegan')
    elif 'non-veg' in low or 'non veg' in low or 'chicken' in low or 'meat' in low:
        qs = qs.filter(dietary_type='NON_VEG')
        filters_applied.append('Non-Veg')
    elif 'egg' in low:
        qs = qs.filter(dietary_type='EGG')
        filters_applied.append('Egg')
    elif 'veg' in low or 'vegetarian' in low or 'paneer' in low:
        qs = qs.filter(dietary_type__in=['VEG', 'VEGAN'])
        filters_applied.append('Vegetarian')

    if 'extra spicy' in low or 'very spicy' in low or 'fiery' in low:
        qs = qs.filter(spice_level='EXTRA_SPICY')
        filters_applied.append('Extra Spicy')
    elif 'spicy' in low or 'hot' in low:
        qs = qs.filter(spice_level__in=['SPICY', 'EXTRA_SPICY'])
        filters_applied.append('Spicy')
    elif 'mild' in low or 'not spicy' in low or 'less spicy' in low:
        qs = qs.filter(spice_level__in=['NONE', 'MILD'])
        filters_applied.append('Mild/No Spice')

    if 'high protein' in low or 'protein' in low or 'gym' in low or 'fitness' in low:
        qs = qs.filter(food_dna__protein_g__gte=Decimal('18.0')).order_by('-food_dna__protein_g')
        filters_applied.append('High Protein (18g+)')
    elif 'low cal' in low or 'light' in low or 'diet' in low or 'healthy' in low:
        qs = qs.filter(food_dna__calories_kcal__lte=350).order_by('food_dna__calories_kcal')
        filters_applied.append('Light / Low Calorie')

    if 'dairy free' in low or 'dairy-free' in low or 'no dairy' in low:
        qs = qs.exclude(food_dna__allergens__icontains='Dairy')
        filters_applied.append('Dairy-Free')
    if 'gluten free' in low or 'gluten-free' in low or 'no gluten' in low:
        qs = qs.exclude(food_dna__allergens__icontains='Gluten')
        filters_applied.append('Gluten-Free')

    for cat_kw, slug in [
        ('biryani', 'biryani'), ('starter', 'starters'), ('curry', 'curries'), ('curries', 'curries'),
        ('naan', 'breads'), ('bread', 'breads'), ('roti', 'breads'),
        ('dosa', 'south-indian'), ('idli', 'south-indian'), ('south', 'south-indian'),
        ('dessert', 'desserts-drinks'), ('sweet', 'desserts-drinks'), ('drink', 'desserts-drinks'), ('lassi', 'desserts-drinks'),
    ]:
        if cat_kw in low:
            qs = qs.filter(category__slug=slug)
            filters_applied.append(cat_kw.title())
            break

    # 6. Personalized greeting / recommendation fallback
    if not filters_applied and any(k in low for k in ['hi', 'hello', 'hey', 'help', 'recommend', 'suggest', 'best', 'popular', 'surprise']):
        recs = [r['item'] for r in get_personalized_recommendations(user, limit=4)]
        intro = "Namaste! I'm **FoodBot**, your live FOODVERSE kitchen guide. "
        if user and user.is_authenticated:
            intro += "Based on your **TasteProfile**, here are top picks for you:"
        else:
            intro += "Here are our most-loved bestsellers right now:"
        return (
            intro + "\nTry asking me things like *\"veg dishes under 300\"*, *\"high protein chicken\"*, *\"dairy-free options\"*, or *\"FoodRescue deals\"*!",
            [_serialize_bot_item(i) for i in recs],
        )

    matches = list(qs[:4])
    if matches:
        label = ', '.join(filters_applied) if filters_applied else 'your request'
        return (
            f"I found **{len(matches)} delicious match(es)** for *{label}* from our live menu:",
            [_serialize_bot_item(i) for i in matches],
        )

    # Nothing matched exact criteria
    return (
        "I couldn't find an exact dish matching all those filters right now. Try relaxing your budget or spice level — or spin **MysteryMeal** for a fun surprise!",
        [_serialize_bot_item(i) for i in MenuItem.objects.select_related('food_dna').filter(is_available=True, is_bestseller=True)[:3]],
    )
