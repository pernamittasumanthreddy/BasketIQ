from django.urls import path

from basket_analysis import views

app_name = "basket_analysis"

urlpatterns = [
    path("basket-intelligence/", views.basket_intelligence_view, name="index"),
    path("basket-intelligence/rules/<int:pk>/", views.rule_detail_view, name="rule_detail"),
    path("basket-intelligence/export/", views.export_rules_csv_view, name="export_csv"),
    path("product-relationships/", views.product_relationships_view, name="relationships"),
]
