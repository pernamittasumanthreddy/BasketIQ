"""Customer K-Means clustering and RFM segment models."""

from django.db import models


class CustomerSegment(models.Model):
    """Cluster-derived customer segment with calculated RFM statistics."""

    analysis_run = models.ForeignKey(
        "core.AnalysisRun",
        on_delete=models.CASCADE,
        related_name="customer_segments",
    )
    cluster_index = models.IntegerField()
    name = models.CharField(max_length=120)
    description = models.TextField()
    customer_count = models.PositiveIntegerField(default=0)
    avg_recency_days = models.FloatField(default=0.0)
    avg_frequency = models.FloatField(default=0.0)
    avg_monetary = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    avg_basket_size = models.FloatField(default=0.0)
    top_categories = models.JSONField(default=list, blank=True)
    color_hex = models.CharField(max_length=16, default="#1b4332")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-avg_monetary"]
        unique_together = [("analysis_run", "cluster_index")]

    def __str__(self) -> str:
        return f"{self.name} ({self.customer_count} customers)"


class CustomerCluster(models.Model):
    """Individual customer assignment and RFM feature snapshot for a clustering run."""

    analysis_run = models.ForeignKey(
        "core.AnalysisRun",
        on_delete=models.CASCADE,
        related_name="customer_clusters",
    )
    customer = models.ForeignKey(
        "transactions.Customer",
        on_delete=models.CASCADE,
        related_name="cluster_assignments",
    )
    segment = models.ForeignKey(
        CustomerSegment,
        on_delete=models.CASCADE,
        related_name="members",
    )
    recency_days = models.FloatField()
    frequency = models.PositiveIntegerField()
    monetary = models.DecimalField(max_digits=12, decimal_places=2)
    avg_basket_size = models.FloatField()
    purchase_frequency_per_month = models.FloatField(default=0.0)
    preferred_category = models.CharField(max_length=120, blank=True)
    distance_to_centroid = models.FloatField(default=0.0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-monetary"]
        constraints = [
            models.UniqueConstraint(
                fields=["analysis_run", "customer"],
                name="uq_cluster_run_customer",
            )
        ]

    def __str__(self) -> str:
        return f"{self.customer.customer_code} -> {self.segment.name}"
