from django.contrib import admin

from reports.models import GeneratedReport


@admin.register(GeneratedReport)
class GeneratedReportAdmin(admin.ModelAdmin):
    list_display = ("title", "report_type", "export_format", "file_size_bytes", "generated_by", "created_at")
    list_filter = ("report_type", "export_format")
    search_fields = ("title",)
