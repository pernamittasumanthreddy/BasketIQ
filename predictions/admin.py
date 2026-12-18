from django.contrib import admin

from predictions.models import MLModelVersion, Prediction


@admin.register(MLModelVersion)
class MLModelVersionAdmin(admin.ModelAdmin):
    list_display = ("model_name", "algorithm", "version", "cutoff_date", "train_size", "test_size", "is_active")
    list_filter = ("model_name", "algorithm", "is_active")


@admin.register(Prediction)
class PredictionAdmin(admin.ModelAdmin):
    list_display = ("customer", "repeat_purchase_probability", "predicted_frequency_30d", "predicted_top_category", "activity_trend")
    list_filter = ("activity_trend", "predicted_top_category")
    search_fields = ("customer__customer_code",)
