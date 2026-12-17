from django.urls import path

from reports import views

app_name = "reports"

urlpatterns = [
    path("", views.reports_index_view, name="index"),
    path("<int:pk>/download/", views.download_report_view, name="download"),
    path("<int:pk>/delete/", views.delete_report_view, name="delete"),
]
