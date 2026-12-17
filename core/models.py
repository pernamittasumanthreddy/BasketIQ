"""Core domain models shared across BasketIQ modules."""

from django.conf import settings
from django.db import models


class Store(models.Model):
    """Physical or regional retail branch tracked by BasketIQ."""

    code = models.CharField(max_length=32, unique=True, db_index=True)
    name = models.CharField(max_length=120)
    city = models.CharField(max_length=80, blank=True)
    region = models.CharField(max_length=80, blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["name"]

    def __str__(self) -> str:
        return f"{self.name} ({self.code})"


class AnalysisRun(models.Model):
    """Tracks execution metadata and parameters for ML and ingestion jobs."""

    class RunType(models.TextChoices):
        APRIORI = "apriori", "Market Basket Apriori"
        KMEANS = "kmeans", "Customer K-Means Segmentation"
        PREDICTION = "prediction", "Purchase Pattern Prediction"
        RECOMMENDATIONS = "recommendations", "Business Recommendations"
        DATASET_IMPORT = "dataset_import", "Dataset Import"

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        RUNNING = "running", "Running"
        COMPLETED = "completed", "Completed"
        FAILED = "failed", "Failed"

    run_type = models.CharField(max_length=32, choices=RunType.choices, db_index=True)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.PENDING, db_index=True)
    triggered_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="analysis_runs",
    )
    dataset = models.ForeignKey(
        "datasets.Dataset",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="analysis_runs",
    )
    parameters = models.JSONField(default=dict, blank=True)
    result_summary = models.JSONField(default=dict, blank=True)
    error_message = models.TextField(blank=True)
    started_at = models.DateTimeField(auto_now_add=True, db_index=True)
    completed_at = models.DateTimeField(null=True, blank=True)
    duration_ms = models.PositiveIntegerField(null=True, blank=True)

    class Meta:
        ordering = ["-started_at"]
        indexes = [
            models.Index(fields=["run_type", "status", "-started_at"]),
        ]

    def __str__(self) -> str:
        return f"{self.get_run_type_display()} [{self.status}] #{self.pk}"


class ActivityLog(models.Model):
    """Audit trail of user actions, ML executions, and system errors."""

    class Severity(models.TextChoices):
        INFO = "info", "Info"
        WARNING = "warning", "Warning"
        ERROR = "error", "Error"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="activity_logs",
    )
    action = models.CharField(max_length=160)
    module = models.CharField(max_length=64, db_index=True)
    severity = models.CharField(max_length=16, choices=Severity.choices, default=Severity.INFO, db_index=True)
    details = models.JSONField(default=dict, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"[{self.severity.upper()}] {self.module}: {self.action}"


class SystemSetting(models.Model):
    """Configurable platform thresholds and governance flags."""

    class ValueType(models.TextChoices):
        STRING = "string", "String"
        INT = "int", "Integer"
        FLOAT = "float", "Float"
        BOOL = "bool", "Boolean"
        JSON = "json", "JSON"

    key = models.CharField(max_length=80, unique=True, db_index=True)
    value = models.TextField()
    value_type = models.CharField(max_length=16, choices=ValueType.choices, default=ValueType.STRING)
    description = models.CharField(max_length=255, blank=True)
    updated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="updated_settings",
    )
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["key"]

    def __str__(self) -> str:
        return f"{self.key}={self.value}"
