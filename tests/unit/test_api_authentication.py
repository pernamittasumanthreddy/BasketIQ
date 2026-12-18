import pytest


@pytest.mark.django_db
def test_api_endpoints_require_authentication(client):
    for path in [
        "/api/v1/dashboard/",
        "/api/v1/transactions/",
        "/api/v1/basket-rules/",
        "/api/v1/segments/",
        "/api/v1/predictions/",
        "/api/v1/recommendations/",
    ]:
        resp = client.get(path)
        assert resp.status_code in (401, 403)
