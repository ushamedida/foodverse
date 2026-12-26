from datetime import timedelta
from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APIClient

from apps.accounts.models import User
from apps.core.models import Notification, RestaurantSettings
from apps.dining.models import CelebrationPackage, DiningTable
from apps.menu.models import Category, MenuItem


class FoodversePhase4Tests(TestCase):
    def setUp(self):
        RestaurantSettings.get_solo()
        self.cat = Category.objects.create(name='Starters', slug='starters')
        self.dish = MenuItem.objects.create(category=self.cat, name='Paneer Tikka', price=Decimal('249.00'), is_available=True)
        self.table = DiningTable.objects.create(table_number='T1', label='Window Two', zone=DiningTable.Zone.INDOOR, capacity=4)
        self.pkg = CelebrationPackage.objects.create(
            name='Birthday Bash', slug='birthday-bash', description='Fun bday',
            base_price=Decimal('2500.00'), max_guests=6,
            decorations_included='Balloons', meal_arrangement='Platter',
        )
        self.customer = User.objects.create_user(
            username='p4cust', email='p4cust@example.com', password='Password@123',
            phone='+91 98765 66666', role=User.Role.CUSTOMER,
        )
        self.staff = User.objects.create_user(
            username='p4staff', email='p4staff@example.com', password='Password@123',
            phone='+91 98765 77777', role=User.Role.STAFF,
        )
        self.api = APIClient()

    def test_scan2dine_qr_order_sets_table_and_zero_delivery_fee(self):
        # Scan QR in browser redirects to menu & sets session
        resp = self.client.get(reverse('dining:scan_table_qr', kwargs={'qr_token': self.table.qr_token}))
        self.assertRedirects(resp, reverse('menu:menu_list'))
        self.assertEqual(self.client.session['dine_in_table_id'], self.table.id)

        # Dine-In checkout via API with qr_token
        self.api.force_authenticate(user=self.customer)
        self.api.post(reverse('api_cart_add'), {'menu_item': self.dish.id, 'quantity': 1}, format='json')
        chk = self.api.post(reverse('api_checkout'), {
            'order_type': 'DINE_IN', 'payment_method': 'COD', 'table_qr_token': self.table.qr_token,
        }, format='json')
        self.assertEqual(chk.status_code, 201)
        self.assertEqual(Decimal(chk.data['delivery_fee']), Decimal('0.00'))
        self.assertIn('T1', chk.data['table_label_snapshot'])

    def test_tablebook_availability_and_double_booking_prevention(self):
        tomorrow = timezone.localdate() + timedelta(days=1)
        self.api.force_authenticate(user=self.customer)

        r1 = self.api.post(reverse('api_table_reservations'), {
            'reservation_date': tomorrow.isoformat(),
            'time_slot': '7:00 PM',
            'guest_count': 4,
            'table_id': self.table.id,
        }, format='json')
        self.assertEqual(r1.status_code, 201)
        self.assertTrue(r1.data['booking_code'].startswith('TB-'))

        # Double booking same table + date + slot must fail
        r2 = self.api.post(reverse('api_table_reservations'), {
            'reservation_date': tomorrow.isoformat(),
            'time_slot': '7:00 PM',
            'guest_count': 2,
            'table_id': self.table.id,
        }, format='json')
        self.assertEqual(r2.status_code, 400)

        # Availability endpoint now returns 0 tables
        avail = self.api.get(reverse('api_table_availability'), {
            'date': tomorrow.isoformat(), 'time_slot': '7:00 PM', 'guests': 2,
        })
        self.assertEqual(len(avail.data['available_tables']), 0)

    def test_celebration_box_validation_and_snapshot_price(self):
        self.api.force_authenticate(user=self.customer)
        event_date = (timezone.localdate() + timedelta(days=3)).isoformat()

        # Exceeding max_guests rejected
        bad = self.api.post(reverse('api_celebration_bookings'), {
            'package': self.pkg.id, 'event_date': event_date, 'guest_count': 12,
        }, format='json')
        self.assertEqual(bad.status_code, 400)

        # Valid booking snapshots DB price (ignores spoofed price)
        ok = self.api.post(reverse('api_celebration_bookings'), {
            'package': self.pkg.id, 'event_date': event_date, 'guest_count': 4,
            'honoree_name': 'Priya', 'cake_message': 'HBD Priya!', 'package_price_snapshot': '1.00',
        }, format='json')
        self.assertEqual(ok.status_code, 201)
        self.assertEqual(Decimal(ok.data['package_price_snapshot']), Decimal('2500.00'))
        self.assertTrue(Notification.objects.filter(user=self.customer, title__icontains='CelebrationBox').exists())

    def test_phase4_web_pages_render(self):
        for url in [reverse('dining:scan2dine'), reverse('dining:table_book'), reverse('dining:celebration_box')]:
            self.assertEqual(self.client.get(url).status_code, 200)
        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(reverse('staff:bookings')).status_code, 200)
