"""Main Analytics Dashboard aggregation service powered 100% by DB queries."""

from __future__ import annotations

from collections import Counter
from typing import Any

from django.db.models import Avg, Count, Q, Sum
from django.db.models.functions import TruncMonth

from basket_analysis.models import AssociationRule
from basket_analysis.services import build_product_relationship_graph
from core.models import AnalysisRun
from customer_segmentation.models import CustomerCluster, CustomerSegment
from products.models import Product
from transactions.models import Customer, Transaction, TransactionItem


def compute_dashboard_metrics(
    date_from: str | None = None,
    date_to: str | None = None,
    category_id: str | int | None = None,
    segment_id: str | int | None = None,
    transaction_code: str | None = None,
    store_id: str | int | None = None,
) -> dict[str, Any]:
    """Calculate all KPIs and 7 chart payloads filtered by user criteria."""
    txn_qs = Transaction.objects.select_related("customer", "store").all()
    if date_from:
        txn_qs = txn_qs.filter(transaction_date__date__gte=date_from)
    if date_to:
        txn_qs = txn_qs.filter(transaction_date__date__lte=date_to)
    if store_id:
        txn_qs = txn_qs.filter(store_id=store_id)
    if transaction_code:
        txn_qs = txn_qs.filter(transaction_code__icontains=transaction_code.strip())
    if category_id:
        txn_qs = txn_qs.filter(items__product__category_id=category_id).distinct()
    if segment_id:
        seg_cust_ids = CustomerCluster.objects.filter(segment_id=segment_id).values_list("customer_id", flat=True)
        txn_qs = txn_qs.filter(customer_id__in=seg_cust_ids)

    txn_ids = list(txn_qs.values_list("id", flat=True))
    total_transactions = len(txn_ids)

    if total_transactions == 0:
        return {
            "has_data": False,
            "kpis": {
                "total_transactions": 0,
                "total_customers": 0,
                "total_products": Product.objects.count(),
                "total_revenue": 0.0,
                "avg_basket_value": 0.0,
                "avg_items_per_basket": 0.0,
                "retention_rate_pct": 0.0,
                "repeat_customers": 0,
                "most_purchased_product": "N/A",
                "most_purchased_units": 0,
                "top_combination": "Run Basket Intelligence after importing data",
            },
            "charts": {
                "monthly_sales": [],
                "top_products": [],
                "category_distribution": [],
                "purchase_frequency": [],
                "segment_distribution": [],
                "basket_size_distribution": [],
                "association_network": {"nodes": [], "edges": []},
            },
        }

    agg = txn_qs.aggregate(
        total_revenue=Sum("total_amount"),
        avg_basket_value=Avg("total_amount"),
        avg_items_per_basket=Avg("item_count"),
    )

    cust_counts_qs = txn_qs.filter(customer__isnull=False).values("customer_id").annotate(baskets=Count("id"))
    total_customers = cust_counts_qs.count()
    repeat_customers = sum(1 for row in cust_counts_qs if row["baskets"] >= 2)
    retention_rate_pct = round((repeat_customers / total_customers) * 100, 1) if total_customers else 0.0

    item_qs = TransactionItem.objects.filter(transaction_id__in=txn_ids)
    if category_id:
        item_qs = item_qs.filter(product__category_id=category_id)

    distinct_products_sold = item_qs.values("product_id").distinct().count()

    top_prod_row = (
        item_qs.values("product__name", "product__product_code")
        .annotate(units=Sum("quantity"), rev=Sum("line_total"))
        .order_by("-units")
        .first()
    )
    most_purchased_product = top_prod_row["product__name"] if top_prod_row else "N/A"
    most_purchased_units = round(float(top_prod_row["units"]), 1) if top_prod_row else 0

    # Top product combination from latest Apriori run
    latest_apriori = AnalysisRun.objects.filter(
        run_type=AnalysisRun.RunType.APRIORI,
        status=AnalysisRun.Status.COMPLETED,
    ).first()
    top_rule = AssociationRule.objects.filter(analysis_run=latest_apriori).order_by("-support", "-lift").first() if latest_apriori else None
    top_combination = (
        f"{' + '.join(top_rule.antecedent_names)} -> {' + '.join(top_rule.consequent_names)} ({top_rule.confidence * 100:.1f}% conf)"
        if top_rule
        else "Run Apriori in Basket Intelligence"
    )

    # 1. Monthly sales trend
    monthly_raw = (
        txn_qs.annotate(month=TruncMonth("transaction_date"))
        .values("month")
        .annotate(revenue=Sum("total_amount"), baskets=Count("id"))
        .order_by("month")
    )
    monthly_sales = [
        {
            "month": m["month"].strftime("%Y-%m") if m["month"] else "",
            "revenue": round(float(m["revenue"] or 0), 2),
            "baskets": int(m["baskets"]),
        }
        for m in monthly_raw
    ]

    # 2. Top-selling products
    top_products_raw = (
        item_qs.values("product__name")
        .annotate(units=Sum("quantity"), revenue=Sum("line_total"))
        .order_by("-units")[:8]
    )
    top_products = [
        {
            "name": r["product__name"],
            "units": round(float(r["units"] or 0), 1),
            "revenue": round(float(r["revenue"] or 0), 2),
        }
        for r in top_products_raw
    ]

    # 3. Category distribution
    cat_raw = (
        item_qs.values("product__category__name", "product__category__display_color")
        .annotate(revenue=Sum("line_total"), units=Sum("quantity"))
        .order_by("-revenue")
    )
    category_distribution = [
        {
            "category": r["product__category__name"],
            "color": r["product__category__display_color"],
            "revenue": round(float(r["revenue"] or 0), 2),
            "units": round(float(r["units"] or 0), 1),
        }
        for r in cat_raw
    ]

    # 4. Purchase frequency histogram (customers by basket count bucket)
    freq_buckets = Counter({"1": 0, "2-3": 0, "4-6": 0, "7-10": 0, "11+": 0})
    for row in cust_counts_qs:
        b = row["baskets"]
        if b == 1:
            freq_buckets["1"] += 1
        elif b <= 3:
            freq_buckets["2-3"] += 1
        elif b <= 6:
            freq_buckets["4-6"] += 1
        elif b <= 10:
            freq_buckets["7-10"] += 1
        else:
            freq_buckets["11+"] += 1
    purchase_frequency = [{"bucket": k, "customers": freq_buckets[k]} for k in ["1", "2-3", "4-6", "7-10", "11+"]]

    # 5. Customer segment distribution (filtered to customers in txn_qs)
    latest_seg_run = AnalysisRun.objects.filter(
        run_type=AnalysisRun.RunType.KMEANS,
        status=AnalysisRun.Status.COMPLETED,
    ).first()
    segment_distribution = []
    if latest_seg_run:
        filtered_cust_ids = [r["customer_id"] for r in cust_counts_qs]
        seg_counts = (
            CustomerCluster.objects.filter(analysis_run=latest_seg_run, customer_id__in=filtered_cust_ids)
            .values("segment__name", "segment__color_hex")
            .annotate(count=Count("id"))
            .order_by("-count")
        )
        segment_distribution = [
            {"segment": s["segment__name"], "color": s["segment__color_hex"], "count": s["count"]}
            for s in seg_counts
        ]

    # 6. Basket size distribution
    size_buckets = Counter({"1 item": 0, "2 items": 0, "3 items": 0, "4 items": 0, "5+ items": 0})
    for ic in txn_qs.values_list("item_count", flat=True):
        if ic <= 1:
            size_buckets["1 item"] += 1
        elif ic == 2:
            size_buckets["2 items"] += 1
        elif ic == 3:
            size_buckets["3 items"] += 1
        elif ic == 4:
            size_buckets["4 items"] += 1
        else:
            size_buckets["5+ items"] += 1
    basket_size_distribution = [
        {"size": k, "baskets": size_buckets[k]}
        for k in ["1 item", "2 items", "3 items", "4 items", "5+ items"]
    ]

    # 7. Association network graph snapshot
    network = build_product_relationship_graph(latest_apriori, max_edges=18)

    return {
        "has_data": True,
        "kpis": {
            "total_transactions": total_transactions,
            "total_customers": total_customers,
            "total_products": distinct_products_sold or Product.objects.count(),
            "total_revenue": round(float(agg["total_revenue"] or 0), 2),
            "avg_basket_value": round(float(agg["avg_basket_value"] or 0), 2),
            "avg_items_per_basket": round(float(agg["avg_items_per_basket"] or 0), 2),
            "retention_rate_pct": retention_rate_pct,
            "repeat_customers": repeat_customers,
            "most_purchased_product": most_purchased_product,
            "most_purchased_units": most_purchased_units,
            "top_combination": top_combination,
        },
        "charts": {
            "monthly_sales": monthly_sales,
            "top_products": top_products,
            "category_distribution": category_distribution,
            "purchase_frequency": purchase_frequency,
            "segment_distribution": segment_distribution,
            "basket_size_distribution": basket_size_distribution,
            "association_network": {"nodes": network["nodes"], "edges": network["edges"]},
        },
    }


def perform_global_search(query: str) -> dict[str, Any]:
    """Search across Products, Transactions, Customers, and Association Rules."""
    q = query.strip()
    if len(q) < 2:
        return {"products": [], "transactions": [], "customers": [], "rules": []}

    prods = [
        {"id": p.pk, "code": p.product_code, "name": p.name, "category": p.category.name}
        for p in Product.objects.select_related("category").filter(Q(name__icontains=q) | Q(product_code__icontains=q))[:6]
    ]
    txns = [
        {"id": t.pk, "code": t.transaction_code, "amount": float(t.total_amount), "date": t.transaction_date.strftime("%Y-%m-%d")}
        for t in Transaction.objects.filter(transaction_code__icontains=q)[:6]
    ]
    custs = [
        {"id": c.pk, "code": c.customer_code, "name": c.full_name or c.customer_code}
        for c in Customer.objects.filter(Q(customer_code__icontains=q) | Q(full_name__icontains=q))[:6]
    ]
    latest_run = AnalysisRun.objects.filter(run_type=AnalysisRun.RunType.APRIORI, status=AnalysisRun.Status.COMPLETED).first()
    rules = []
    if latest_run:
        rules = [
            {"id": r.pk, "text": r.rule_text, "lift": round(r.lift, 2)}
            for r in AssociationRule.objects.filter(analysis_run=latest_run, rule_text__icontains=q)[:6]
        ]

    return {"products": prods, "transactions": txns, "customers": custs, "rules": rules}
