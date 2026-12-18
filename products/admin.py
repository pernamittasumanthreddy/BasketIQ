from django.contrib import admin

from products.models import Product, ProductCategory


@admin.register(ProductCategory)
class ProductCategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "display_color", "created_at")
    search_fields = ("name",)


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("product_code", "name", "category", "unit_price", "is_active")
    list_filter = ("category", "is_active")
    search_fields = ("product_code", "name")
