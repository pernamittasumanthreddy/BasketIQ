from django.urls import path

from products import views

app_name = "products"

urlpatterns = [
    path("", views.product_performance_view, name="performance"),
    path("export/", views.export_product_performance_csv, name="export_csv"),
]
