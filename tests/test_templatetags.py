"""Unit tests for custom BasketIQ template filters."""

from core.templatetags.basketiq_extras import currency, get_item, pct


def test_basketiq_template_filters():
    assert pct(0.6842, 1) == "68.4%"
    assert pct(None) == "—"
    assert currency(1234.5) == "$1,234.50"
    assert currency(None) == "$0.00"
    assert get_item({"lift": 2.4}, "lift") == 2.4
    assert get_item({"lift": 2.4}, "missing") is None
