"""Tests for health endpoint and error/permission status codes."""

import pytest
from django.urls import reverse

from accounts.models import User


def test_health_endpoint(client):
    resp = client.get(reverse("core:health"))
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok", "service": "BasketIQ"}


@pytest.mark.django_db
def test_404_and_unauthenticated_redirects(client):
    missing = client.get("/nonexistent-basketiq-route/")
    assert missing.status_code == 404

    user = User.objects.create_user(username="err_analyst", email="err@basketiq.local", password="StrongPassword!2026")
    client.force_login(user)
    forbidden = client.post(reverse("administration:save_config"))
    assert forbidden.status_code == 403
