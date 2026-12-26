"""
Seed Phase 3 Personal Food Experience data (idempotent):
  - BuildMyMeal customization groups & options attached to categories/dishes
  - Sample TasteProfile & favorites for demo customer `ananya`

Usage:
    python manage.py seed_phase3
"""
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction

from apps.accounts.models import User
from apps.experience.models import CustomizationGroup, CustomizationOption, TasteProfile
from apps.menu.models import Category, MenuItem


class Command(BaseCommand):
    help = 'Seed Phase 3 BuildMyMeal customization options and sample TasteProfile.'

    @transaction.atomic
    def handle(self, *args, **options):
        # 1. Portion Size (Single choice, required) for Biryanis & Curries
        portion_grp, _ = CustomizationGroup.objects.update_or_create(
            name='Portion Size',
            defaults={
                'description': 'Choose your serving size',
                'selection_type': CustomizationGroup.SelectionType.SINGLE,
                'is_required': True,
                'max_selections': 1,
                'display_order': 1,
                'is_active': True,
            },
        )
        for name, extra, is_def, order in [
            ('Regular (Serves 1)', '0.00', True, 1),
            ('Large Bowl (+40% portion)', '90.00', False, 2),
            ('Family Handi (Serves 3-4)', '240.00', False, 3),
        ]:
            CustomizationOption.objects.update_or_create(
                group=portion_grp, name=name,
                defaults={'extra_price': Decimal(extra), 'is_default': is_def, 'is_available': True, 'display_order': order},
            )
        portion_grp.menu_items.set(MenuItem.objects.filter(category__slug__in=['biryani', 'curries']))

        # 2. Spice Level Preference (Single choice) for Starters, Biryanis, Curries, South Indian
        spice_grp, _ = CustomizationGroup.objects.update_or_create(
            name='Custom Spice Level',
            defaults={
                'description': 'Tailor the heat to your palate',
                'selection_type': CustomizationGroup.SelectionType.SINGLE,
                'is_required': False,
                'max_selections': 1,
                'display_order': 2,
                'is_active': True,
            },
        )
        for name, extra, is_def, order in [
            ('Mild & Gentle', '0.00', False, 1),
            ('Kitchen Standard', '0.00', True, 2),
            ('Extra Fiery (Chef Style)', '0.00', False, 3),
        ]:
            CustomizationOption.objects.update_or_create(
                group=spice_grp, name=name,
                defaults={'extra_price': Decimal(extra), 'is_default': is_def, 'is_available': True, 'display_order': order},
            )
        spice_grp.menu_items.set(MenuItem.objects.filter(category__slug__in=['starters', 'biryani', 'curries', 'south-indian']))

        # 3. Biryani & Curry Add-ons (Multi choice)
        addon_grp, _ = CustomizationGroup.objects.update_or_create(
            name='Add-Ons & Sides',
            defaults={
                'description': 'Pair with fresh accompaniments',
                'selection_type': CustomizationGroup.SelectionType.MULTI,
                'is_required': False,
                'max_selections': 4,
                'display_order': 3,
                'is_active': True,
            },
        )
        for name, extra, order in [
            ('Extra Mint Chutney', '20.00', 1),
            ('Roasted Papad & Pickle', '25.00', 2),
            ('Boondi Raita Cup', '45.00', 3),
            ('Extra Butter Topping', '30.00', 4),
            ('Extra Paneer / Egg Boost', '55.00', 5),
        ]:
            CustomizationOption.objects.update_or_create(
                group=addon_grp, name=name,
                defaults={'extra_price': Decimal(extra), 'is_default': False, 'is_available': True, 'display_order': order},
            )
        addon_grp.menu_items.set(MenuItem.objects.filter(category__slug__in=['biryani', 'curries', 'starters']))

        # 4. South Indian Extras
        south_grp, _ = CustomizationGroup.objects.update_or_create(
            name='Tiffin Extras',
            defaults={
                'description': 'Make your dosa or idli extra special',
                'selection_type': CustomizationGroup.SelectionType.MULTI,
                'is_required': False,
                'max_selections': 3,
                'display_order': 3,
                'is_active': True,
            },
        )
        for name, extra, order in [
            ('Pure Cow Ghee Roast', '35.00', 1),
            ('Extra Sambar Bowl', '25.00', 2),
            ('Gunpowder Podi Sprinkle', '20.00', 3),
        ]:
            CustomizationOption.objects.update_or_create(
                group=south_grp, name=name,
                defaults={'extra_price': Decimal(extra), 'is_default': False, 'is_available': True, 'display_order': order},
            )
        south_grp.menu_items.set(MenuItem.objects.filter(category__slug='south-indian'))

        # 5. Demo Customer TasteProfile
        customer = User.objects.filter(username='ananya').first()
        if customer:
            profile, _ = TasteProfile.objects.update_or_create(
                user=customer,
                defaults={
                    'dietary_preference': TasteProfile.DietaryPref.ANY,
                    'spice_preference': TasteProfile.SpicePref.MEDIUM,
                    'preferred_max_budget': Decimal('350.00'),
                    'avoid_allergens': '',
                },
            )
            profile.preferred_categories.set(Category.objects.filter(slug__in=['biryani', 'curries', 'south-indian']))
            profile.favorite_items.set(MenuItem.objects.filter(name__in=[
                'Signature Butter Chicken', 'Mysore Masala Dosa', 'Hyderabadi Dum Chicken Biryani',
            ]))

        self.stdout.write(self.style.SUCCESS(
            'Phase 3 seed complete: 4 BuildMyMeal customization groups & demo TasteProfile configured!'
        ))
