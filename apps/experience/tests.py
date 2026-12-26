from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.core.models import RestaurantSettings
from apps.discovery.models import FoodDNA
from apps.experience.models import CustomizationGroup, CustomizationOption, TasteProfile
from apps.menu.models import Category, MenuItem


class FoodversePhase3Tests(TestCase):
    def setUp(self):
        RestaurantSettings.get_solo()
        self.cat = Category.objects.create(name='Biryani', slug='biryani')
        self.veg_dish = MenuItem.objects.create(
            category=self.cat, name='Subz Biryani', price=Decimal('250.00'),
            dietary_type=MenuItem.DietaryType.VEG, spice_level=MenuItem.SpiceLevel.MEDIUM, is_available=True,
        )
        FoodDNA.objects.create(
            menu_item=self.veg_dish, ingredients='Rice, veggies, ghee', allergens='Dairy',
            calories_kcal=450, protein_g=Decimal('12.0'),
        )
        self.dairy_free_dish = MenuItem.objects.create(
            category=self.cat, name='Vegan Spiced Rice', price=Decimal('220.00'),
            dietary_type=MenuItem.DietaryType.VEGAN, spice_level=MenuItem.SpiceLevel.SPICY, is_available=True,
        )
        FoodDNA.objects.create(
            menu_item=self.dairy_free_dish, ingredients='Rice, spices, oil', allergens='',
            calories_kcal=340, protein_g=Decimal('20.0'),
        )
        self.group = CustomizationGroup.objects.create(
            name='Portion Size', selection_type=CustomizationGroup.SelectionType.SINGLE,
            is_required=True, max_selections=1,
        )
        self.group.menu_items.add(self.veg_dish)
        self.opt_reg = CustomizationOption.objects.create(
            group=self.group, name='Regular', extra_price=Decimal('0.00'), is_default=True,
        )
        self.opt_large = CustomizationOption.objects.create(
            group=self.group, name='Large', extra_price=Decimal('90.00'), is_default=False,
        )
        self.customer = User.objects.create_user(
            username='p3cust', email='p3cust@example.com', password='Password@123',
            phone='+91 98765 55555', role=User.Role.CUSTOMER,
        )
        self.api = APIClient()

    def test_taste_profile_excludes_avoided_allergens(self):
        self.api.force_authenticate(user=self.customer)
        res = self.api.patch(reverse('api_taste_profile'), {
            'dietary_preference': 'VEG',
            'avoid_allergens': 'Dairy',
        }, format='json')
        self.assertEqual(res.status_code, 200)

        recs = self.api.get(reverse('api_recommendations'))
        self.assertEqual(recs.status_code, 200)
        names = [r['dish']['name'] for r in recs.data]
        self.assertIn('Vegan Spiced Rice', names)
        self.assertNotIn('Subz Biryani', names)  # Contains Dairy!

    def test_build_my_meal_server_side_validation_and_dynamic_pricing(self):
        self.api.force_authenticate(user=self.customer)

        # Missing required Portion Size must fail with 400
        bad = self.api.post(reverse('api_cart_add'), {'menu_item': self.veg_dish.id, 'quantity': 1}, format='json')
        self.assertEqual(bad.status_code, 400)

        # Add Regular (₹250) + Large (₹340) -> separate cart lines with server-computed prices!
        r1 = self.api.post(reverse('api_cart_add'), {
            'menu_item': self.veg_dish.id, 'quantity': 1, 'option_ids': [self.opt_reg.id],
        }, format='json')
        self.assertEqual(r1.status_code, 201)

        r2 = self.api.post(reverse('api_cart_add'), {
            'menu_item': self.veg_dish.id, 'quantity': 1, 'option_ids': [self.opt_large.id],
            'customization_extra_price': '0.00',  # Attempted price spoof ignored!
        }, format='json')
        self.assertEqual(r2.status_code, 201)
        self.assertEqual(len(r2.data['items']), 2)
        self.assertEqual(Decimal(r2.data['totals']['subtotal']), Decimal('590.00'))

        # Checkout snapshots customizations onto OrderItem
        chk = self.api.post(reverse('api_checkout'), {'order_type': 'PICKUP', 'payment_method': 'COD'}, format='json')
        self.assertEqual(chk.status_code, 201)
        self.assertEqual(Decimal(chk.data['subtotal']), Decimal('590.00'))
        summaries = [i['customization_summary'] for i in chk.data['items']]
        self.assertTrue(any('Large' in s for s in summaries))

    def test_foodbot_live_menu_intelligence(self):
        r1 = self.api.post(reverse('api_foodbot_chat'), {'message': 'high protein dairy-free under 250'}, format='json')
        self.assertEqual(r1.status_code, 200)
        names = [d['name'] for d in r1.data['reply']['recommended_items']]
        self.assertIn('Vegan Spiced Rice', names)
        self.assertNotIn('Subz Biryani', names)

        r2 = self.api.post(reverse('api_foodbot_chat'), {'message': 'What are your hours and delivery fee?'}, format='json')
        self.assertEqual(r2.status_code, 200)
        self.assertIn('delivery fee', r2.data['reply']['message'].lower())

    def test_phase3_web_pages_render(self):
        self.client.force_login(self.customer)
        for url in [
            reverse('experience:taste_profile'),
            reverse('experience:foodbot'),
            reverse('menu:dish_detail', kwargs={'slug': self.veg_dish.slug}),
        ]:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, f'{url} failed with {resp.status_code}')
