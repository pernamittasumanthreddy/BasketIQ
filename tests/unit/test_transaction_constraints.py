from decimal import Decimal

import pytest
from django.db import IntegrityError
from django.utils import timezone

from products.models import Product, ProductCategory
from transactions.models import Transaction, TransactionItem


@pytest.mark.django_db
def test_transaction_item_unique_constraint():
    cat = ProductCategory.objects.create(name="Dairy")
    prod = Product.objects.create(product_code="SKU-D1", name="Whole Milk", category=cat, unit_price=Decimal("4.00"))
    txn = Transaction.objects.create(transaction_code="TXN-U1", transaction_date=timezone.now(), total_amount=Decimal("4.00"), item_count=1)
    TransactionItem.objects.create(transaction=txn, product=prod, quantity=Decimal("1"), unit_price=Decimal("4.00"), line_total=Decimal("4.00"))
    with pytest.raises(IntegrityError):
        TransactionItem.objects.create(transaction=txn, product=prod, quantity=Decimal("1"), unit_price=Decimal("4.00"), line_total=Decimal("4.00"))
