from django.contrib import admin

from core.models import ActivityLog, AnalysisRun, Store, SystemSetting


@admin.register(Store)
class StoreAdmin(admin.ModelAdmin):
    list_display = ("code", "name", "city", "region", "is_active")
    list_filter = ("is_active", "region")
    search_fields = ("code", "name", "city")


@admin.register(AnalysisRun)
class AnalysisRunAdmin(admin.ModelAdmin):
    list_display = ("id", "run_type", "status", "triggered_by", "duration_ms", "started_at")
    list_filter = ("run_type", "status")


@admin.register(ActivityLog)
class ActivityLogAdmin(admin.ModelAdmin):
    list_display = ("severity", "module", "action", "user", "created_at")
    list_filter = ("severity", "module")
    search_fields = ("action",)


@admin.register(SystemSetting)
class SystemSettingAdmin(admin.ModelAdmin):
    list_display = ("key", "value", "value_type", "updated_at")
