import pytest
from django.urls import reverse

from accounts.models import User


@pytest.mark.django_db
def test_segmentation_template_content(client):
    u = User.objects.create_user(username="v_seg", email="v_seg@basketiq.local", password="StrongPassword!2026")
    client.force_login(u)
    assert b"Customer Segmentation" in client.get(reverse("customer_segmentation:index")).content
