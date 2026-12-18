from django.test import TestCase
from django.urls import reverse

from accounts.models import User


class ReportsAppTests(TestCase):
    def test_reports_index_loads(self):
        user = User.objects.create_user(username="rep_u", email="rep@basketiq.local", password="StrongPassword!2026")
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("reports:index")).status_code, 200)
