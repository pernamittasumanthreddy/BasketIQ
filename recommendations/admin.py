from django.contrib import admin

from recommendations.models import BusinessRecommendation


@admin.register(BusinessRecommendation)
class BusinessRecommendationAdmin(admin.ModelAdmin):
    list_display = ("title", "category_type", "evidence_label", "evidence_score", "is_dismissed", "created_at")
    list_filter = ("category_type", "evidence_label", "is_dismissed")
    search_fields = ("title", "reason")
