from django.contrib import admin

from datasets.models import Dataset, DatasetImport


@admin.register(Dataset)
class DatasetAdmin(admin.ModelAdmin):
    list_display = ("name", "source_type", "is_synthetic", "status", "row_count", "valid_row_count", "created_at")
    list_filter = ("source_type", "is_synthetic", "status")


@admin.register(DatasetImport)
class DatasetImportAdmin(admin.ModelAdmin):
    list_display = ("dataset", "status", "inserted_transactions", "inserted_items", "skipped_rows", "created_at")
    list_filter = ("status",)
