from datetime import time, timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import Address, User
from apps.core.models import Notification, RestaurantSettings
from apps.discovery.models import FoodDNA, FoodRescueListing, TimeSlot
from apps.menu.models import Category, MenuItem
from apps.orders.models import Order


class FoodversePhase2Tests(TestCase):
    def setUp(self):
        RestaurantSettings.get_solo()
        self.cat = Category.objects.create(name='Curries', slug='curries')
        self.dish = MenuItem.objects.create(
            category=self.cat, name='Paneer Lababdar', price=Decimal('300.00'),
            dietary_type=MenuItem.DietaryType.VEG, spice_level=MenuItem.SpiceLevel.MEDIUM, is_available=True,
        )
        self.dna = FoodDNA.objects.create(
            menu_item=self.dish,
            ingredients='Paneer, tomato, cashew, butter',
            allergens='Dairy, Tree Nuts',
            dietary_tags='Gluten-Free',
            portion_weight_grams=350,
            calories_kcal=480,
            protein_g=Decimal('19.5'),
        )
        self.customer = User.objects.create_user(
            username='cust_p2', email='custp2@example.com', password='Password@123',
            phone='+91 98765 22222', role=User.Role.CUSTOMER,
        )
        self.staff = User.objects.create_user(
            username='staff_p2', email='staffp2@example.com', password='Password@123',
            phone='+91 98765 33333', role=User.Role.STAFF,
        )
        self.address = Address.objects.create(
            user=self.customer, recipient_name='P2 User', phone='+91 98765 22222',
            address_line1='100 Indiranagar', city='Bengaluru', state='Karnataka', pincode='560038',
        )
        self.rescue = FoodRescueListing.objects.create(
            menu_item=self.dish,
            original_price=self.dish.price,
            rescue_price=Decimal('150.00'),
            initial_quantity=3,
            quantity_available=3,
            collection_deadline=timezone.now() + timedelta(hours=3),
            status=FoodRescueListing.Status.ACTIVE,
        )
        self.slot = TimeSlot.objects.create(
            label='8:00 PM – 8:30 PM',
            start_time=time(20, 0),
            end_time=time(20, 30),
            slot_type=TimeSlot.SlotType.BOTH,
            max_orders=1,
            lead_time_minutes=30,
        )
        self.api = APIClient()

    def test_food_dna_api(self):
        res = self.api.get(reverse('api_food_dna', kwargs={'slug': self.dish.slug}))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data['food_dna']['calories_kcal'], 480)
        self.assertIn('Dairy', res.data['food_dna']['allergens_list'])

    def test_mystery_meal_respects_budget(self):
        # Too low budget returns 404
        res_low = self.api.post(reverse('api_mystery_pick'), {'max_budget': 50}, format='json')
        self.assertEqual(res_low.status_code, 404)

        # Sufficient budget returns dish
        res_ok = self.api.post(reverse('api_mystery_pick'), {
            'max_budget': 350, 'dietary': 'VEG', 'spice': 'MEDIUM'
        }, format='json')
        self.assertEqual(res_ok.status_code, 200)
        self.assertEqual(res_ok.data['dish']['name'], 'Paneer Lababdar')

    def test_food_rescue_atomic_stock_checkout_and_restore_on_cancel(self):
        self.api.force_authenticate(user=self.customer)

        # Cannot claim more than live available stock (3)
        too_many = self.api.post(reverse('api_food_rescue_claim', kwargs={'pk': self.rescue.id}), {'quantity': 5}, format='json')
        self.assertEqual(too_many.status_code, 400)

        # Claim all 3 portions -> ₹450 subtotal (uses ₹150 rescue price, NOT ₹300 regular!)
        claim = self.api.post(reverse('api_food_rescue_claim', kwargs={'pk': self.rescue.id}), {'quantity': 3}, format='json')
        self.assertEqual(claim.status_code, 200)

        chk = self.api.post(reverse('api_checkout'), {
            'order_type': 'PICKUP', 'payment_method': 'COD',
        }, format='json')
        self.assertEqual(chk.status_code, 201)
        self.assertEqual(Decimal(chk.data['subtotal']), Decimal('450.00'))

        # Verify stock decremented & marked SOLD_OUT
        self.rescue.refresh_from_db()
        self.assertEqual(self.rescue.quantity_available, 0)
        self.assertEqual(self.rescue.status, FoodRescueListing.Status.SOLD_OUT)

        # Customer cancels PLACED order -> stock MUST be restored to 3 & ACTIVE!
        cancel = self.api.post(reverse('api_order_cancel', kwargs={'order_number': chk.data['order_number']}))
        self.assertEqual(cancel.status_code, 200)
        self.rescue.refresh_from_db()
        self.assertEqual(self.rescue.quantity_available, 3)
        self.assertEqual(self.rescue.status, FoodRescueListing.Status.ACTIVE)

    def test_time2eat_capacity_and_ready_notification(self):
        tomorrow = timezone.localdate() + timedelta(days=1)
        slots_res = self.api.get(reverse('api_time2eat_slots'), {'date': tomorrow.isoformat(), 'order_type': 'PICKUP'})
        self.assertEqual(slots_res.status_code, 200)
        self.assertEqual(slots_res.data['slots'][0]['remaining'], 1)

        # Place scheduled order
        self.api.force_authenticate(user=self.customer)
        self.api.post(reverse('api_cart_add'), {'menu_item': self.dish.id, 'quantity': 1}, format='json')
        chk = self.api.post(reverse('api_checkout'), {
            'order_type': 'PICKUP',
            'payment_method': 'COD',
            'is_scheduled': True,
            'scheduled_date': tomorrow.isoformat(),
            'time_slot_id': self.slot.id,
        }, format='json')
        self.assertEqual(chk.status_code, 201)
        order_num = chk.data['order_number']
        self.assertTrue(chk.data['is_scheduled'])

        # Second order for the same slot must be rejected (max_orders=1)
        self.api.post(reverse('api_cart_add'), {'menu_item': self.dish.id, 'quantity': 1}, format='json')
        chk2 = self.api.post(reverse('api_checkout'), {
            'order_type': 'PICKUP',
            'payment_method': 'COD',
            'is_scheduled': True,
            'scheduled_date': tomorrow.isoformat(),
            'time_slot_id': self.slot.id,
        }, format='json')
        self.assertEqual(chk2.status_code, 400)

        # Staff moves scheduled order to READY -> triggers Time2Eat notification
        self.api.force_authenticate(user=self.staff)
        for st in ('CONFIRMED', 'PREPARING', 'READY'):
            r = self.api.post(reverse('api_staff_order_status', kwargs={'order_number': order_num}), {'status': st}, format='json')
            self.assertEqual(r.status_code, 200)

        self.assertTrue(Notification.objects.filter(user=self.customer, message__icontains='Time2Eat').exists())

    def test_phase2_web_pages_render(self):
        for url in [
            reverse('discovery:mystery_meal'),
            reverse('discovery:food_rescue'),
            reverse('discovery:time2eat'),
            reverse('menu:dish_detail', kwargs={'slug': self.dish.slug}),
        ]:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, f'{url} failed with {resp.status_code}')

        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(reverse('staff:food_rescue')).status_code, 200)
