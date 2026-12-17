from django.urls import path

from datasets import views

app_name = "datasets"

urlpatterns = [
    path("", views.studio_view, name="studio"),
    path("template/", views.download_template_view, name="download_template"),
    path("synthetic/", views.generate_synthetic_view, name="generate_synthetic"),
    path("<int:pk>/", views.dataset_detail_view, name="detail"),
    path("<int:pk>/cleaned/", views.download_cleaned_dataset_view, name="download_cleaned"),
    path("<int:pk>/delete/", views.delete_dataset_view, name="delete"),
]
