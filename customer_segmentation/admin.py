from django.contrib import admin

from customer_segmentation.models import CustomerCluster, CustomerSegment


@admin.register(CustomerSegment)
class CustomerSegmentAdmin(admin.ModelAdmin):
    list_display = ("name", "analysis_run", "customer_count", "avg_recency_days", "avg_frequency", "avg_monetary")
    search_fields = ("name",)


@admin.register(CustomerCluster)
class CustomerClusterAdmin(admin.ModelAdmin):
    list_display = ("customer", "segment", "recency_days", "frequency", "monetary", "preferred_category")
    list_filter = ("preferred_category",)
    search_fields = ("customer__customer_code",)
