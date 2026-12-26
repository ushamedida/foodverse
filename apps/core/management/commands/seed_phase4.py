"""
Seed Phase 4 Restaurant Experience data (idempotent):
  - 8 DiningTables with unique Scan2Dine QR tokens across 4 zones
  - 4 CelebrationBox packages (Birthday, Anniversary, Family, Romantic)
  - 1 sample TableBook reservation & 1 sample CelebrationBooking for demo customer

Usage:
    python manage.py seed_phase4
"""
from datetime import timedelta
from decimal import Decimal

from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.accounts.models import User
from apps.dining.models import CelebrationBooking, CelebrationPackage, DiningTable, TableReservation


class Command(BaseCommand):
    help = 'Seed Phase 4 Scan2Dine tables, TableBook sample, and CelebrationBox packages.'

    @transaction.atomic
    def handle(self, *args, **options):
        tables_data = [
            ('T1', 'Window Alcove', DiningTable.Zone.INDOOR, 2),
            ('T2', 'Center AC Two', DiningTable.Zone.INDOOR, 2),
            ('T3', 'AC Classic Four', DiningTable.Zone.INDOOR, 4),
            ('T4', 'Courtyard Lantern', DiningTable.Zone.COURTYARD, 4),
            ('T5', 'Garden Pergola', DiningTable.Zone.COURTYARD, 6),
            ('T6', 'Royal Family Booth', DiningTable.Zone.FAMILY, 6),
            ('T7', 'Grand Gathering', DiningTable.Zone.FAMILY, 8),
            ('T8', 'Chef Private Lounge', DiningTable.Zone.PRIVATE, 10),
        ]
        for num, label, zone, cap in tables_data:
            DiningTable.objects.update_or_create(
                table_number=num,
                defaults={'label': label, 'zone': zone, 'capacity': cap, 'is_active': True},
            )

        packages_data = [
            (
                'Golden Birthday Bash', 'golden-birthday-bash', CelebrationPackage.OccasionType.BIRTHDAY,
                'A joyful birthday setup with helium balloons, fairy lights, custom eggless cake, and a celebratory starter + main platter.',
                '2499.00', 8,
                'Arch balloon backdrop, fairy-light table runner, Happy Birthday neon sign & rose petals',
                '500g Custom Chocolate Truffle or Butterscotch Cake (Eggless option)',
                'Welcome mocktails, 2 tandoori starter platters, 2 signature curries, assorted naan & biryani bowl',
                1,
            ),
            (
                'Romantic Candlelight Duo', 'romantic-candlelight-duo', CelebrationPackage.OccasionType.DATE_NIGHT,
                'Intimate private courtyard or alcove seating illuminated by brass diyas, fresh roses, and a curated 4-course tasting menu.',
                '1999.00', 2,
                'Fresh rose-petal table setting, brass candles, warm string lights & keepsake polaroid card',
                'Mini Red Velvet Heart Cake',
                '2 Alphonso mocktails, chef starter tasting duo, 2 mains of choice, garlic naan & warm gulab jamun',
                2,
            ),
            (
                'Silver Anniversary Feast', 'silver-anniversary-feast', CelebrationPackage.OccasionType.ANNIVERSARY,
                'Celebrate lasting love with floral table styling, dedicated server attention, custom cake, and a grand Indian feast.',
                '3499.00', 6,
                'Floral centerpiece, golden fairy lights, custom framed greeting card & satin chair bows',
                '750g Fresh Fruit or Belgian Chocolate Anniversary Cake',
                'Welcome rose sherbet, royal starter platter, dum handi biryani, 3 curries, breads & dessert flight',
                3,
            ),
            (
                'Grand Family Milestone', 'grand-family-milestone', CelebrationPackage.OccasionType.FAMILY,
                'Designed for graduations, promotions, and family reunions in our spacious Family Booth or Private Lounge.',
                '4999.00', 12,
                'Festive banner, tabletop floral jars, warm ambient lighting & group photo corner',
                '1kg Custom Celebration Cake with personalized message',
                'Mocktail pitcher, 4 sharing starters, 2 family handi biryanis, 4 curries, bread basket & desserts',
                4,
            ),
        ]
        for name, slug, occ, desc, price, max_g, decor, cake, meal, order in packages_data:
            CelebrationPackage.objects.update_or_create(
                slug=slug,
                defaults={
                    'name': name,
                    'occasion_type': occ,
                    'description': desc,
                    'base_price': Decimal(price),
                    'max_guests': max_g,
                    'decorations_included': decor,
                    'cake_included': cake,
                    'meal_arrangement': meal,
                    'display_order': order,
                    'is_active': True,
                },
            )

        # Seed sample bookings for demo customer
        customer = User.objects.filter(username='ananya').first()
        t3 = DiningTable.objects.filter(table_number='T3').first()
        bday_pkg = CelebrationPackage.objects.filter(slug='golden-birthday-bash').first()
        tomorrow = timezone.localdate() + timedelta(days=1)

        if customer and t3 and not TableReservation.objects.exists():
            TableReservation.objects.create(
                user=customer, table=t3, reservation_date=tomorrow, time_slot='7:00 PM',
                guest_count=4, contact_name='Ananya Sharma', contact_phone=customer.phone,
                special_request='Prefer quiet corner near the window.', status=TableReservation.Status.CONFIRMED,
            )

        if customer and bday_pkg and not CelebrationBooking.objects.exists():
            CelebrationBooking.objects.create(
                user=customer, package=bday_pkg, event_date=tomorrow + timedelta(days=3),
                event_time='8:30 PM', guest_count=6, honoree_name='Riya',
                cake_message='Happy Birthday Riya!', decoration_notes='Warm gold & white balloons.',
                contact_name='Ananya Sharma', contact_phone=customer.phone,
                package_price_snapshot=bday_pkg.base_price, status=CelebrationBooking.Status.REQUESTED,
            )

        self.stdout.write(self.style.SUCCESS(
            f'Phase 4 seed complete: {len(tables_data)} DiningTables, {len(packages_data)} CelebrationBox packages!'
        ))
