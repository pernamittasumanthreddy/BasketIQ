from django.test import TestCase
from django.urls import reverse

from accounts.models import User


class SegmentationAppTests(TestCase):
    def test_segmentation_page_and_export(self):
        user = User.objects.create_user(username="seg_u", email="seg@basketiq.local", password="StrongPassword!2026")
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("customer_segmentation:index")).status_code, 200)
        self.assertEqual(self.client.get(reverse("customer_segmentation:export_csv")).status_code, 200)
