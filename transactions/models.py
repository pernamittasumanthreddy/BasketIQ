"""Customer, basket transaction, and line-item models."""

from django.db import models


class Customer(models.Model):
    """Retail shopper identified across historical transactions."""

    customer_code = models.CharField(max_length=64, unique=True, db_index=True)
    full_name = models.CharField(max_length=140, blank=True)
    email = models.EmailField(blank=True)
    primary_store = models.ForeignKey(
        "core.Store",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="customers",
    )
    first_purchase_date = models.DateField(null=True, blank=True)
    last_purchase_date = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["customer_code"]

    def __str__(self) -> str:
        return f"{self.customer_code} ({self.full_name or 'Shopper'})"


class Transaction(models.Model):
    """Single retail basket / checkout event."""

    transaction_code = models.CharField(max_length=64, unique=True, db_index=True)
    customer = models.ForeignKey(
        Customer,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="transactions",
    )
    store = models.ForeignKey(
        "core.Store",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="transactions",
    )
    dataset = models.ForeignKey(
        "datasets.Dataset",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="transactions",
    )
    transaction_date = models.DateTimeField(db_index=True)
    total_amount = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    item_count = models.PositiveIntegerField(default=0)
    payment_method = models.CharField(max_length=40, default="Card")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-transaction_date", "-id"]
        indexes = [
            models.Index(fields=["dataset", "transaction_date"]),
            models.Index(fields=["customer", "transaction_date"]),
            models.Index(fields=["store", "transaction_date"]),
        ]

    def __str__(self) -> str:
        return f"Basket {self.transaction_code} (${self.total_amount})"


class TransactionItem(models.Model):
    """Product line item within a customer basket."""

    transaction = models.ForeignKey(
        Transaction,
        on_delete=models.CASCADE,
        related_name="items",
    )
    product = models.ForeignKey(
        "products.Product",
        on_delete=models.PROTECT,
        related_name="transaction_items",
    )
    quantity = models.DecimalField(max_digits=10, decimal_places=2)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2)
    line_total = models.DecimalField(max_digits=12, decimal_places=2)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["transaction", "product"],
                name="uq_transaction_product",
            )
        ]
        indexes = [
            models.Index(fields=["product", "transaction"]),
        ]

    def __str__(self) -> str:
        return f"{self.transaction.transaction_code}: {self.product.name} x{self.quantity}"
