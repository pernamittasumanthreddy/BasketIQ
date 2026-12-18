from django.test import TestCase
from django.urls import reverse

from accounts.models import User


class DashboardAppTests(TestCase):
    def test_dashboard_overview_html_and_json(self):
        user = User.objects.create_user(username="dash_u", email="dash@basketiq.local", password="StrongPassword!2026")
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("dashboard:overview")).status_code, 200)
        j = self.client.get(reverse("dashboard:overview") + "?format=json")
        self.assertEqual(j.status_code, 200)
        self.assertFalse(j.json()["has_data"])
