"""Predictive analytics models for ML model versioning and customer predictions."""

from django.db import models


class MLModelVersion(models.Model):
    """Versioned trained scikit-learn model with temporal cutoff and evaluation metrics."""

    class ModelType(models.TextChoices):
        REPEAT_PURCHASE = "repeat_purchase", "Repeat Purchase Probability"
        PURCHASE_FREQUENCY = "purchase_frequency", "Purchase Frequency Estimator"
        NEXT_CATEGORY = "next_category", "Likely Product Category"
        DECLINING_ACTIVITY = "declining_activity", "Decreasing Purchase Activity"

    model_name = models.CharField(max_length=40, choices=ModelType.choices, db_index=True)
    algorithm = models.CharField(max_length=80)
    version = models.CharField(max_length=40)
    analysis_run = models.ForeignKey(
        "core.AnalysisRun",
        on_delete=models.CASCADE,
        related_name="ml_models",
    )
    train_size = models.PositiveIntegerField(default=0)
    test_size = models.PositiveIntegerField(default=0)
    cutoff_date = models.DateField()
    metrics = models.JSONField(default=dict)
    feature_importance = models.JSONField(default=list)
    artifact_path = models.CharField(max_length=255, blank=True)
    is_active = models.BooleanField(default=True, db_index=True)
    limitations_note = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.get_model_name_display()} ({self.algorithm} {self.version})"


class Prediction(models.Model):
    """Customer-level probabilistic prediction outputs from active ML models."""

    class ActivityTrend(models.TextChoices):
        GROWING = "growing", "Growing Activity"
        STABLE = "stable", "Stable Activity"
        DECLINING = "declining", "Decreasing Activity"

    model_version = models.ForeignKey(
        MLModelVersion,
        on_delete=models.CASCADE,
        related_name="predictions",
    )
    customer = models.ForeignKey(
        "transactions.Customer",
        on_delete=models.CASCADE,
        related_name="predictions",
    )
    repeat_purchase_probability = models.FloatField(null=True, blank=True)
    predicted_frequency_30d = models.FloatField(null=True, blank=True)
    predicted_top_category = models.CharField(max_length=120, blank=True)
    category_probabilities = models.JSONField(default=dict, blank=True)
    declining_activity_probability = models.FloatField(null=True, blank=True)
    activity_trend = models.CharField(
        max_length=20,
        choices=ActivityTrend.choices,
        default=ActivityTrend.STABLE,
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-repeat_purchase_probability", "-created_at"]
        indexes = [
            models.Index(fields=["model_version", "-repeat_purchase_probability"]),
        ]

    def __str__(self) -> str:
        return f"Prediction<{self.customer.customer_code}>"
