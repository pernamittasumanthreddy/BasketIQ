from django.contrib import admin

from transactions.models import Customer, Transaction, TransactionItem

admin.site.register(Customer)
admin.site.register(Transaction)
admin.site.register(TransactionItem)
