from django.core.management.base import BaseCommand
from django.core.files.base import ContentFile
from PIL import Image, ImageDraw
from io import BytesIO
from apps.shop.models import Category, Product
from apps.services.models import Service
from apps.orders.models import DeliveryArea
from apps.core.models import LegalPage


class Command(BaseCommand):
    help = "Create clearly flagged demo content"

    def handle(self, *args, **options):
        for index, name in enumerate(["Pickup in Kakuma", "Kakuma Town", "Kalobeyei", "Lodwar", "Other"]):
            DeliveryArea.objects.get_or_create(name=name, defaults={"sort_order": index})
        LegalPage.objects.update_or_create(slug="privacy-policy", defaults={"title": "Privacy Policy", "content": "Gold Rogers collects the contact and order information you submit to confirm availability, delivery and payment. We process personal data in line with the Kenya Data Protection Act 2019 for customer service, order fulfilment and fraud prevention. We do not collect online payment details. Payment is Lipa na M-Pesa on delivery or pickup after stock and delivery fees are confirmed."})
        LegalPage.objects.update_or_create(slug="terms-and-conditions", defaults={"title": "Terms & Conditions", "content": "An order is a request until Gold Rogers confirms stock and delivery fees on WhatsApp. Payment is Lipa na M-Pesa on delivery or pickup; no online payment is accepted. Delivery fees are confirmed before payment. Pickup is available in Kakuma."})
        categories_data = ["Smartphones", "Laptops", "Accessories", "Smart Watches", "Networking"]
        categories = []
        for index, name in enumerate(categories_data):
            category, _ = Category.objects.get_or_create(name=name, defaults={"slug": name.lower().replace(" ", "-"), "order": index})
            categories.append(category)
        service_data = [
            ("Web Design", "Modern, responsive websites for local organisations."),
            ("Branding", "Professional logos, graphics and brand identity."),
        ]
        for index, (title, description) in enumerate(service_data):
            Service.objects.get_or_create(title=title, defaults={"slug": title.lower().replace(" ", "-"), "short_description": description, "order": index})
        for index, category in enumerate(categories):
            for number in range(2):
                name = f"DEMO {category.name} {number + 1}"
                product, created = Product.objects.get_or_create(name=name, defaults={"slug": f"demo-{category.slug}-{number + 1}", "category": category, "short_spec": "Demo specification — replace before launch", "price": 45000 + index * 5000 + number * 2500, "old_price": 50000 + index * 5000 + number * 2500, "stock": 5, "in_stock": True, "featured": index == 0})
                if created:
                    image = Image.new("RGB", (600, 600), (8, 20, 40))
                    draw = ImageDraw.Draw(image)
                    draw.ellipse((180, 180, 420, 420), fill=(242, 185, 31))
                    draw.text((235, 278), "DEMO", fill=(8, 20, 40))
                    buffer = BytesIO()
                    image.save(buffer, "JPEG")
                    product.image.save(f"{product.slug}.jpg", ContentFile(buffer.getvalue()), save=True)
        self.stdout.write(self.style.SUCCESS("Demo categories, services and DEMO products created."))
