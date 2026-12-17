"""Context processor providing the numbered BasketIQ sidebar navigation and notifications."""

from django.db.utils import OperationalError, ProgrammingError


SIDEBAR_NAV_ITEMS = [
    {"num": "01", "label": "Overview", "url_name": "dashboard:overview", "icon": "overview", "prefix": "/dashboard"},
    {"num": "02", "label": "Transactions", "url_name": "transactions:list", "icon": "transactions", "prefix": "/transactions"},
    {"num": "03", "label": "Dataset Studio", "url_name": "datasets:studio", "icon": "datasets", "prefix": "/datasets"},
    {"num": "04", "label": "Basket Intelligence", "url_name": "basket_analysis:index", "icon": "apriori", "prefix": "/basket-intelligence"},
    {"num": "05", "label": "Product Relationships", "url_name": "basket_analysis:relationships", "icon": "relationships", "prefix": "/product-relationships"},
    {"num": "06", "label": "Customer Segments", "url_name": "customer_segmentation:index", "icon": "segments", "prefix": "/customer-segments"},
    {"num": "07", "label": "Purchase Predictions", "url_name": "predictions:index", "icon": "predictions", "prefix": "/predictions"},
    {"num": "08", "label": "Product Performance", "url_name": "products:performance", "icon": "products", "prefix": "/products"},
    {"num": "09", "label": "Business Insights", "url_name": "recommendations:index", "icon": "insights", "prefix": "/business-insights"},
    {"num": "10", "label": "Reports", "url_name": "reports:index", "icon": "reports", "prefix": "/reports"},
    {"num": "11", "label": "Settings", "url_name": "administration:index", "icon": "settings", "prefix": "/settings"},
]


def navigation_context(request):
    """Inject sidebar links and recent system notifications safely."""
    path = request.path or "/"
    nav_items = []
    for item in SIDEBAR_NAV_ITEMS:
        is_active = path.startswith(item["prefix"])
        nav_items.append({**item, "is_active": is_active})

    notifications = []
    unread_count = 0
    if getattr(request, "user", None) and request.user.is_authenticated:
        try:
            from core.models import ActivityLog
            logs = list(ActivityLog.objects.select_related("user").all()[:6])
            notifications = logs
            unread_count = ActivityLog.objects.filter(severity__in=["warning", "error"]).count()
        except (OperationalError, ProgrammingError):
            pass

    return {
        "sidebar_nav_items": nav_items,
        "header_notifications": notifications,
        "header_alert_count": unread_count,
    }
