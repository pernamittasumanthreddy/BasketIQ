"""Django application configuration for datasets."""

from django.apps import AppConfig


class DatasetsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "datasets"
    verbose_name = "Dataset Studio & CSV Pipeline"
