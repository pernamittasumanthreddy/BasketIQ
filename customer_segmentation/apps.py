"""Django application configuration for customer_segmentation."""

from django.apps import AppConfig


class CustomerSegmentationConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "customer_segmentation"
    verbose_name = "K-Means RFM Segmentation"
