import pytest

from accounts.models import User


@pytest.mark.django_db
def test_recommendations_api_endpoint(client):
    u = User.objects.create_user(username="api_rec", email="api_rec@basketiq.local", password="StrongPassword!2026")
    client.force_login(u)
    resp = client.get("/api/v1/recommendations/")
    assert resp.status_code == 200
    assert "results" in resp.json()
