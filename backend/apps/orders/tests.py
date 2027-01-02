from decimal import Decimal

from django.test import TestCase
from django.urls import reverse
from rest_framework.test import APIClient

from apps.accounts.models import Address, User
from apps.core.models import RestaurantSettings
from apps.menu.models import Category, MenuItem, Review
from apps.orders.models import Order
from apps.orders.services import generate_sandbox_signature


class FoodversePhase1Tests(TestCase):
    def setUp(self):
        self.settings_obj = RestaurantSettings.get_solo()
        self.category = Category.objects.create(name='Biryani', slug='biryani')
        self.dish = MenuItem.objects.create(
            category=self.category,
            name='Dum Biryani',
            price=Decimal('300.00'),
            dietary_type=MenuItem.DietaryType.NON_VEG,
            spice_level=MenuItem.SpiceLevel.SPICY,
            is_available=True,
        )
        self.sold_out_dish = MenuItem.objects.create(
            category=self.category,
            name='Sold Out Kebab',
            price=Decimal('200.00'),
            dietary_type=MenuItem.DietaryType.VEG,
            spice_level=MenuItem.SpiceLevel.MILD,
            is_available=False,
        )
        self.customer = User.objects.create_user(
            username='cust1', email='cust1@example.com', password='Password@123',
            phone='+91 98765 00001', role=User.Role.CUSTOMER,
        )
        self.staff = User.objects.create_user(
            username='staff1', email='staff1@example.com', password='Password@123',
            phone='+91 98765 00002', role=User.Role.STAFF,
        )
        self.address = Address.objects.create(
            user=self.customer, recipient_name='Cust One', phone='+91 98765 00001',
            address_line1='12 MG Road', city='Bengaluru', state='Karnataka', pincode='560001',
        )
        self.api = APIClient()

    def test_public_registration_forces_customer_role(self):
        res = self.api.post(reverse('api_register'), {
            'username': 'hacker',
            'email': 'hacker@example.com',
            'first_name': 'Hack',
            'phone': '+91 99999 00000',
            'password': 'StrongPassword@123',
            'password_confirm': 'StrongPassword@123',
            'role': 'ADMIN',  # Attempted privilege escalation
        }, format='json')
        self.assertEqual(res.status_code, 201)
        user = User.objects.get(username='hacker')
        self.assertEqual(user.role, User.Role.CUSTOMER)
        self.assertFalse(user.is_staff)

    def test_menu_api_filtering(self):
        res = self.api.get(reverse('api_menu_items'), {'dietary': 'NON_VEG', 'spice': 'SPICY'})
        self.assertEqual(res.status_code, 200)
        names = [item['name'] for item in res.data['results']]
        self.assertIn('Dum Biryani', names)
        self.assertNotIn('Sold Out Kebab', names)

    def test_full_checkout_payment_and_staff_workflow(self):
        # JWT Login as customer
        login_res = self.api.post(reverse('api_login'), {
            'identifier': 'cust1@example.com', 'password': 'Password@123'
        }, format='json')
        self.assertEqual(login_res.status_code, 200)
        token = login_res.data['tokens']['access']
        self.api.credentials(HTTP_AUTHORIZATION=f'Bearer {token}')

        # Unavailable item rejected
        bad_cart = self.api.post(reverse('api_cart_add'), {'menu_item': self.sold_out_dish.id, 'quantity': 1}, format='json')
        self.assertEqual(bad_cart.status_code, 400)

        # Add 2 Dum Biryani (₹600 subtotal -> FREE delivery above ₹499, GST 5% = ₹30, Total = ₹630)
        add_res = self.api.post(reverse('api_cart_add'), {'menu_item': self.dish.id, 'quantity': 2}, format='json')
        self.assertEqual(add_res.status_code, 201)

        # Checkout ignoring any spoofed price fields
        chk_res = self.api.post(reverse('api_checkout'), {
            'order_type': 'DELIVERY',
            'payment_method': 'ONLINE',
            'address_id': self.address.id,
            'total_amount': '1.00',  # Spoof attempt — must be ignored server-side
        }, format='json')
        self.assertEqual(chk_res.status_code, 201)
        order_number = chk_res.data['order_number']
        self.assertEqual(Decimal(chk_res.data['subtotal']), Decimal('600.00'))
        self.assertEqual(Decimal(chk_res.data['delivery_fee']), Decimal('0.00'))
        self.assertEqual(Decimal(chk_res.data['tax_amount']), Decimal('30.00'))
        self.assertEqual(Decimal(chk_res.data['total_amount']), Decimal('630.00'))

        # Verify sandbox payment with invalid signature rejected
        bad_sig = self.api.post(
            reverse('api_payment_verify', kwargs={'order_number': order_number}),
            {'outcome': 'success', 'gateway_payment_id': 'pay_x', 'gateway_signature': 'bad_sig'},
            format='json',
        )
        self.assertEqual(bad_sig.status_code, 400)

        # Verify sandbox payment with valid HMAC signature succeeds
        order = Order.objects.get(order_number=order_number)
        payment = order.payments.first()
        valid_sig = generate_sandbox_signature(payment.gateway_order_id, 'pay_test_123')
        pay_res = self.api.post(
            reverse('api_payment_verify', kwargs={'order_number': order_number}),
            {'outcome': 'success', 'gateway_payment_id': 'pay_test_123', 'gateway_signature': valid_sig},
            format='json',
        )
        self.assertEqual(pay_res.status_code, 200)
        self.assertEqual(pay_res.data['payment_status'], 'PAID')

        # Customer cannot access staff API
        staff_forbidden = self.api.get(reverse('api_staff_orders'))
        self.assertEqual(staff_forbidden.status_code, 403)

        # Staff transitions order Placed -> Confirmed -> Preparing -> Ready -> Out for Delivery -> Completed
        self.api.force_authenticate(user=self.staff)
        for next_status in ['CONFIRMED', 'PREPARING', 'READY', 'OUT_FOR_DELIVERY', 'COMPLETED']:
            tr_res = self.api.post(
                reverse('api_staff_order_status', kwargs={'order_number': order_number}),
                {'status': next_status},
                format='json',
            )
            self.assertEqual(tr_res.status_code, 200, f'Failed transitioning to {next_status}: {tr_res.data}')
            self.assertEqual(tr_res.data['status'], next_status)

        # Review updates dish rating atomically
        Review.objects.create(user=self.customer, menu_item=self.dish, rating=5, title='Awesome')
        self.dish.refresh_from_db()
        self.assertEqual(self.dish.rating_avg, Decimal('5.00'))
        self.assertEqual(self.dish.rating_count, 1)

    def test_web_pages_render_cleanly(self):
        for url in [reverse('core:home'), reverse('menu:menu_list'), reverse('core:help_support'), reverse('accounts:login'), reverse('accounts:register')]:
            resp = self.client.get(url)
            self.assertEqual(resp.status_code, 200, f'{url} returned {resp.status_code}')

        self.client.force_login(self.staff)
        self.assertEqual(self.client.get(reverse('staff:dashboard')).status_code, 200)
        self.assertEqual(self.client.get(reverse('staff:menu_stock')).status_code, 200)
        self.assertEqual(self.client.get(reverse('staff:tickets')).status_code, 200)
