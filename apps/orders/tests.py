import re
from datetime import timedelta
from tempfile import TemporaryDirectory

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core import mail
from django.core.cache import cache
from django.test import RequestFactory, TestCase, override_settings
from django.urls import reverse

from apps.shop.models import Category, Product

from .digital import build_download_url, reject_order_payment, verify_and_release_paid_order
from .models import DeliveryArea, DownloadGrant, Order


class PhoneValidationTests(TestCase):
    def test_accepts_kenyan_phone_formats(self):
        pattern = r"^(?:\+254|254|0)(?:1|7)\d{8}$"
        for phone in ("0708207599", "0108207599", "+254708207599", "254708207599"):
            self.assertIsNotNone(re.match(pattern, phone))

    def test_rejects_invalid_phone(self):
        pattern = r"^(?:\+254|254|0)(?:1|7)\d{8}$"
        self.assertIsNone(re.match(pattern, "12345"))


class DigitalOrderTests(TestCase):
    def setUp(self):
        cache.clear()
        self.storage_dir = TemporaryDirectory()
        self.addCleanup(self.storage_dir.cleanup)
        storages = {
            **settings.STORAGES,
            "digital_products": {
                "BACKEND": "django.core.files.storage.FileSystemStorage",
                "OPTIONS": {"location": self.storage_dir.name, "base_url": None},
            },
        }
        settings_override = override_settings(
            STORAGES=storages,
            DIGITAL_PAYMENT_INSTRUCTIONS="Send the order total to M-Pesa Till [MERCHANT TILL].",
            DIGITAL_PAYMENT_REVIEW_HOURS=2,
            DIGITAL_DOWNLOAD_LINK_DAYS=7,
            DIGITAL_DOWNLOAD_MAX_DOWNLOADS=5,
            EMAIL_BACKEND="django.core.mail.backends.locmem.EmailBackend",
            OWNER_EMAIL="owner@example.test",
        )
        settings_override.enable()
        self.addCleanup(settings_override.disable)
        self.category = Category.objects.create(name="Templates", slug="digital-test-templates")

    def _create_digital_product(self, listing_type="digital_paid"):
        price = "1200" if listing_type == "digital_paid" else "0"
        return Product.objects.create(
            category=self.category,
            name="Budget Tracker",
            slug=f"budget-tracker-{listing_type}",
            listing_type=listing_type,
            price=price,
            license_type="personal" if listing_type == "digital_paid" else "free",
            digital_file=SimpleUploadedFile("budget.xlsx", b"private budget tracker"),
        )

    def _put_product_in_cart(self, product):
        session = self.client.session
        session["cart"] = {str(product.pk): 1}
        session.save()

    def _checkout_data(self, **overrides):
        data = {
            "full_name": "Guest Customer",
            "phone": "",
            "email": "customer@example.test",
            "payment_reference": "MPESA-TEST-001",
        }
        data.update(overrides)
        return data

    def test_paid_digital_checkout_waits_for_staff_verification_before_download(self):
        product = self._create_digital_product()
        self._put_product_in_cart(product)

        response = self.client.post(reverse("orders:checkout"), self._checkout_data())

        self.assertRedirects(response, reverse("orders:success"))
        order = Order.objects.get()
        self.assertEqual(order.payment_status, "pending")
        review_window = order.payment_review_due_at - order.created_at
        self.assertGreater(review_window, timedelta(hours=1, minutes=59))
        self.assertLessEqual(review_window, timedelta(hours=2))
        item = order.items.get()
        self.assertEqual(item.product, product)
        self.assertEqual(item.digital_file_name, product.digital_file.name)
        self.assertFalse(DownloadGrant.objects.exists())
        self.assertIn("not yet verified", mail.outbox[1].body)

        staff_user = get_user_model().objects.create_superuser(
            username="payment-reviewer",
            email="reviewer@example.test",
            password="test-password",
        )
        self.assertEqual(
            self.client.get(reverse("orders:download", args=["unreleased-token"])).status_code,
            404,
        )
        count = verify_and_release_paid_order(
            order.pk,
            staff_user,
            lambda token: f"https://testserver{reverse('orders:download', args=[token])}",
        )

        self.assertEqual(count, 1)
        order.refresh_from_db()
        grant = DownloadGrant.objects.get(order_item=item)
        self.assertEqual(order.payment_status, "verified")
        self.assertEqual(order.payment_verified_by, staff_user)
        link_lifetime = grant.expires_at - grant.created_at
        self.assertGreater(link_lifetime, timedelta(days=6, hours=23))
        self.assertLessEqual(link_lifetime, timedelta(days=7))
        self.assertNotIn(grant.token_hash, mail.outbox[-1].body)
        token = re.search(r"/checkout/download/([^/\s]+)", mail.outbox[-1].body).group(1)
        for _ in range(5):
            download = self.client.get(reverse("orders:download", args=[token]))
            self.assertEqual(download.status_code, 200)
            self.assertEqual(b"".join(download.streaming_content), b"private budget tracker")
        self.assertEqual(
            self.client.get(reverse("orders:download", args=[token])).status_code,
            410,
        )
        grant.refresh_from_db()
        self.assertEqual(grant.download_count, 5)

    def test_free_digital_checkout_sends_a_limited_link_without_delivery_details(self):
        product = self._create_digital_product("digital_free")
        self._put_product_in_cart(product)

        response = self.client.post(
            reverse("orders:checkout"),
            self._checkout_data(payment_reference=""),
        )

        self.assertRedirects(response, reverse("orders:success"))
        order = Order.objects.get()
        self.assertEqual(order.payment_status, "not_required")
        self.assertIsNone(order.delivery_area)
        self.assertEqual(DownloadGrant.objects.count(), 1)
        token = re.search(r"/checkout/download/([^/\s]+)", mail.outbox[-1].body).group(1)
        download = self.client.get(reverse("orders:download", args=[token]))
        self.assertEqual(download.status_code, 200)
        self.assertEqual(b"".join(download.streaming_content), b"private budget tracker")

    def test_paid_digital_checkout_is_disabled_without_payment_instructions(self):
        product = self._create_digital_product()
        self._put_product_in_cart(product)
        with override_settings(DIGITAL_PAYMENT_INSTRUCTIONS=""):
            response = self.client.get(reverse("orders:checkout"))

        self.assertContains(response, "Digital checkout is temporarily unavailable")
        self.assertContains(response, "disabled")
        self.assertEqual(Order.objects.count(), 0)

    def test_production_download_links_use_https_even_behind_an_http_proxy(self):
        request = RequestFactory().get("/", HTTP_HOST="testserver")
        with override_settings(DEBUG=False):
            url = build_download_url(request, "opaque-token")

        self.assertEqual(
            url,
            "https://testserver/checkout/download/opaque-token/",
        )

    def test_digital_order_without_private_file_is_blocked_before_creation(self):
        product = Product.objects.create(
            category=self.category,
            name="Unattached digital product",
            slug="unattached-digital-product",
            listing_type="digital_paid",
            price="500",
        )
        self._put_product_in_cart(product)

        response = self.client.get(reverse("orders:checkout"))

        self.assertContains(response, "A download for this digital product is unavailable")
        self.assertContains(response, "disabled")
        self.assertEqual(Order.objects.count(), 0)

    def test_duplicate_payment_reference_cannot_be_submitted_twice(self):
        product = self._create_digital_product()
        self._put_product_in_cart(product)
        self.client.post(reverse("orders:checkout"), self._checkout_data())

        self._put_product_in_cart(product)
        response = self.client.post(reverse("orders:checkout"), self._checkout_data())

        self.assertContains(response, "already been submitted")
        self.assertEqual(Order.objects.count(), 1)

    def test_expired_download_link_is_denied(self):
        product = self._create_digital_product("digital_free")
        self._put_product_in_cart(product)
        self.client.post(
            reverse("orders:checkout"),
            self._checkout_data(payment_reference=""),
        )
        grant = DownloadGrant.objects.get()
        token = re.search(r"/checkout/download/([^/\s]+)", mail.outbox[-1].body).group(1)
        grant.expires_at = grant.created_at - timedelta(seconds=1)
        grant.save(update_fields=("expires_at",))

        response = self.client.get(reverse("orders:download", args=[token]))

        self.assertEqual(response.status_code, 410)

    def test_staff_can_reject_payment_and_customer_is_not_given_a_grant(self):
        product = self._create_digital_product()
        self._put_product_in_cart(product)
        self.client.post(reverse("orders:checkout"), self._checkout_data())
        order = Order.objects.get()
        order.payment_review_notes = "The M-Pesa reference does not match the statement."
        order.save(update_fields=("payment_review_notes",))

        reject_order_payment(order.pk)

        order.refresh_from_db()
        self.assertEqual(order.payment_status, "rejected")
        self.assertFalse(DownloadGrant.objects.exists())
        self.assertIn("does not match the statement", mail.outbox[-1].body)

    def test_orders_admin_verification_action_releases_the_paid_download(self):
        product = self._create_digital_product()
        self._put_product_in_cart(product)
        self.client.post(reverse("orders:checkout"), self._checkout_data())
        order = Order.objects.get()
        admin_user = get_user_model().objects.create_superuser(
            username="digital-admin",
            email="admin@example.test",
            password="test-password",
        )
        self.client.force_login(admin_user)

        response = self.client.post(
            reverse("admin:orders_order_changelist"),
            {"action": "verify_digital_payment", "_selected_action": [order.pk]},
        )

        self.assertRedirects(response, reverse("admin:orders_order_changelist"))
        order.refresh_from_db()
        self.assertEqual(order.payment_status, "verified")
        self.assertTrue(DownloadGrant.objects.filter(order_item__order=order).exists())
        self.assertIn("https://testserver/checkout/download/", mail.outbox[-1].body)

    def test_physical_checkout_still_requires_delivery_and_payment_confirmation(self):
        product = Product.objects.create(
            category=self.category,
            name="Phone",
            slug="physical-phone",
            price="45000",
        )
        area = DeliveryArea.objects.create(name="Pickup in Kakuma")
        self._put_product_in_cart(product)
        data = {
            "full_name": "Local Customer",
            "phone": "0708207599",
            "delivery_area": area.pk,
            "payment_confirmed": "on",
        }

        response = self.client.post(reverse("orders:checkout"), data)

        self.assertRedirects(response, reverse("orders:success"))
        order = Order.objects.get()
        self.assertEqual(order.payment_status, "not_required")
        self.assertEqual(order.delivery_area, area)

# Create your tests here.
