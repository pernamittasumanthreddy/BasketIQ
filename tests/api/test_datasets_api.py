import pytest

from accounts.models import User


@pytest.mark.django_db
def test_datasets_api_endpoint(client):
    u = User.objects.create_user(username="api_ds", email="api_ds@basketiq.local", password="StrongPassword!2026")
    client.force_login(u)
    resp = client.get("/api/v1/datasets/")
    assert resp.status_code == 200
    assert "results" in resp.json()
