import json
from pathlib import Path

from django.conf import settings
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse

from apps.accounts.models import User
from apps.dining.models import CelebrationPackage, DiningTable
from apps.discovery.models import FoodDNA, FoodRescueListing, TimeSlot
from apps.experience.models import CustomizationGroup
from apps.loyalty.models import Coupon, MealPlan
from apps.menu.models import MenuItem


class FoodversePhase6AuditTests(TestCase):
    def test_seed_all_idempotent_and_complete(self):
        call_command('seed_all', verbosity=0)
        call_command('seed_all', verbosity=0)  # Must be safe to run twice
        self.assertGreaterEqual(MenuItem.objects.count(), 18)
        self.assertGreaterEqual(FoodDNA.objects.count(), 18)
        self.assertGreaterEqual(TimeSlot.objects.count(), 8)
        self.assertGreaterEqual(FoodRescueListing.objects.count(), 5)
        self.assertGreaterEqual(CustomizationGroup.objects.count(), 4)
        self.assertGreaterEqual(DiningTable.objects.count(), 8)
        self.assertGreaterEqual(CelebrationPackage.objects.count(), 4)
        self.assertGreaterEqual(Coupon.objects.count(), 4)
        self.assertGreaterEqual(MealPlan.objects.count(), 4)
        self.assertTrue(User.objects.filter(email='staff@foodverse.local').exists())

    def test_security_headers_and_access_controls(self):
        resp = self.client.get(reverse('core:home'))
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.headers.get('X-Frame-Options'), 'DENY')
        self.assertEqual(resp.headers.get('X-Content-Type-Options'), 'nosniff')

        # Anonymous cannot access staff dashboard or private APIs
        staff_page = self.client.get(reverse('staff:dashboard'))
        self.assertEqual(staff_page.status_code, 302)
        for api_name in ('api_orders_list', 'api_rewards', 'api_staff_orders'):
            self.assertEqual(self.client.get(reverse(api_name)).status_code, 401)

    def test_postman_collection_is_valid_json(self):
        collection_path = Path(settings.BASE_DIR).parent / 'docs' / 'FOODVERSE_API.postman_collection.json'
        self.assertTrue(collection_path.exists())
        data = json.loads(collection_path.read_text(encoding='utf-8'))
        self.assertEqual(data['info']['schema'], 'https://schema.getpostman.com/json/collection/v2.1.0/collection.json')
        self.assertGreaterEqual(len(data['item']), 9)
