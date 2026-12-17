from django.contrib import admin

from basket_analysis.models import AssociationRule, FrequentItemset

admin.site.register(FrequentItemset)
admin.site.register(AssociationRule)
