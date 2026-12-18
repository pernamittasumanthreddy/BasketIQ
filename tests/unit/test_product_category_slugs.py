from decimal import Decimal

import pytest

from products.models import Product, ProductCategory


@pytest.mark.django_db
def test_category_slug_and_product_str():
    cat = ProductCategory.objects.create(name="Artisan Bakery")
    assert cat.slug == "artisan-bakery"
    prod = Product.objects.create(product_code="SKU-900", name="Brioche Loaf", category=cat, unit_price=Decimal("6.25"))
    assert "SKU-900" in str(prod)
