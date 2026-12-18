from django.test import TestCase
from django.urls import reverse

from accounts.models import User


class RecommendationsAppTests(TestCase):
    def test_recommendations_index_and_filter(self):
        user = User.objects.create_user(username="rec_u", email="rec@basketiq.local", password="StrongPassword!2026")
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("recommendations:index")).status_code, 200)
        self.assertEqual(self.client.get(reverse("recommendations:index") + "?type=bundle_promotion").status_code, 200)
