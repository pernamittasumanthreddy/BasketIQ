import pytest

from dashboard.services import compute_dashboard_metrics


@pytest.mark.django_db
def test_dashboard_empty_state_returns_zeroed_kpis():
    res = compute_dashboard_metrics()
    assert res["has_data"] is False
    assert res["kpis"]["total_transactions"] == 0
    assert res["kpis"]["avg_basket_value"] == 0.0
