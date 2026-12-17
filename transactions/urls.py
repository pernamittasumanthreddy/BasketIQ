from django.urls import path

from transactions import views

app_name = "transactions"

urlpatterns = [
    path("", views.transaction_list_view, name="list"),
    path("export/", views.export_transactions_csv_view, name="export_csv"),
    path("<int:pk>/", views.transaction_detail_view, name="detail"),
    path("customers/<int:pk>/", views.customer_detail_view, name="customer_detail"),
]
