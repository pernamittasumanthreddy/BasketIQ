"""Views and API endpoints for browsing transactions, baskets, and customers."""

import csv

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, Q, Sum
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, render

from core.models import Store
from products.models import ProductCategory
from transactions.models import Customer, Transaction


@login_required
def transaction_list_view(request):
    qs = Transaction.objects.select_related("customer", "store", "dataset").prefetch_related("items__product")

    q = (request.GET.get("q") or "").strip()
    store_id = request.GET.get("store") or ""
    category_id = request.GET.get("category") or ""
    date_from = request.GET.get("date_from") or ""
    date_to = request.GET.get("date_to") or ""

    if q:
        qs = qs.filter(
            Q(transaction_code__icontains=q)
            | Q(customer__customer_code__icontains=q)
            | Q(items__product__name__icontains=q)
        ).distinct()
    if store_id:
        qs = qs.filter(store_id=store_id)
    if category_id:
        qs = qs.filter(items__product__category_id=category_id).distinct()
    if date_from:
        qs = qs.filter(transaction_date__date__gte=date_from)
    if date_to:
        qs = qs.filter(transaction_date__date__lte=date_to)

    summary = qs.aggregate(
        total_baskets=Count("id", distinct=True),
        total_revenue=Sum("total_amount"),
    )

    paginator = Paginator(qs, 25)
    page_obj = paginator.get_page(request.GET.get("page"))

    return render(
        request,
        "transactions/list.html",
        {
            "page_obj": page_obj,
            "summary": summary,
            "stores": Store.objects.filter(is_active=True),
            "categories": ProductCategory.objects.all(),
            "filters": {
                "q": q,
                "store": store_id,
                "category": category_id,
                "date_from": date_from,
                "date_to": date_to,
            },
        },
    )


@login_required
def transaction_detail_view(request, pk: int):
    txn = get_object_or_404(
        Transaction.objects.select_related("customer", "store", "dataset").prefetch_related("items__product__category"),
        pk=pk,
    )
    if request.headers.get("Accept") == "application/json" or request.GET.get("format") == "json":
        return JsonResponse(
            {
                "id": txn.pk,
                "transaction_code": txn.transaction_code,
                "customer_code": txn.customer.customer_code if txn.customer else None,
                "store": txn.store.name if txn.store else None,
                "transaction_date": txn.transaction_date.isoformat(),
                "total_amount": float(txn.total_amount),
                "item_count": txn.item_count,
                "payment_method": txn.payment_method,
                "items": [
                    {
                        "product_code": it.product.product_code,
                        "product_name": it.product.name,
                        "category": it.product.category.name,
                        "quantity": float(it.quantity),
                        "unit_price": float(it.unit_price),
                        "line_total": float(it.line_total),
                    }
                    for it in txn.items.all()
                ],
            }
        )
    return render(request, "transactions/detail.html", {"txn": txn})


@login_required
def customer_detail_view(request, pk: int):
    customer = get_object_or_404(Customer.objects.select_related("primary_store"), pk=pk)
    txns = customer.transactions.select_related("store").prefetch_related("items__product")[:30]
    stats = customer.transactions.aggregate(
        total_baskets=Count("id"),
        total_spend=Sum("total_amount"),
    )
    latest_cluster = customer.cluster_assignments.select_related("segment").order_by("-created_at").first()
    latest_pred = customer.predictions.select_related("model_version").order_by("-created_at").first()
    return render(
        request,
        "transactions/customer_detail.html",
        {
            "customer": customer,
            "transactions": txns,
            "stats": stats,
            "latest_cluster": latest_cluster,
            "latest_pred": latest_pred,
        },
    )


@login_required
def export_transactions_csv_view(request):
    qs = Transaction.objects.select_related("customer", "store").order_by("-transaction_date")[:5000]
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="basketiq_transactions_export.csv"'
    writer = csv.writer(response)
    writer.writerow(["transaction_id", "customer_id", "store", "transaction_date", "item_count", "total_amount", "payment_method"])
    for t in qs:
        writer.writerow([
            t.transaction_code,
            t.customer.customer_code if t.customer else "",
            t.store.name if t.store else "",
            t.transaction_date.strftime("%Y-%m-%d %H:%M:%S"),
            t.item_count,
            f"{t.total_amount:.2f}",
            t.payment_method,
        ])
    return response
