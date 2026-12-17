from django.urls import path

from predictions import views

app_name = "predictions"

urlpatterns = [
    path("", views.predictions_index_view, name="index"),
    path("export/", views.export_predictions_csv_view, name="export_csv"),
]
