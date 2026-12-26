"""
Convenience command to idempotently seed all 5 phases of FOODVERSE demo data.

Usage:
    python manage.py seed_all
"""
from django.core.management import call_command
from django.core.management.base import BaseCommand


class Command(BaseCommand):
    help = 'Run all FOODVERSE seed commands (Phases 1 through 5) in order.'

    def handle(self, *args, **options):
        for cmd in ('seed_foodverse', 'seed_phase2', 'seed_phase3', 'seed_phase4', 'seed_phase5'):
            self.stdout.write(self.style.NOTICE(f'→ Running {cmd}...'))
            call_command(cmd)
        self.stdout.write(self.style.SUCCESS('All FOODVERSE Phases 1–5 seed data is ready!'))
