from django.contrib import admin

from transactions.models import Customer, Transaction, TransactionItem


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("customer_code", "full_name", "primary_store", "first_purchase_date", "last_purchase_date")
    search_fields = ("customer_code", "full_name")


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ("transaction_code", "customer", "store", "transaction_date", "total_amount", "item_count")
    list_filter = ("store", "payment_method")
    search_fields = ("transaction_code", "customer__customer_code")
    date_hierarchy = "transaction_date"


@admin.register(TransactionItem)
class TransactionItemAdmin(admin.ModelAdmin):
    list_display = ("transaction", "product", "quantity", "unit_price", "line_total")
    search_fields = ("transaction__transaction_code", "product__name")
