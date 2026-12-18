from django.test import TestCase
from django.urls import reverse

from accounts.models import User


class ProductsAppTests(TestCase):
    def test_product_performance_and_export(self):
        user = User.objects.create_user(username="prod_u", email="prod@basketiq.local", password="StrongPassword!2026")
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("products:performance")).status_code, 200)
        self.assertEqual(self.client.get(reverse("products:export_csv")).status_code, 200)
