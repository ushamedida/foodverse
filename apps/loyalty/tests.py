from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.core.models import RestaurantSettings
from apps.loyalty.models import Coupon, LoyaltyAccount, MealPlan, MealScheduleEntry
from apps.menu.models import Category, MenuItem


class FoodversePhase5Tests(TestCase):
    def setUp(self):
        RestaurantSettings.get_solo()
        self.cat = Category.objects.create(name='Mains', slug='mains')
        self.dish = MenuItem.objects.create(category=self.cat, name='Butter Chicken', price=Decimal('400.00'), is_available=True)
        self.customer = User.objects.create_user(
            username='p5cust', email='p5cust@example.com', password='Password@123',
            phone='+91 98765 88888', role=User.Role.CUSTOMER,
        )
        self.staff = User.objects.create_user(
            username='p5staff', email='p5staff@example.com', password='Password@123',
            phone='+91 98765 99999', role=User.Role.STAFF,
        )
        self.acc = LoyaltyAccount.objects.create(user=self.customer, points_balance=200, lifetime_points=600, tier=LoyaltyAccount.Tier.SILVER)
        now = timezone.now()
        self.coupon = Coupon.objects.create(
            code='TEST10', title='10% Off', discount_type=Coupon.DiscountType.PERCENT,
            discount_value=Decimal('10.00'), max_discount_amount=Decimal('100.00'),
            min_order_amount=Decimal('300.00'), valid_from=now - timedelta(days=1), valid_until=now + timedelta(days=10),
        )
        self.plan = MealPlan.objects.create(
            name='Weekly Veg', slug='weekly-veg', duration_type=MealPlan.DurationType.WEEKLY,
            duration_days=7, meals_per_day=1, total_meals=7, price=Decimal('999.00'),
            dietary_type=MealPlan.DietaryType.VEG, description='Test plan', sample_menu_summary='Rotating veg',
        )
        self.api = APIClient()

    def test_coupon_and_points_checkout_earn_and_refund(self):
        self.api.force_authenticate(user=self.customer)
        # Validate coupon preview
        val = self.api.post(reverse('api_coupon_validate'), {'code': 'TEST10', 'subtotal': '400.00'}, format='json')
        self.assertEqual(val.status_code, 200)
        self.assertEqual(Decimal(val.data['discount_amount']), Decimal('40.00'))

        # Add dish ₹400, apply TEST10 (-₹40 -> ₹360) and try redeeming too many points (200 > 25% of 360 = 90)
        self.api.post(reverse('api_cart_add'), {'menu_item': self.dish.id, 'quantity': 1}, format='json')
        bad_pts = self.api.post(reverse('api_checkout'), {
            'order_type': 'PICKUP', 'payment_method': 'COD', 'coupon_code': 'TEST10', 'redeem_points': 200,
        }, format='json')
        self.assertEqual(bad_pts.status_code, 400)

        # Valid checkout with 50 pts redeemed -> subtotal 400 - 40 - 50 = 310 + 5% GST (15.50) = 325.50
        chk = self.api.post(reverse('api_checkout'), {
            'order_type': 'PICKUP', 'payment_method': 'COD', 'coupon_code': 'TEST10', 'redeem_points': 50,
        }, format='json')
        self.assertEqual(chk.status_code, 201)
        self.assertEqual(Decimal(chk.data['coupon_discount']), Decimal('40.00'))
        self.assertEqual(Decimal(chk.data['points_discount']), Decimal('50.00'))
        self.assertEqual(Decimal(chk.data['total_amount']), Decimal('325.50'))
        self.acc.refresh_from_db()
        self.assertEqual(self.acc.points_balance, 150)

        # Cancel order -> 50 points refunded back to 200!
        cancel = self.api.post(reverse('api_order_cancel', kwargs={'order_number': chk.data['order_number']}))
        self.assertEqual(cancel.status_code, 200)
        self.acc.refresh_from_db()
        self.assertEqual(self.acc.points_balance, 200)

        # Place & complete order -> earns Silver 1.25x points!
        self.api.post(reverse('api_cart_add'), {'menu_item': self.dish.id, 'quantity': 1}, format='json')
        chk2 = self.api.post(reverse('api_checkout'), {'order_type': 'PICKUP', 'payment_method': 'COD'}, format='json')
        self.assertEqual(chk2.status_code, 201)
        order_num = chk2.data['order_number']
        self.api.force_authenticate(user=self.staff)
        for st in ('CONFIRMED', 'PREPARING', 'READY', 'COMPLETED'):
            r = self.api.post(reverse('api_staff_order_status', kwargs={'order_number': order_num}), {'status': st}, format='json')
            self.assertEqual(r.status_code, 200)
        self.acc.refresh_from_db()
        self.assertGreater(self.acc.points_balance, 200)

    def test_mealpass_subscribe_pause_and_resume(self):
        self.api.force_authenticate(user=self.customer)
        start = (timezone.localdate() + timedelta(days=1)).isoformat()
        sub_res = self.api.post(reverse('api_mealpass_subs'), {
            'plan': self.plan.id, 'start_date': start, 'preferred_slot': 'LUNCH',
        }, format='json')
        self.assertEqual(sub_res.status_code, 201)
        sub_id = sub_res.data['id']
        self.assertEqual(len(sub_res.data['schedule_entries']), 7)

        # Pause
        p = self.api.post(reverse('api_mealpass_toggle', kwargs={'pk': sub_id}), {'action': 'pause'}, format='json')
        self.assertEqual(p.status_code, 200)
        self.assertEqual(p.data['status'], 'PAUSED')
        self.assertEqual(MealScheduleEntry.objects.filter(subscription_id=sub_id, status='PAUSED').count(), 7)

        # Resume
        r = self.api.post(reverse('api_mealpass_toggle', kwargs={'pk': sub_id}), {'action': 'resume'}, format='json')
        self.assertEqual(r.status_code, 200)
        self.assertEqual(r.data['status'], 'ACTIVE')
        self.assertEqual(MealScheduleEntry.objects.filter(subscription_id=sub_id, status='SCHEDULED').count(), 7)

    def test_phase5_web_pages_render(self):
        self.client.force_login(self.customer)
        self.assertEqual(self.client.get(reverse('loyalty:rewards')).status_code, 200)
        self.assertEqual(self.client.get(reverse('loyalty:mealpass')).status_code, 200)
