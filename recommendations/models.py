"""ML-backed business recommendation models."""

from django.db import models


class BusinessRecommendation(models.Model):
    """Actionable merchandising or retention recommendation backed by ML metrics."""

    class CategoryType(models.TextChoices):
        BUNDLE_PROMOTION = "bundle_promotion", "Bundle Promotion"
        SHELF_PLACEMENT = "shelf_placement", "Co-Placement & Adjacency"
        GROWING_CATEGORY = "growing_category", "Growing Category Demand"
        RETENTION_CAMPAIGN = "retention_campaign", "Customer Retention Campaign"
        DECLINING_PRODUCT = "declining_product", "Declining Product Attention"
        CROSS_SELL = "cross_sell", "Cross-Sell Opportunity"
        REPEAT_LOYALTY = "repeat_loyalty", "High Repeat-Purchase Loyalty"

    class EvidenceLabel(models.TextChoices):
        STRONG = "Strong Evidence", "Strong Evidence"
        MODERATE = "Moderate Evidence", "Moderate Evidence"
        DIRECTIONAL = "Directional Signal", "Directional Signal"

    analysis_run = models.ForeignKey(
        "core.AnalysisRun",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="recommendations",
    )
    category_type = models.CharField(max_length=32, choices=CategoryType.choices, db_index=True)
    title = models.CharField(max_length=220)
    reason = models.TextField()
    expected_benefit = models.TextField()
    supporting_data = models.JSONField(default=dict)
    related_products = models.ManyToManyField("products.Product", blank=True, related_name="recommendations")
    related_segment = models.ForeignKey(
        "customer_segmentation.CustomerSegment",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="recommendations",
    )
    evidence_score = models.FloatField(default=0.0, db_index=True)
    evidence_label = models.CharField(
        max_length=32,
        choices=EvidenceLabel.choices,
        default=EvidenceLabel.MODERATE,
    )
    is_dismissed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-evidence_score", "-created_at"]

    def __str__(self) -> str:
        return f"[{self.get_category_type_display()}] {self.title}"
