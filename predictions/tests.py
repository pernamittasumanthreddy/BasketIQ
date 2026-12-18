from django.test import TestCase
from django.urls import reverse

from accounts.models import User


class PredictionsAppTests(TestCase):
    def test_predictions_page_and_export(self):
        user = User.objects.create_user(username="pred_u", email="pred@basketiq.local", password="StrongPassword!2026")
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("predictions:index")).status_code, 200)
        self.assertEqual(self.client.get(reverse("predictions:export_csv")).status_code, 200)
