import pytest

from accounts.models import User


@pytest.mark.django_db
def test_dashboard_api_with_filters(client):
    u = User.objects.create_user(username="api_d", email="api_d@basketiq.local", password="StrongPassword!2026")
    client.force_login(u)
    resp = client.get("/api/v1/dashboard/?date_from=2026-01-01&date_to=2026-12-31")
    assert resp.status_code == 200
    assert "kpis" in resp.json()
