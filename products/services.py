"""Product performance analytics calculations backed by TransactionItem queries."""

from __future__ import annotations

from typing import Any

from django.db.models import Avg, Count, F, Q, Sum
from django.db.models.functions import TruncMonth

from basket_analysis.models import AssociationRule
from core.models import AnalysisRun
from products.models import Product, ProductCategory
from transactions.models import Transaction, TransactionItem


def compute_product_performance(
    category_id: str | int | None = None,
    store_id: str | int | None = None,
    date_from: str | None = None,
    date_to: str | None = None,
    search: str | None = None,
    sort_by: str = "-total_revenue",
) -> dict[str, Any]:
    """Calculate comprehensive SKU and category metrics from database records."""
    item_filter = Q()
    txn_filter = Q()
    if store_id:
        item_filter &= Q(transaction_items__transaction__store_id=store_id)
        txn_filter &= Q(store_id=store_id)
    if date_from:
        item_filter &= Q(transaction_items__transaction__transaction_date__date__gte=date_from)
        txn_filter &= Q(transaction_date__date__gte=date_from)
    if date_to:
        item_filter &= Q(transaction_items__transaction__transaction_date__date__lte=date_to)
        txn_filter &= Q(transaction_date__date__lte=date_to)

    total_baskets = Transaction.objects.filter(txn_filter).count() or 1

    products_qs = Product.objects.select_related("category").all()
    if category_id:
        products_qs = products_qs.filter(category_id=category_id)
    if search:
        products_qs = products_qs.filter(Q(name__icontains=search) | Q(product_code__icontains=search))

    annotated = products_qs.annotate(
        units_sold=Sum("transaction_items__quantity", filter=item_filter),
        total_revenue=Sum("transaction_items__line_total", filter=item_filter),
        order_count=Count("transaction_items__transaction", filter=item_filter, distinct=True),
        avg_selling_price=Avg("transaction_items__unit_price", filter=item_filter),
    )

    allowed_sorts = {
        "-total_revenue": "-total_revenue",
        "total_revenue": "total_revenue",
        "-units_sold": "-units_sold",
        "units_sold": "units_sold",
        "-order_count": "-order_count",
        "name": "name",
    }
    order_field = allowed_sorts.get(sort_by, "-total_revenue")
    rows = []
    for p in annotated.order_by(F(order_field.lstrip("-")).desc(nulls_last=True) if order_field.startswith("-") else F(order_field).asc(nulls_last=True)):
        units = float(p.units_sold or 0)
        rev = float(p.total_revenue or 0)
        orders = int(p.order_count or 0)
        avg_price = float(p.avg_selling_price or p.unit_price)
        freq_pct = round((orders / total_baskets) * 100, 2) if total_baskets else 0.0
        rows.append(
            {
                "id": p.pk,
                "product_code": p.product_code,
                "name": p.name,
                "category": p.category.name,
                "category_color": p.category.display_color,
                "list_price": float(p.unit_price),
                "avg_selling_price": round(avg_price, 2),
                "units_sold": round(units, 2),
                "total_revenue": round(rev, 2),
                "order_count": orders,
                "purchase_frequency_pct": freq_pct,
            }
        )

    active_rows = [r for r in rows if r["units_sold"] > 0]
    best_selling = sorted(active_rows, key=lambda x: x["units_sold"], reverse=True)[:8]
    least_selling = sorted(active_rows, key=lambda x: x["units_sold"])[:8]
    high_revenue = sorted(active_rows, key=lambda x: x["total_revenue"], reverse=True)[:8]
    low_revenue = sorted(active_rows, key=lambda x: x["total_revenue"])[:8]

    # Category comparison
    ti_qs = TransactionItem.objects.select_related("product__category", "transaction")
    if category_id:
        ti_qs = ti_qs.filter(product__category_id=category_id)
    if store_id:
        ti_qs = ti_qs.filter(transaction__store_id=store_id)
    if date_from:
        ti_qs = ti_qs.filter(transaction__transaction_date__date__gte=date_from)
    if date_to:
        ti_qs = ti_qs.filter(transaction__transaction_date__date__lte=date_to)

    cat_stats_raw = (
        ti_qs.values("product__category__name", "product__category__display_color")
        .annotate(
            revenue=Sum("line_total"),
            units=Sum("quantity"),
            baskets=Count("transaction", distinct=True),
            avg_price=Avg("unit_price"),
        )
        .order_by("-revenue")
    )
    category_comparison = [
        {
            "category": c["product__category__name"],
            "color": c["product__category__display_color"],
            "revenue": round(float(c["revenue"] or 0), 2),
            "units": round(float(c["units"] or 0), 2),
            "baskets": int(c["baskets"] or 0),
            "avg_price": round(float(c["avg_price"] or 0), 2),
        }
        for c in cat_stats_raw
    ]

    # Monthly revenue & unit trend across top 5 SKUs or all filtered items
    monthly_raw = (
        ti_qs.annotate(month=TruncMonth("transaction__transaction_date"))
        .values("month")
        .annotate(revenue=Sum("line_total"), units=Sum("quantity"))
        .order_by("month")
    )
    monthly_trend = [
        {
            "month": m["month"].strftime("%Y-%m") if m["month"] else "",
            "revenue": round(float(m["revenue"] or 0), 2),
            "units": round(float(m["units"] or 0), 2),
        }
        for m in monthly_raw
    ]

    # Top product combinations from latest Apriori run
    latest_apriori = AnalysisRun.objects.filter(
        run_type=AnalysisRun.RunType.APRIORI,
        status=AnalysisRun.Status.COMPLETED,
    ).first()
    top_combinations = []
    if latest_apriori:
        top_combinations = list(
            AssociationRule.objects.filter(analysis_run=latest_apriori)
            .order_by("-lift", "-confidence")[:10]
        )

    return {
        "products": rows,
        "best_selling": best_selling,
        "least_selling": least_selling,
        "high_revenue": high_revenue,
        "low_revenue": low_revenue,
        "category_comparison": category_comparison,
        "monthly_trend": monthly_trend,
        "top_combinations": top_combinations,
        "total_baskets": total_baskets,
    }
