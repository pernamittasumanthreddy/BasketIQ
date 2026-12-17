"""Root URL routing for BasketIQ."""

from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("django-admin/", admin.site.urls),
    path("api/v1/", include("basketiq.api_urls")),
    path("", include("core.urls")),
    path("accounts/", include("accounts.urls")),
    path("dashboard/", include("dashboard.urls")),
    path("transactions/", include("transactions.urls")),
    path("datasets/", include("datasets.urls")),
    path("", include("basket_analysis.urls")),
    path("customer-segments/", include("customer_segmentation.urls")),
    path("predictions/", include("predictions.urls")),
    path("products/", include("products.urls")),
    path("business-insights/", include("recommendations.urls")),
    path("reports/", include("reports.urls")),
    path("settings/", include("administration.urls")),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
