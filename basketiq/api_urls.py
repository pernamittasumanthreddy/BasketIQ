"""API v1 router for BasketIQ DRF endpoints."""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from core.api import (
    AssociationRuleViewSet,
    BusinessRecommendationViewSet,
    CustomerSegmentViewSet,
    DatasetViewSet,
    PredictionViewSet,
    ProductViewSet,
    TransactionViewSet,
    dashboard_metrics_api,
    product_performance_api,
)

router = DefaultRouter()
router.register("transactions", TransactionViewSet, basename="api-transactions")
router.register("basket-rules", AssociationRuleViewSet, basename="api-basket-rules")
router.register("segments", CustomerSegmentViewSet, basename="api-segments")
router.register("predictions", PredictionViewSet, basename="api-predictions")
router.register("recommendations", BusinessRecommendationViewSet, basename="api-recommendations")
router.register("datasets", DatasetViewSet, basename="api-datasets")
router.register("products", ProductViewSet, basename="api-products")

urlpatterns = [
    path("dashboard/", dashboard_metrics_api, name="api-dashboard"),
    path("products/performance/", product_performance_api, name="api-product-performance"),
    path("", include(router.urls)),
]
