from django.test import TestCase
from django.urls import reverse

from accounts.models import User


class AdministrationAppTests(TestCase):
    def test_analyst_sees_workspace_preferences_only(self):
        analyst = User.objects.create_user(username="adm_an", email="adm_an@basketiq.local", password="StrongPassword!2026")
        self.client.force_login(analyst)
        resp = self.client.get(reverse("administration:index"))
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Analyst Workspace Preferences")
