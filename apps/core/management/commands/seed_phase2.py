"""
Seed Phase 2 Smart Discovery & Ordering data (idempotent):
  - FoodDNA profiles for all 18 seeded dishes
  - 5 active FoodRescue surplus listings with live countdown deadlines
  - 8 Time2Eat pickup/delivery time slots across the day

Usage:
    python manage.py seed_phase2
"""
from datetime import time, timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.discovery.models import FoodDNA, FoodRescueListing, TimeSlot
from apps.menu.models import MenuItem


FOOD_DNA_DATA = {
    'Smoked Paneer Tikka': (
        'Paneer (cottage cheese), hung yogurt, bell peppers, red onion, ginger-garlic paste, Kashmiri chili, garam masala, mustard oil, chaat masala',
        'Dairy', 'High-Protein, Gluten-Free, Tandoor-Special',
        260, 340, '22.5', '12.0', '22.0', '2.8', '4.2', 520, 'Char-grilled in clay tandoor', 'Mustard Oil', 4,
    ),
    'Chicken Malai Kebab': (
        'Boneless chicken breast, fresh cream, cashew paste, hung curd, white pepper, green cardamom, ginger, garlic, butter',
        'Dairy, Tree Nuts', 'High-Protein, Mild-Spice, Chef-Special',
        250, 390, '32.0', '8.5', '25.0', '1.2', '2.5', 560, 'Slow-roasted on skewers', 'Pure Butter', 4,
    ),
    'Crispy Gobi Manchurian': (
        'Cauliflower florets, corn flour, spring onion, garlic, ginger, soy sauce, red chili sauce, rice vinegar',
        'Soy, Gluten', 'Vegan, Crispy, Street-Style',
        240, 290, '6.0', '38.0', '12.5', '4.5', '7.8', 780, 'Double-fried & wok-tossed', 'Cold-Pressed Sunflower Oil', 3,
    ),
    'Hyderabadi Dum Chicken Biryani': (
        'Aged basmati rice, bone-in chicken, saffron milk, caramelized onions, mint, coriander, yogurt, whole garam masala, pure ghee',
        'Dairy', 'High-Protein, Gluten-Free, Slow-Cooked',
        450, 620, '34.0', '68.0', '23.0', '3.5', '3.0', 840, 'Kacchi dum sealed in copper handi', 'Pure Desi Ghee', 5,
    ),
    'Subz Royal Dum Biryani': (
        'Aged basmati rice, paneer, carrot, green peas, beans, saffron, fried onions, mint, yogurt, whole spices, ghee',
        'Dairy', 'Vegetarian, Gluten-Free, Aromatic',
        430, 510, '14.5', '72.0', '18.0', '6.2', '4.5', 710, 'Sealed clay-pot dum steaming', 'Pure Desi Ghee', 5,
    ),
    'Egg Pepper Roast Biryani': (
        'Aged basmati rice, boiled eggs, crushed black pepper, shallots, curry leaves, tomato, fennel, ghee',
        'Egg, Dairy', 'High-Protein, Gluten-Free, Spicy',
        420, 540, '21.0', '66.0', '20.5', '3.2', '2.8', 760, 'Layered roast & dum steaming', 'Cold-Pressed Oil & Ghee', 4,
    ),
    'Signature Butter Chicken': (
        'Tandoor chicken tikka, ripe tomatoes, cashew nuts, white butter, fresh cream, honey, kasuri methi, ginger, garlic',
        'Dairy, Tree Nuts', 'Gluten-Free, Bestseller, Creamy',
        350, 520, '31.0', '18.5', '35.0', '2.6', '8.2', 740, 'Charred then simmered in velvety makhani gravy', 'Cultured White Butter', 5,
    ),
    'Paneer Lababdar': (
        'Fresh paneer, tomato puree, cashew paste, grated paneer, butter, cream, green cardamom, fenugreek leaves',
        'Dairy, Tree Nuts', 'Gluten-Free, Rich-Gravy, Vegetarian',
        350, 480, '19.5', '21.0', '34.0', '3.4', '6.8', 690, 'Slow-simmered copper kadhai', 'White Butter', 5,
    ),
    'Dal Makhani Overnight': (
        'Whole black urad dal, red kidney beans, tomato puree, cultured butter, cream, ginger, Kashmiri chili',
        'Dairy', 'Gluten-Free, High-Fiber, Slow-Simmered',
        350, 430, '16.0', '44.0', '21.0', '11.5', '4.0', 620, '14-hour charcoal slow simmer', 'White Butter', 6,
    ),
    'Kolhapuri Veg Kadhai': (
        'Mixed seasonal vegetables, bell peppers, roasted coconut, dry red chilies, sesame seeds, coriander seeds, onion-tomato base',
        'Sesame', 'Vegan, Gluten-Free, Extra-Spicy',
        340, 310, '8.5', '34.0', '15.0', '7.8', '5.2', 750, 'High-flame kadhai roast', 'Groundnut Oil', 5,
    ),
    'Garlic Butter Naan': (
        'Refined wheat flour, yogurt, milk, roasted garlic, fresh coriander, cultured butter, nigella seeds',
        'Gluten, Dairy', 'Tandoor-Baked',
        110, 270, '7.5', '41.0', '8.5', '2.0', '2.4', 420, 'Hand-slapped inside clay tandoor', 'Cultured Butter', 2,
    ),
    'Tandoori Whole Wheat Roti': (
        'Whole wheat chakki atta, water, Himalayan pink salt, optional brush of ghee',
        'Gluten', 'Vegan (without ghee), Whole-Grain',
        75, 165, '5.2', '31.0', '2.0', '4.6', '0.8', 180, 'Clay-oven direct heat', 'None / Optional Ghee', 3,
    ),
    'Stuffed Cheese Kulcha': (
        'Flour dough, mozzarella & cheddar blend, fresh green chili, coriander, cumin, butter',
        'Gluten, Dairy', 'Cheesy, Kid-Friendly',
        150, 360, '13.5', '42.0', '15.0', '2.2', '2.6', 540, 'Stuffed & hearth-baked', 'Cultured Butter', 2,
    ),
    'Mysore Masala Dosa': (
        'Fermented rice & urad dal batter, spiced garlic-red chili chutney, tempered potato masala, served with sambar & coconut chutney',
        '', 'Vegan, Gluten-Free, Fermented',
        300, 380, '8.5', '58.0', '12.0', '5.4', '3.5', 610, 'Cast-iron tawa crisp roast', 'Cold-Pressed Sesame Oil', 2,
    ),
    'Ghee Podi Idli Bites': (
        'Steamed rice-lentil idlis, roasted lentil gun-powder (podi), pure cow ghee, curry leaves, mustard seeds',
        'Dairy', 'Gluten-Free, Fermented, Snackable',
        230, 320, '9.0', '46.0', '11.0', '4.1', '2.0', 530, 'Steamed & ghee-tossed', 'Pure Cow Ghee', 3,
    ),
    'Warm Gulab Jamun': (
        'Khoya (milk solids), wheat flour, cardamom, saffron, rose water, cane sugar syrup, pistachio garnish',
        'Dairy, Gluten, Tree Nuts', 'Classic-Mithai, Vegetarian',
        120, 320, '5.5', '48.0', '12.0', '0.6', '34.0', 110, 'Slow-fried & syrup-soaked', 'Pure Desi Ghee', 8,
    ),
    'Alphonso Mango Lassi': (
        'Alphonso mango pulp, thick set yogurt, cane sugar, green cardamom, saffron strands',
        'Dairy', 'Probiotic, Gluten-Free, Refreshing',
        300, 240, '6.5', '39.0', '6.2', '1.8', '32.0', 95, 'Chilled hand-churned blend', 'None', 3,
    ),
    'Masala Chaas Cooler': (
        'Fresh yogurt, chilled water, roasted cumin, black salt, mint leaves, green chili, ginger',
        'Dairy', 'Low-Calorie, Probiotic, Gluten-Free',
        300, 68, '3.2', '6.4', '3.0', '0.5', '4.2', 390, 'Chilled spiced whisk', 'None', 3,
    ),
}


class Command(BaseCommand):
    help = 'Seed Phase 2 FoodDNA, FoodRescue listings, and Time2Eat slots.'

    @transaction.atomic
    def handle(self, *args, **options):
        # 1. Seed FoodDNA for all dishes
        dna_count = 0
        for dish_name, row in FOOD_DNA_DATA.items():
            item = MenuItem.objects.filter(name=dish_name).first()
            if not item:
                continue
            (ing, allergens, tags, grams, kcal, prot, carbs, fat, fiber, sugar, sodium, method, oil, shelf) = row
            FoodDNA.objects.update_or_create(
                menu_item=item,
                defaults={
                    'ingredients': ing,
                    'allergens': allergens,
                    'dietary_tags': tags,
                    'portion_weight_grams': grams,
                    'calories_kcal': kcal,
                    'protein_g': Decimal(prot),
                    'carbs_g': Decimal(carbs),
                    'fat_g': Decimal(fat),
                    'fiber_g': Decimal(fiber),
                    'sugar_g': Decimal(sugar),
                    'sodium_mg': sodium,
                    'cooking_method': method,
                    'oil_type': oil,
                    'shelf_life_hours': shelf,
                    'preparation_notes': 'No artificial colors or preservatives used.',
                },
            )
            dna_count += 1

        # 2. Seed Time2Eat Slots
        slots_data = [
            ('12:00 PM – 12:30 PM', time(12, 0), time(12, 30), TimeSlot.SlotType.BOTH, 15, 30, 1),
            ('12:30 PM – 1:00 PM', time(12, 30), time(13, 0), TimeSlot.SlotType.BOTH, 20, 30, 2),
            ('1:30 PM – 2:00 PM', time(13, 30), time(14, 0), TimeSlot.SlotType.BOTH, 15, 30, 3),
            ('5:00 PM – 5:30 PM', time(17, 0), time(17, 30), TimeSlot.SlotType.PICKUP, 12, 30, 4),
            ('7:00 PM – 7:30 PM', time(19, 0), time(19, 30), TimeSlot.SlotType.BOTH, 20, 45, 5),
            ('8:00 PM – 8:30 PM', time(20, 0), time(20, 30), TimeSlot.SlotType.BOTH, 25, 45, 6),
            ('9:00 PM – 9:30 PM', time(21, 0), time(21, 30), TimeSlot.SlotType.DELIVERY, 15, 45, 7),
            ('10:00 PM – 10:30 PM', time(22, 0), time(22, 30), TimeSlot.SlotType.BOTH, 10, 45, 8),
        ]
        for label, st, et, stype, max_o, lead, order in slots_data:
            TimeSlot.objects.update_or_create(
                label=label,
                defaults={
                    'start_time': st,
                    'end_time': et,
                    'slot_type': stype,
                    'max_orders': max_o,
                    'lead_time_minutes': lead,
                    'display_order': order,
                    'is_active': True,
                },
            )

        # 3. Seed 5 Active FoodRescue Listings
        staff = User.objects.filter(role=User.Role.STAFF).first() or User.objects.filter(is_superuser=True).first()
        now = timezone.now()
        rescue_defs = [
            ('Subz Royal Dum Biryani', Decimal('149.00'), 8, 5, 3),
            ('Smoked Paneer Tikka', Decimal('139.00'), 6, 4, 2),
            ('Dal Makhani Overnight', Decimal('129.00'), 10, 7, 5),
            ('Mysore Masala Dosa', Decimal('89.00'), 6, 3, 2),
            ('Warm Gulab Jamun', Decimal('69.00'), 12, 9, 6),
        ]
        rescue_count = 0
        for dish_name, r_price, init_q, avail_q, hrs in rescue_defs:
            item = MenuItem.objects.filter(name=dish_name).first()
            if not item:
                continue
            existing = FoodRescueListing.objects.filter(menu_item=item, status=FoodRescueListing.Status.ACTIVE).first()
            if existing:
                # Refresh deadline if it expired during testing
                if existing.is_expired:
                    existing.collection_deadline = now + timedelta(hours=hrs)
                    existing.save(update_fields=['collection_deadline', 'updated_at'])
                continue
            FoodRescueListing.objects.create(
                menu_item=item,
                original_price=item.price,
                rescue_price=r_price,
                initial_quantity=init_q,
                quantity_available=avail_q,
                prepared_at=now - timedelta(minutes=30),
                collection_deadline=now + timedelta(hours=hrs),
                safety_note='Freshly prepared batch held safely at kitchen standards. Enjoy warm before collection deadline!',
                status=FoodRescueListing.Status.ACTIVE,
                created_by=staff,
            )
            rescue_count += 1

        self.stdout.write(self.style.SUCCESS(
            f'Phase 2 seed complete: {dna_count} FoodDNA profiles, {len(slots_data)} Time2Eat slots, {rescue_count} new FoodRescue deals.'
        ))
