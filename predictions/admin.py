from django.contrib import admin

from predictions.models import MLModelVersion, Prediction

admin.site.register(MLModelVersion)
admin.site.register(Prediction)
