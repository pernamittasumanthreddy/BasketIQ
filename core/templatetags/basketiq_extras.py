"""Custom Django template filters for BasketIQ formatting."""

from django import template

register = template.Library()


@register.filter
def pct(value, decimals: int = 1) -> str:
    """Format a 0..1 ratio as a percentage string."""
    if value is None or value == "":
        return "—"
    try:
        return f"{float(value) * 100:.{int(decimals)}f}%"
    except (TypeError, ValueError):
        return "—"


@register.filter
def currency(value) -> str:
    """Format numeric value as USD currency."""
    if value is None or value == "":
        return "$0.00"
    try:
        return f"${float(value):,.2f}"
    except (TypeError, ValueError):
        return "$0.00"


@register.filter
def get_item(mapping, key):
    """Safely look up a dictionary key in templates."""
    if isinstance(mapping, dict):
        return mapping.get(key)
    return None
