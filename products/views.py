"""Views for Product Performance Analytics and CSV export."""

import csv
import json

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.http import HttpResponse
from django.shortcuts import render

from core.models import Store
from products.models import ProductCategory
from products.services import compute_product_performance


@login_required
def product_performance_view(request):
    category_id = request.GET.get("category") or ""
    store_id = request.GET.get("store") or ""
    date_from = request.GET.get("date_from") or ""
    date_to = request.GET.get("date_to") or ""
    search = (request.GET.get("q") or "").strip()
    sort_by = request.GET.get("sort") or "-total_revenue"

    perf = compute_product_performance(
        category_id=category_id or None,
        store_id=store_id or None,
        date_from=date_from or None,
        date_to=date_to or None,
        search=search or None,
        sort_by=sort_by,
    )

    paginator = Paginator(perf["products"], 20)
    page_obj = paginator.get_page(request.GET.get("page"))

    chart_payload = {
        "best_selling": perf["best_selling"],
        "category_comparison": perf["category_comparison"],
        "monthly_trend": perf["monthly_trend"],
    }

    return render(
        request,
        "products/performance.html",
        {
            "perf": perf,
            "page_obj": page_obj,
            "chart_payload_json": json.dumps(chart_payload),
            "categories": ProductCategory.objects.all(),
            "stores": Store.objects.filter(is_active=True),
            "filters": {
                "category": category_id,
                "store": store_id,
                "date_from": date_from,
                "date_to": date_to,
                "q": search,
                "sort": sort_by,
            },
        },
    )


@login_required
def export_product_performance_csv(request):
    perf = compute_product_performance(
        category_id=request.GET.get("category") or None,
        store_id=request.GET.get("store") or None,
        date_from=request.GET.get("date_from") or None,
        date_to=request.GET.get("date_to") or None,
        search=(request.GET.get("q") or "").strip() or None,
    )
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="basketiq_product_performance.csv"'
    writer = csv.writer(response)
    writer.writerow(
        ["product_code", "product_name", "category", "list_price", "avg_selling_price", "units_sold", "order_count", "purchase_frequency_pct", "total_revenue"]
    )
    for r in perf["products"]:
        writer.writerow([
            r["product_code"],
            r["name"],
            r["category"],
            f"{r['list_price']:.2f}",
            f"{r['avg_selling_price']:.2f}",
            r["units_sold"],
            r["order_count"],
            r["purchase_frequency_pct"],
            f"{r['total_revenue']:.2f}",
        ])
    return response
