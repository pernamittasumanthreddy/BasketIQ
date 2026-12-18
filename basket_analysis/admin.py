from django.contrib import admin

from basket_analysis.models import AssociationRule, FrequentItemset


@admin.register(FrequentItemset)
class FrequentItemsetAdmin(admin.ModelAdmin):
    list_display = ("id", "analysis_run", "length", "support", "transaction_count")
    list_filter = ("length",)


@admin.register(AssociationRule)
class AssociationRuleAdmin(admin.ModelAdmin):
    list_display = ("id", "analysis_run", "support", "confidence", "lift", "leverage")
    search_fields = ("rule_text",)
