"""Dashboard overview and global search views."""

import json

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.shortcuts import render

from core.models import AnalysisRun, Store
from customer_segmentation.models import CustomerSegment
from dashboard.services import compute_dashboard_metrics, perform_global_search
from products.models import ProductCategory


@login_required
def overview_view(request):
    date_from = request.GET.get("date_from") or ""
    date_to = request.GET.get("date_to") or ""
    category_id = request.GET.get("category") or ""
    segment_id = request.GET.get("segment") or ""
    transaction_id = (request.GET.get("transaction_id") or "").strip()
    store_id = request.GET.get("store") or ""

    metrics = compute_dashboard_metrics(
        date_from=date_from or None,
        date_to=date_to or None,
        category_id=category_id or None,
        segment_id=segment_id or None,
        transaction_code=transaction_id or None,
        store_id=store_id or None,
    )

    if request.headers.get("Accept") == "application/json" or request.GET.get("format") == "json":
        return JsonResponse(metrics)

    latest_seg_run = AnalysisRun.objects.filter(
        run_type=AnalysisRun.RunType.KMEANS,
        status=AnalysisRun.Status.COMPLETED,
    ).first()
    segments = list(CustomerSegment.objects.filter(analysis_run=latest_seg_run)) if latest_seg_run else []

    return render(
        request,
        "dashboard/overview.html",
        {
            "metrics": metrics,
            "charts_json": json.dumps(metrics["charts"]),
            "categories": ProductCategory.objects.all(),
            "segments": segments,
            "stores": Store.objects.filter(is_active=True),
            "filters": {
                "date_from": date_from,
                "date_to": date_to,
                "category": category_id,
                "segment": segment_id,
                "transaction_id": transaction_id,
                "store": store_id,
            },
        },
    )


@login_required
def global_search_view(request):
    q = request.GET.get("q", "")
    results = perform_global_search(q)
    if request.headers.get("Accept") == "application/json" or request.GET.get("format") == "json":
        return JsonResponse(results)
    return render(request, "dashboard/search_results.html", {"query": q, "results": results})
