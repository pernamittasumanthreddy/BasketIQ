import pytest

from dashboard.services import perform_global_search


@pytest.mark.django_db
def test_global_search_ignores_single_char_queries():
    res = perform_global_search("a")
    assert res == {"products": [], "transactions": [], "customers": [], "rules": []}
