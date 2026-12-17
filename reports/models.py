"""Generated report tracking model for CSV, Excel, and PDF exports."""

from django.conf import settings
from django.db import models


class GeneratedReport(models.Model):
    """Stores metadata and file path for locally generated analytics reports."""

    class ReportType(models.TextChoices):
        COMPLETE_ANALYTICS = "complete_analytics", "Complete Analytics Report"
        ASSOCIATION_RULES = "association_rules", "Association Rules Report"
        FREQUENT_ITEMSETS = "frequent_itemsets", "Frequent Itemsets Report"
        CUSTOMER_SEGMENTATION = "customer_segmentation", "Customer Segmentation Report"
        PRODUCT_PERFORMANCE = "product_performance", "Product Performance Report"
        PURCHASE_PREDICTION = "purchase_prediction", "Purchase Prediction Report"
        BUSINESS_RECOMMENDATIONS = "business_recommendations", "Business Recommendations Report"

    class ExportFormat(models.TextChoices):
        CSV = "csv", "CSV"
        XLSX = "xlsx", "Excel (.xlsx)"
        PDF = "pdf", "PDF"

    title = models.CharField(max_length=200)
    report_type = models.CharField(max_length=40, choices=ReportType.choices, db_index=True)
    export_format = models.CharField(max_length=12, choices=ExportFormat.choices, db_index=True)
    filters_applied = models.JSONField(default=dict, blank=True)
    summary_metrics = models.JSONField(default=dict, blank=True)
    file_path = models.CharField(max_length=255)
    file_size_bytes = models.PositiveIntegerField(default=0)
    generated_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="generated_reports",
    )
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self) -> str:
        return f"{self.title} ({self.export_format.upper()})"
