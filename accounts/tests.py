from django.test import TestCase
from django.urls import reverse


class AccountsPagesTests(TestCase):
    def test_login_and_register_pages_render(self):
        self.assertEqual(self.client.get(reverse("accounts:login")).status_code, 200)
        self.assertEqual(self.client.get(reverse("accounts:register")).status_code, 200)
        self.assertEqual(self.client.get(reverse("accounts:password_reset")).status_code, 200)
