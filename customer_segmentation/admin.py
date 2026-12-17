from django.contrib import admin

from customer_segmentation.models import CustomerCluster, CustomerSegment

admin.site.register(CustomerSegment)
admin.site.register(CustomerCluster)
