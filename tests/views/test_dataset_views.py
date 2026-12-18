import pytest
from django.urls import reverse

from accounts.models import User


@pytest.mark.django_db
def test_dataset_studio_template_content(client):
    u = User.objects.create_user(username="v_ds", email="v_ds@basketiq.local", password="StrongPassword!2026")
    client.force_login(u)
    content = client.get(reverse("datasets:studio")).content
    assert b"Dataset Studio" in content
    assert b"SYNTHETIC DATA GENERATOR" in content
