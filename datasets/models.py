"""Dataset upload, validation, cleaning, and import history models."""

from django.conf import settings
from django.db import models


class Dataset(models.Model):
    """Uploaded or synthetically generated transaction CSV dataset."""

    class SourceType(models.TextChoices):
        UPLOADED = "uploaded", "Uploaded CSV"
        SYNTHETIC = "synthetic", "Synthetic Generator"

    class Status(models.TextChoices):
        DRAFT = "draft", "Uploaded / Pending Validation"
        VALIDATED = "validated", "Validated"
        PROCESSED = "processed", "Processed into Database"
        FAILED = "failed", "Validation or Import Failed"

    name = models.CharField(max_length=160)
    description = models.TextField(blank=True)
    source_type = models.CharField(max_length=24, choices=SourceType.choices, default=SourceType.UPLOADED)
    is_synthetic = models.BooleanField(default=False, db_index=True)
    original_filename = models.CharField(max_length=255)
    raw_file = models.FileField(upload_to="datasets/raw/%Y/%m/")
    cleaned_file = models.FileField(upload_to="datasets/cleaned/%Y/%m/", null=True, blank=True)
    row_count = models.PositiveIntegerField(default=0)
    valid_row_count = models.PositiveIntegerField(default=0)
    invalid_row_count = models.PositiveIntegerField(default=0)
    duplicate_row_count = models.PositiveIntegerField(default=0)
    column_mapping = models.JSONField(default=dict, blank=True)
    detected_columns = models.JSONField(default=list, blank=True)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.DRAFT, db_index=True)
    uploaded_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="uploaded_datasets",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        badge = " [SYNTHETIC]" if self.is_synthetic else ""
        return f"{self.name}{badge}"


class DatasetImport(models.Model):
    """Execution record and validation/error audit report for a dataset import."""

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        PROCESSING = "processing", "Processing"
        COMPLETED = "completed", "Completed"
        COMPLETED_WITH_WARNINGS = "completed_with_warnings", "Completed with Warnings"
        FAILED = "failed", "Failed"

    dataset = models.ForeignKey(Dataset, on_delete=models.CASCADE, related_name="imports")
    imported_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="dataset_imports",
    )
    status = models.CharField(max_length=32, choices=Status.choices, default=Status.PENDING, db_index=True)
    total_rows = models.PositiveIntegerField(default=0)
    inserted_transactions = models.PositiveIntegerField(default=0)
    inserted_items = models.PositiveIntegerField(default=0)
    skipped_rows = models.PositiveIntegerField(default=0)
    validation_report = models.JSONField(default=dict, blank=True)
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    completed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"Import #{self.pk} for {self.dataset.name} [{self.status}]"
