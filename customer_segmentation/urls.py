from django.urls import path

from customer_segmentation import views

app_name = "customer_segmentation"

urlpatterns = [
    path("", views.segmentation_index_view, name="index"),
    path("export/", views.export_segments_csv_view, name="export_csv"),
]
