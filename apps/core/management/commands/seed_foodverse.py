"""
Seed FOODVERSE with realistic Indian restaurant data, demo accounts,
FAQs, sample reviews, and an active sample order.

Usage:
    python manage.py seed_foodverse
"""
from decimal import Decimal
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand
from django.db import transaction

from apps.accounts.models import Address, User
from apps.core.models import FAQItem, Notification, RestaurantSettings
from apps.menu.models import Category, MenuItem, Review
from apps.orders.models import Order, OrderItem, OrderStatusHistory, Payment


SVG_PALETTES = {
    'starters': ('#fff1e0', '#fdba74', '#c2410c', '#ea580c', 'STARTER'),
    'biryani': ('#fef9c3', '#fde047', '#a16207', '#ca8a04', 'BIRYANI'),
    'curries': ('#fee2e2', '#fca5a5', '#991b1b', '#dc2626', 'CURRY'),
    'breads': ('#fef3c7', '#fcd34d', '#92400e', '#d97706', 'TANDOOR'),
    'south-indian': ('#dcfce7', '#86efac', '#166534', '#16a34a', 'SOUTH INDIAN'),
    'desserts-drinks': ('#fce7f3', '#f9a8d4', '#9d174d', '#db2777', 'SWEET & SIP'),
}


# High-quality realistic dish image mapping (local generated studio photos in /media/dishes/
# paired with verified Unsplash / Pexels / Wikimedia Commons photography).
DISH_IMAGE_URLS = {
    'Smoked Paneer Tikka': 'https://commons.wikimedia.org/wiki/Special:FilePath/Paneer_tikka_with_onion_and_capsicum.jpg?width=900',
    'Chicken Malai Kebab': '/media/dishes/chicken-malai-kebab.jpg',
    'Crispy Gobi Manchurian': '/media/dishes/crispy-gobi-manchurian.jpg',
    'Hyderabadi Dum Chicken Biryani': 'https://images.unsplash.com/photo-1589302168068-964664d93dc0?auto=format&fit=crop&w=900&q=80',
    'Subz Royal Dum Biryani': 'https://images.pexels.com/photos/9738983/pexels-photo-9738983.jpeg?auto=compress&cs=tinysrgb&w=900',
    'Egg Pepper Roast Biryani': '/media/dishes/egg-pepper-roast-biryani.jpg',
    'Signature Butter Chicken': 'https://images.pexels.com/photos/37295815/pexels-photo-37295815/free-photo-of-delicious-butter-chicken-in-creamy-sauce.jpeg?auto=compress&cs=tinysrgb&w=900',
    'Paneer Lababdar': 'https://images.unsplash.com/photo-1631452180519-c014fe946bc7?auto=format&fit=crop&w=900&q=80',
    'Dal Makhani Overnight': 'https://images.unsplash.com/photo-1546833999-b9f581a1996d?auto=format&fit=crop&w=900&q=80',
    'Kolhapuri Veg Kadhai': '/media/dishes/kolhapuri-veg-kadhai.jpg',
    'Garlic Butter Naan': '/media/dishes/garlic-butter-naan.jpg',
    'Tandoori Whole Wheat Roti': '/media/dishes/tandoori-whole-wheat-roti.jpg',
    'Stuffed Cheese Kulcha': 'https://images.pexels.com/photos/28125427/pexels-photo-28125427/free-photo-of-naan-roti-tarkari-everest-tandoori-kitchen.jpeg?auto=compress&cs=tinysrgb&w=900',
    'Mysore Masala Dosa': 'https://commons.wikimedia.org/wiki/Special:FilePath/A_plate_of_South_Indian_Masala_Dosa.jpg?width=900',
    'Ghee Podi Idli Bites': 'https://images.pexels.com/photos/35514447/pexels-photo-35514447/free-photo-of-delicious-south-indian-idli-sambar-meal.jpeg?auto=compress&cs=tinysrgb&w=900',
    'Warm Gulab Jamun': 'https://commons.wikimedia.org/wiki/Special:FilePath/Gulab_Jamuns.jpg?width=900',
    'Alphonso Mango Lassi': 'https://images.unsplash.com/photo-1527661591475-527312dd65f5?auto=format&fit=crop&w=900&q=80',
    'Masala Chaas Cooler': 'https://commons.wikimedia.org/wiki/Special:FilePath/Mint_masala_chaas.JPG?width=900',
}


def generate_dish_svgs():
    out_dir = Path(settings.BASE_DIR) / 'static' / 'img' / 'dishes'
    out_dir.mkdir(parents=True, exist_ok=True)
    for slug, (bg1, bg2, text_col, accent, label) in SVG_PALETTES.items():
        svg_path = out_dir / f'{slug}.svg'
        svg_path.write_text(
            f'''<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 640 440">
  <defs>
    <linearGradient id="g-{slug}" x1="0" y1="0" x2="1" y2="1">
      <stop offset="0%" stop-color="{bg1}"/>
      <stop offset="100%" stop-color="{bg2}"/>
    </linearGradient>
    <radialGradient id="p-{slug}" cx="50%" cy="44%" r="52%">
      <stop offset="0%" stop-color="#ffffff"/>
      <stop offset="100%" stop-color="#f5efe6"/>
    </radialGradient>
  </defs>
  <rect width="640" height="440" fill="url(#g-{slug})"/>
  <circle cx="320" cy="205" r="142" fill="{accent}" opacity="0.10"/>
  <circle cx="320" cy="205" r="118" fill="url(#p-{slug})" stroke="{accent}" stroke-opacity="0.35" stroke-width="4"/>
  <circle cx="320" cy="205" r="84" fill="{accent}" opacity="0.90"/>
  <circle cx="290" cy="182" r="16" fill="#fef3c7" opacity="0.9"/>
  <circle cx="348" cy="196" r="13" fill="#fff7ed" opacity="0.88"/>
  <circle cx="316" cy="232" r="18" fill="#fde68a" opacity="0.9"/>
  <circle cx="352" cy="236" r="10" fill="#16a34a" opacity="0.85"/>
  <path d="M272 172 Q320 132 368 172" stroke="#ffffff" stroke-opacity="0.65" stroke-width="5" fill="none" stroke-linecap="round"/>
  <rect x="200" y="346" width="240" height="42" rx="21" fill="#ffffff" fill-opacity="0.85"/>
  <text x="320" y="373" text-anchor="middle" font-family="sans-serif" font-size="18" font-weight="800" letter-spacing="2" fill="{text_col}">{label}</text>
</svg>''',
            encoding='utf-8',
        )


class Command(BaseCommand):
    help = 'Seed FOODVERSE database with Phase 1 sample Indian restaurant menu, users, FAQs, and sample order.'

    @transaction.atomic
    def handle(self, *args, **options):
        generate_dish_svgs()
        self.stdout.write(self.style.SUCCESS('Generated crisp local SVG dish artwork.'))

        # 1. Restaurant Settings
        RestaurantSettings.objects.update_or_create(
            pk=1,
            defaults={
                'name': 'FOODVERSE',
                'tagline': 'Your Restaurant. Your Food. Your Experience.',
                'description': 'Our flagship single-restaurant smart dining kitchen serving authentic Indian recipes with zero aggregator markups.',
                'phone': '+91 98765 43210',
                'email': 'hello@foodverse.local',
                'address_line': '42 Spice Courtyard, MG Road',
                'city': 'Bengaluru',
                'state': 'Karnataka',
                'pincode': '560001',
                'delivery_fee': Decimal('40.00'),
                'free_delivery_above': Decimal('499.00'),
                'tax_rate_percent': Decimal('5.00'),
                'min_order_amount': Decimal('99.00'),
                'estimated_prep_minutes': 25,
                'is_open': True,
                'is_accepting_orders': True,
            },
        )

        # 2. Users (Admin, Staff, Customer)
        admin_user, _ = User.objects.get_or_create(
            username='admin',
            defaults={
                'email': 'admin@foodverse.local',
                'first_name': 'Foodverse',
                'last_name': 'Admin',
                'phone': '+91 90000 00001',
                'role': User.Role.ADMIN,
                'is_staff': True,
                'is_superuser': True,
            },
        )
        admin_user.set_password('Admin@123')
        admin_user.save()

        staff_user, _ = User.objects.get_or_create(
            username='kitchenstaff',
            defaults={
                'email': 'staff@foodverse.local',
                'first_name': 'Rohan',
                'last_name': 'Chef',
                'phone': '+91 90000 00002',
                'role': User.Role.STAFF,
                'is_staff': True,
            },
        )
        staff_user.set_password('Staff@123')
        staff_user.save()

        customer_user, _ = User.objects.get_or_create(
            username='ananya',
            defaults={
                'email': 'customer@foodverse.local',
                'first_name': 'Ananya',
                'last_name': 'Sharma',
                'phone': '+91 98765 11223',
                'role': User.Role.CUSTOMER,
            },
        )
        customer_user.set_password('Customer@123')
        customer_user.save()

        address = Address.objects.filter(user=customer_user, label=Address.Label.HOME).first()
        if not address:
            address = Address.objects.create(
                user=customer_user,
                label=Address.Label.HOME,
                recipient_name='Ananya Sharma',
                phone='+91 98765 11223',
                address_line1='Flat 402, Palm Breeze Residency',
                address_line2='Indiranagar 100 Feet Road',
                landmark='Near Metro Station',
                city='Bengaluru',
                state='Karnataka',
                pincode='560038',
                is_default=True,
            )

        # 3. Categories
        cat_data = [
            ('Starters', 'starters', 'Crispy tandoori & street-style appetizers', 'bi-fire', 1),
            ('Biryani & Rice', 'biryani', 'Slow-cooked dum biryanis & fragrant pulao', 'bi-cup-hot', 2),
            ('Curries & Mains', 'curries', 'Rich north & south Indian gravies', 'bi-bowl-hot', 3),
            ('Tandoori Breads', 'breads', 'Freshly slapped naan, roti & parathas', 'bi-layers', 4),
            ('South Indian', 'south-indian', 'Crisp dosas, fluffy idlis & chutneys', 'bi-brightness-high', 5),
            ('Desserts & Drinks', 'desserts-drinks', 'Traditional mithai, lassi & coolers', 'bi-cup-straw', 6),
        ]
        categories = {}
        for name, slug, desc, icon, order in cat_data:
            cat, _ = Category.objects.update_or_create(
                slug=slug,
                defaults={'name': name, 'description': desc, 'icon_class': icon, 'display_order': order, 'is_active': True},
            )
            categories[slug] = cat

        # 4. 18 Authentic Indian Menu Items
        dishes = [
            # Starters
            ('starters', 'Smoked Paneer Tikka', 'Char-grilled cottage cheese cubes marinated in hung curd & spices.', '249', '299', 'VEG', 'MEDIUM', 18, '6 pieces', True, True),
            ('starters', 'Chicken Malai Kebab', 'Melt-in-mouth cream, cashew & cardamom roasted chicken morsels.', '299', None, 'NON_VEG', 'MILD', 20, '6 pieces', True, True),
            ('starters', 'Crispy Gobi Manchurian', 'Golden cauliflower tossed in tangy garlic-soy wok glaze.', '199', None, 'VEGAN', 'SPICY', 15, '1 plate', False, False),
            # Biryani
            ('biryani', 'Hyderabadi Dum Chicken Biryani', 'Layered basmati rice, saffron, fried onions & tender marinated chicken.', '349', '399', 'NON_VEG', 'SPICY', 28, 'Serves 1-2', True, True),
            ('biryani', 'Subz Royal Dum Biryani', 'Aromatic garden vegetables & paneer slow-sealed in a clay handi.', '279', None, 'VEG', 'MEDIUM', 25, 'Serves 1-2', True, False),
            ('biryani', 'Egg Pepper Roast Biryani', 'Spiced boiled eggs layered with caramelized onion masala rice.', '259', None, 'EGG', 'SPICY', 22, 'Serves 1', False, False),
            # Curries
            ('curries', 'Signature Butter Chicken', 'Silky smoked tomato-butter gravy finished with fenugreek leaves.', '339', '389', 'NON_VEG', 'MILD', 22, '350g bowl', True, True),
            ('curries', 'Paneer Lababdar', 'Velvety cashew-tomato curry with roasted paneer cubes & herbs.', '289', None, 'VEG', 'MEDIUM', 20, '350g bowl', True, True),
            ('curries', 'Dal Makhani Overnight', 'Whole black lentils slow-simmered for 14 hours with white butter.', '249', None, 'VEG', 'MILD', 15, '350g bowl', False, True),
            ('curries', 'Kolhapuri Veg Kadhai', 'Fiery Maharashtrian roasted spice gravy with bell peppers.', '259', None, 'VEGAN', 'EXTRA_SPICY', 20, '350g bowl', False, False),
            # Breads
            ('breads', 'Garlic Butter Naan', 'Soft clay-oven leavened flatbread topped with roasted garlic & coriander.', '69', None, 'VEG', 'NONE', 8, '1 piece', False, True),
            ('breads', 'Tandoori Whole Wheat Roti', 'Smoky hearth-baked whole wheat roti brushed with optional ghee.', '45', None, 'VEGAN', 'NONE', 6, '1 piece', False, False),
            ('breads', 'Stuffed Cheese Kulcha', 'Flaky tandoori bread stuffed with spiced herbs & melted mozzarella.', '119', None, 'VEG', 'MILD', 10, '1 piece', False, False),
            # South Indian
            ('south-indian', 'Mysore Masala Dosa', 'Crisp fermented rice crepe lined with spicy red chutney & potato bhaji.', '169', '199', 'VEGAN', 'MEDIUM', 15, '1 large dosa', True, True),
            ('south-indian', 'Ghee Podi Idli Bites', 'Mini steamed rice cakes tossed in toasted lentil gun-powder & ghee.', '149', None, 'VEG', 'SPICY', 12, '8 mini idlis', False, False),
            # Desserts & Drinks
            ('desserts-drinks', 'Warm Gulab Jamun', 'Golden milk-solid dumplings steeped in rose & saffron sugar syrup.', '119', None, 'VEG', 'NONE', 6, '2 pieces', False, True),
            ('desserts-drinks', 'Alphonso Mango Lassi', 'Thick churned yogurt smoothie blended with ripe Alphonso mangoes.', '129', None, 'VEG', 'NONE', 5, '300ml glass', True, True),
            ('desserts-drinks', 'Masala Chaas Cooler', 'Refreshing spiced buttermilk with roasted cumin, mint & ginger.', '79', None, 'VEGAN', 'MILD', 5, '300ml glass', False, False),
        ]

        created_items = {}
        for idx, (cat_slug, name, short_desc, price, cmp_price, diet, spice, prep, serving, featured, bestseller) in enumerate(dishes, start=1):
            item, _ = MenuItem.objects.update_or_create(
                name=name,
                defaults={
                    'category': categories[cat_slug],
                    'short_description': short_desc,
                    'description': f'{short_desc} Crafted fresh to order inside the FOODVERSE kitchen using hand-roasted spices and quality ingredients.',
                    'price': Decimal(price),
                    'compare_at_price': Decimal(cmp_price) if cmp_price else None,
                    'dietary_type': diet,
                    'spice_level': spice,
                    'prep_time_minutes': prep,
                    'serving_size': serving,
                    'image_url': DISH_IMAGE_URLS.get(name, f'/static/img/dishes/{cat_slug}.svg'),
                    'is_available': True,
                    'is_featured': featured,
                    'is_bestseller': bestseller,
                    'display_order': idx,
                },
            )
            created_items[name] = item

        # 5. Sample Reviews
        sample_reviews = [
            ('Hyderabadi Dum Chicken Biryani', 5, 'Authentic aroma!', 'Every grain of rice was fluffy and full of saffron flavor. Delivered piping hot!'),
            ('Signature Butter Chicken', 5, 'Creamy perfection', 'Rich without being overly sweet. Pairs amazingly with Garlic Butter Naan.'),
            ('Mysore Masala Dosa', 4, 'Super crisp dosa', 'Love the spicy chutney inside and the sambar tasted freshly tempered.'),
        ]
        for dish_name, rating, title, comment in sample_reviews:
            Review.objects.update_or_create(
                user=customer_user,
                menu_item=created_items[dish_name],
                defaults={
                    'rating': rating,
                    'title': title,
                    'comment': comment,
                    'is_verified_purchase': True,
                    'is_visible': True,
                },
            )

        # 6. FAQs
        faqs = [
            ('ORDERING', 'How is FOODVERSE different from food aggregator apps?', 'FOODVERSE is our own dedicated single-restaurant platform. You get direct kitchen pricing, zero hidden platform markups, faster kitchen updates, and upcoming smart features like FoodDNA & TableBook.', 1),
            ('DELIVERY', 'How do I qualify for free delivery?', 'Home delivery is free on all orders above ₹499. Below ₹499, a flat ₹40 delivery fee applies. Self-pickup is always free.', 2),
            ('PAYMENT', 'Are online payments real in this demo?', 'No. Online payments currently run in Sandbox Test Mode so you can safely simulate success or failure flows. Cash on Delivery (COD) is also supported.', 3),
            ('ORDERING', 'Can I cancel my order after placing it?', 'Yes, you can cancel your order anytime while it is in the "Placed" stage before our kitchen confirms it.', 4),
            ('ACCOUNT', 'Can I reuse my FOODVERSE account on the upcoming Android app?', 'Yes! Both the web app and future Android app share the same JWT-secured Django REST API (/api/v1/).', 5),
        ]
        for category, question, answer, order_idx in faqs:
            FAQItem.objects.update_or_create(
                question=question,
                defaults={'category': category, 'answer': answer, 'display_order': order_idx, 'is_active': True},
            )

        # 7. Seed one sample active order so Staff Console immediately looks live
        if not Order.objects.exists():
            item1 = created_items['Signature Butter Chicken']
            item2 = created_items['Garlic Butter Naan']
            subtotal = item1.price + (item2.price * 2)
            tax = (subtotal * Decimal('0.05')).quantize(Decimal('0.01'))
            delivery = Decimal('40.00')
            total = subtotal + tax + delivery

            order = Order.objects.create(
                user=customer_user,
                order_type=Order.OrderType.DELIVERY,
                status=Order.Status.PLACED,
                payment_method=Order.PaymentMethod.ONLINE,
                payment_status=Order.PaymentStatus.PAID,
                delivery_address=address,
                delivery_address_snapshot=address.formatted(),
                contact_name=address.recipient_name,
                contact_phone=address.phone,
                subtotal=subtotal,
                tax_amount=tax,
                delivery_fee=delivery,
                total_amount=total,
                customer_notes='Medium spicy, please include extra mint chutney.',
            )
            OrderItem.objects.create(
                order=order, menu_item=item1, item_name_snapshot=item1.name,
                unit_price_snapshot=item1.price, dietary_type_snapshot=item1.dietary_type,
                quantity=1, line_total=item1.price,
            )
            OrderItem.objects.create(
                order=order, menu_item=item2, item_name_snapshot=item2.name,
                unit_price_snapshot=item2.price, dietary_type_snapshot=item2.dietary_type,
                quantity=2, line_total=item2.price * 2,
            )
            OrderStatusHistory.objects.create(
                order=order, from_status='', to_status=Order.Status.PLACED,
                changed_by=customer_user, note='Seed sample order placed.',
            )
            Payment.objects.create(
                order=order, gateway=Payment.Gateway.MOCK, amount=total,
                gateway_order_id='order_fv_seed_001', gateway_payment_id='pay_fv_seed_001',
                status=Payment.Status.SUCCESS,
            )
            Notification.objects.create(
                user=customer_user,
                notif_type=Notification.NotificationType.ORDER,
                title=f'Order {order.order_number} Placed!',
                message=f'Sample order worth ₹{total} is waiting for staff confirmation.',
                link_url=f'/orders/{order.order_number}/',
            )

        self.stdout.write(self.style.SUCCESS('FOODVERSE Phase 1 seed data loaded successfully!'))
        self.stdout.write('  Admin:    admin@foodverse.local / Admin@123')
        self.stdout.write('  Staff:    staff@foodverse.local / Staff@123')
        self.stdout.write('  Customer: customer@foodverse.local / Customer@123')
