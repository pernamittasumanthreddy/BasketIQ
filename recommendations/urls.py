from django.urls import path

from recommendations import views

app_name = "recommendations"

urlpatterns = [
    path("", views.recommendations_index_view, name="index"),
    path("<int:pk>/dismiss/", views.dismiss_recommendation_view, name="dismiss"),
]
