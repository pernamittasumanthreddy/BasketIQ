"""Django application configuration for basket_analysis."""

from django.apps import AppConfig


class BasketAnalysisConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "basket_analysis"
    verbose_name = "Apriori & Product Relationships"
