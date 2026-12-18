import pytest

from accounts.models import User


@pytest.mark.django_db
def test_products_api_endpoints(client):
    u = User.objects.create_user(username="api_p", email="api_p@basketiq.local", password="StrongPassword!2026")
    client.force_login(u)
    assert client.get("/api/v1/products/").status_code == 200
    perf = client.get("/api/v1/products/performance/")
    assert perf.status_code == 200
    assert "products" in perf.json()
