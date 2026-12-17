from django.urls import path

from dashboard import views

app_name = "dashboard"

urlpatterns = [
    path("", views.overview_view, name="overview"),
    path("search/", views.global_search_view, name="search"),
]
