from django.core.management.base import BaseCommand
from apps.shop.models import Product


class Command(BaseCommand):
    def handle(self, *args, **options):
        count = Product.objects.filter(name__startswith="DEMO ").delete()[0]
        self.stdout.write(self.style.SUCCESS(f"Removed {count} DEMO records."))
