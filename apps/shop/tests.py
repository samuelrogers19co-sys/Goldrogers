from tempfile import TemporaryDirectory

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse
from .models import Category, Product


class CartTests(TestCase):
    def setUp(self):
        category = Category.objects.create(name="Phones", slug="phones")
        self.product = Product.objects.create(category=category, name="DEMO Phone", slug="demo-phone", price="45000", stock=3)

    def test_add_updates_cart_count(self):
        response = self.client.post(reverse("cart:add", args=[self.product.id]), {"quantity": 2}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["count"], 2)


class DigitalListingTests(TestCase):
    def setUp(self):
        self.category = Category.objects.create(name="Templates", slug="test-templates")

    def test_seeded_digital_categories_include_descriptions(self):
        expected = {
            "software-apps",
            "templates",
            "dashboards",
            "design-assets",
            "themes-plugins",
            "ebooks",
            "ai-tools",
        }
        seeded = Category.objects.filter(slug__in=expected)

        self.assertEqual(seeded.count(), 7)
        self.assertTrue(all(category.description for category in seeded))
        response = self.client.get(reverse("shop:category", args=["software-apps"]))
        self.assertContains(response, "Explore software and apps")

    def test_digital_product_card_is_not_labelled_as_a_gadget(self):
        Product.objects.create(
            category=self.category,
            name="Titanic Dataset",
            slug="titanic-dataset",
            listing_type="digital_free",
            price="0",
            active=True,
        )

        response = self.client.get(reverse("shop:list"))

        self.assertContains(response, "Titanic Dataset")
        self.assertContains(response, "Free download")
        self.assertNotContains(response, "Gadget")

    def test_physical_product_card_is_labelled_as_a_gadget(self):
        Product.objects.create(
            category=self.category,
            name="Sample Phone",
            slug="sample-phone",
            listing_type="physical",
            price="1000",
            active=True,
        )

        response = self.client.get(reverse("shop:list"))

        self.assertContains(response, "Sample Phone")
        self.assertContains(response, "Gadget")

    def test_product_admin_exposes_digital_listing_fields(self):
        admin_user = get_user_model().objects.create_superuser(
            username="store-owner",
            email="owner@example.test",
            password="test-password",
        )
        self.client.force_login(admin_user)

        response = self.client.get(reverse("admin:shop_product_add"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="listing_type"')
        self.assertContains(response, 'name="digital_file"')
        self.assertContains(response, 'name="platforms"')

    def test_free_digital_listing_requires_zero_price(self):
        product = Product(
            category=self.category,
            name="Budget Tracker",
            slug="budget-tracker",
            listing_type="digital_free",
            price="100",
            active=False,
            license_type="free",
        )
        with self.assertRaises(ValidationError) as raised:
            product.full_clean()
        self.assertIn("price", raised.exception.message_dict)

    def test_demo_video_embed_only_accepts_supported_youtube_urls(self):
        product = Product(
            category=self.category,
            name="Budget Tracker",
            slug="budget-tracker",
            demo_video_url="https://youtu.be/dQw4w9WgXcQ",
        )
        self.assertEqual(
            product.demo_video_embed_url,
            "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ",
        )
        product.demo_video_url = "https://example.com/embed/dQw4w9WgXcQ"
        self.assertEqual(product.demo_video_embed_url, "")

    def test_digital_product_page_shows_metadata_without_exposing_file_url(self):
        storages = {
            **settings.STORAGES,
            "digital_products": {
                "BACKEND": "django.core.files.storage.FileSystemStorage",
                "OPTIONS": {"location": "", "base_url": None},
            },
        }
        with TemporaryDirectory() as upload_dir:
            storages["digital_products"]["OPTIONS"]["location"] = upload_dir
            with override_settings(STORAGES=storages):
                product = Product.objects.create(
                    category=self.category,
                    name="Small Business Budget Tracker",
                    slug="small-business-budget-tracker",
                    listing_type="digital_paid",
                    price="1200",
                    license_type="personal",
                    platforms=["excel"],
                    file_formats=".xlsx",
                    compatibility="Microsoft Excel",
                    version="1.0",
                    file_size="1 MB",
                    what_is_included="Budget workbook and summary dashboard.",
                    demo_video_url="https://youtu.be/dQw4w9WgXcQ",
                    digital_file=SimpleUploadedFile("budget.xlsx", b"private test file"),
                )
                response = self.client.get(product.get_absolute_url())

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Budget workbook and summary dashboard.")
        self.assertContains(response, "Microsoft Excel")
        self.assertContains(response, "https://www.youtube-nocookie.com/embed/dQw4w9WgXcQ")
        self.assertNotContains(response, "digital-products/budget.xlsx")
        self.assertNotContains(response, "autoplay")
        self.assertIn("https://www.youtube-nocookie.com", response["Content-Security-Policy"])

    def test_affiliate_listing_uses_partner_label_disclosure_and_external_target(self):
        product = Product.objects.create(
            category=self.category,
            name="Partner Software",
            slug="partner-software",
            listing_type="affiliate_item",
            source="partner",
            external_url="https://partner.example/item",
            button_text="Buy on Partner",
            active=True,
        )
        response = self.client.get(product.get_absolute_url())

        self.assertContains(response, "Partner Link")
        self.assertContains(response, "We may earn a commission if you buy through this link.")
        self.assertContains(response, 'rel="sponsored nofollow noopener"')
        self.assertEqual(
            self.client.post(reverse("cart:add", args=[product.id])).status_code,
            404,
        )

    def test_partner_listing_rejects_non_https_destinations_and_promo_badges(self):
        product = Product(
            category=self.category,
            name="Partner Software",
            slug="partner-software",
            listing_type="affiliate_item",
            source="partner",
            external_url="http://partner.example/item",
            button_text="Buy on Partner",
            promotion_badge="new",
            active=False,
        )

        with self.assertRaises(ValidationError) as raised:
            product.full_clean()

        self.assertIn("external_url", raised.exception.message_dict)
        self.assertIn("promotion_badge", raised.exception.message_dict)


# Create your tests here.
