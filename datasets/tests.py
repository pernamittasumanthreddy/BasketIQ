from django.test import TestCase
from django.urls import reverse

from accounts.models import User


class DatasetsAccessTests(TestCase):
    def test_studio_requires_login_and_loads_for_analyst(self):
        self.assertEqual(self.client.get(reverse("datasets:studio")).status_code, 302)
        user = User.objects.create_user(username="ds_app_u", email="ds_app@basketiq.local", password="StrongPassword!2026")
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("datasets:studio")).status_code, 200)
