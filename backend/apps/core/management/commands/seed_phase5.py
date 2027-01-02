"""
Seed Phase 5 Customer Loyalty data (idempotent):
  - 4 RewardLoop coupons (WELCOME10, FEAST100, BIRYANI50, SAVE15)
  - Demo Silver-tier LoyaltyAccount with 650 pts for `ananya`
  - 4 MealPass weekly & monthly subscription plans

Usage:
    python manage.py seed_phase5
"""
from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.loyalty.models import Coupon, LoyaltyAccount, MealPlan, PointTransaction


class Command(BaseCommand):
    help = 'Seed Phase 5 RewardLoop coupons, loyalty wallet, and MealPass plans.'

    @transaction.atomic
    def handle(self, *args, **options):
        now = timezone.now()
        coupons_data = [
            ('WELCOME10', 'Welcome 10% Off', 'Enjoy 10% off your order (up to ₹100).', Coupon.DiscountType.PERCENT, '10.00', '100.00', '199.00', 180),
            ('FEAST100', 'Flat ₹100 Off Feast', 'Save ₹100 flat on family orders above ₹599.', Coupon.DiscountType.FLAT, '100.00', None, '599.00', 90),
            ('BIRYANI50', 'Flat ₹50 Off', 'Quick ₹50 discount on orders above ₹299.', Coupon.DiscountType.FLAT, '50.00', None, '299.00', 90),
            ('SAVE15', 'Weekend 15% Off', 'Save 15% (up to ₹150) on orders above ₹449.', Coupon.DiscountType.PERCENT, '15.00', '150.00', '449.00', 60),
        ]
        for code, title, desc, dtype, dval, max_d, min_o, days in coupons_data:
            Coupon.objects.update_or_create(
                code=code,
                defaults={
                    'title': title,
                    'description': desc,
                    'discount_type': dtype,
                    'discount_value': Decimal(dval),
                    'max_discount_amount': Decimal(max_d) if max_d else None,
                    'min_order_amount': Decimal(min_o),
                    'valid_from': now - timedelta(days=1),
                    'valid_until': now + timedelta(days=days),
                    'usage_limit': 1000,
                    'per_user_limit': 5,
                    'is_active': True,
                },
            )

        plans_data = [
            (
                'Veg Tiffin Express (Weekly)', 'veg-tiffin-weekly', MealPlan.DurationType.WEEKLY,
                7, 1, 7, '1049.00', MealPlan.DietaryType.VEG,
                'Homestyle pure vegetarian lunch or dinner bowls freshly packed every day for a week.',
                'Paneer Lababdar, Dal Makhani, Subz Dum Biryani, Mysore Masala Dosa & more', 1,
            ),
            (
                'Chef Non-Veg Feast (Weekly)', 'nonveg-feast-weekly', MealPlan.DurationType.WEEKLY,
                7, 1, 7, '1399.00', MealPlan.DietaryType.NON_VEG,
                'High-protein signature Indian chicken & egg meals rotated daily with zero repetition.',
                'Butter Chicken, Hyderabadi Dum Biryani, Malai Kebab Bowl & Egg Roast Biryani', 2,
            ),
            (
                'Pro Monthly Veg Pass', 'pro-monthly-veg', MealPlan.DurationType.MONTHLY,
                30, 1, 30, '4199.00', MealPlan.DietaryType.VEG,
                'Best-value monthly lunch or dinner subscription with unlimited pause/resume flexibility.',
                '30 chef-curated rotating vegetarian thalis, biryanis, curries & South Indian classics', 3,
            ),
            (
                'Dual-Meal Power Plan (Weekly)', 'dual-meal-weekly', MealPlan.DurationType.WEEKLY,
                7, 2, 14, '2399.00', MealPlan.DietaryType.MIXED,
                'Lunch AND dinner covered for the entire week with balanced veg & non-veg nutrition.',
                '14 fresh meals combining Protein-rich Non-Veg & wholesome Vegetarian Indian bowls', 4,
            ),
        ]
        for name, slug, dur, days, mpd, total, price, diet, desc, sample, order in plans_data:
            MealPlan.objects.update_or_create(
                slug=slug,
                defaults={
                    'name': name,
                    'duration_type': dur,
                    'duration_days': days,
                    'meals_per_day': mpd,
                    'total_meals': total,
                    'price': Decimal(price),
                    'dietary_type': diet,
                    'description': desc,
                    'sample_menu_summary': sample,
                    'is_active': True,
                    'display_order': order,
                },
            )

        # Demo customer LoyaltyAccount
        customer = User.objects.filter(username='ananya').first()
        if customer:
            acc, created = LoyaltyAccount.objects.get_or_create(
                user=customer,
                defaults={'points_balance': 650, 'lifetime_points': 650, 'tier': LoyaltyAccount.Tier.SILVER},
            )
            if created:
                PointTransaction.objects.create(
                    account=acc,
                    tx_type=PointTransaction.TxType.BONUS,
                    points=650,
                    balance_after=650,
                    description='Welcome & loyalty seed bonus (Silver Tier)',
                )

        self.stdout.write(self.style.SUCCESS(
            f'Phase 5 seed complete: {len(coupons_data)} coupons, {len(plans_data)} MealPass plans, demo RewardLoop wallet!'
        ))
