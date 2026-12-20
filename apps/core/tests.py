from django.test import TestCase
from django.urls import reverse


class PageTests(TestCase):
    def test_home_status(self):
        self.assertEqual(self.client.get(reverse("core:home")).status_code, 200)

    def test_shop_status(self):
        self.assertEqual(self.client.get(reverse("shop:list")).status_code, 200)

    def test_contact_status(self):
        self.assertEqual(self.client.get(reverse("core:contact")).status_code, 200)

# Create your tests here.
