from django.test import TestCase
from django.urls import reverse

from core.context_processors import SIDEBAR_NAV_ITEMS


class CoreAppTests(TestCase):
    def test_sidebar_has_eleven_sections(self):
        self.assertEqual(len(SIDEBAR_NAV_ITEMS), 11)

    def test_health_endpoint_ok(self):
        resp = self.client.get(reverse("core:health"))
        self.assertEqual(resp.status_code, 200)
