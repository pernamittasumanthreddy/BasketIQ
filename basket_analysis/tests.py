from django.test import TestCase
from django.urls import reverse

from accounts.models import User


class BasketAnalysisAppTests(TestCase):
    def test_basket_pages_render_without_runs(self):
        user = User.objects.create_user(username="ba_u", email="ba@basketiq.local", password="StrongPassword!2026")
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("basket_analysis:index")).status_code, 200)
        rel = self.client.get(reverse("basket_analysis:relationships") + "?format=json")
        self.assertEqual(rel.status_code, 200)
        self.assertEqual(rel.json()["nodes"], [])
