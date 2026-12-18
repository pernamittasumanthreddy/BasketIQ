import pytest

from core.models import Store
from core.services import ensure_default_settings, get_setting_value


@pytest.mark.django_db
def test_store_and_default_settings():
    store = Store.objects.create(code="STR-99", name="Test Flagship", city="Chicago", region="Midwest")
    assert "STR-99" in str(store)
    ensure_default_settings()
    assert isinstance(get_setting_value("apriori_default_min_support"), float)
    assert isinstance(get_setting_value("kmeans_default_clusters"), int)
    assert get_setting_value("nonexistent_key", "fallback") == "fallback"
