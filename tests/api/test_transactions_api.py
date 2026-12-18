import pytest

from accounts.models import User


@pytest.mark.django_db
def test_transactions_api_list(client):
    u = User.objects.create_user(username="api_t", email="api_t@basketiq.local", password="StrongPassword!2026")
    client.force_login(u)
    resp = client.get("/api/v1/transactions/?search=TXN")
    assert resp.status_code == 200
    assert "results" in resp.json()
