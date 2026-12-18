import pytest

from accounts.models import User


@pytest.mark.django_db
def test_segments_api_endpoint(client):
    u = User.objects.create_user(username="api_s", email="api_s@basketiq.local", password="StrongPassword!2026")
    client.force_login(u)
    resp = client.get("/api/v1/segments/")
    assert resp.status_code == 200
    assert "results" in resp.json()
