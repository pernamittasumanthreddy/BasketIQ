"""Core views: editorial landing page and system health check."""

import json

from django.http import JsonResponse
from django.shortcuts import render

from basket_analysis.models import AssociationRule
from core.models import AnalysisRun
from dashboard.services import compute_dashboard_metrics
from products.models import Product
from transactions.models import Customer, Transaction


def landing_view(request):
    """Render the BasketIQ editorial landing page with live DB counts when populated."""
    txn_count = Transaction.objects.count()
    cust_count = Customer.objects.count()
    prod_count = Product.objects.count()
    rule_count = AssociationRule.objects.count()

    latest_apriori = AnalysisRun.objects.filter(
        run_type=AnalysisRun.RunType.APRIORI,
        status=AnalysisRun.Status.COMPLETED,
    ).first()
    sample_rules = (
        list(AssociationRule.objects.filter(analysis_run=latest_apriori).order_by("-lift")[:4])
        if latest_apriori
        else []
    )
    preview_metrics = compute_dashboard_metrics() if txn_count > 0 else None

    return render(
        request,
        "core/landing.html",
        {
            "stats": {
                "transactions": txn_count,
                "customers": cust_count,
                "products": prod_count,
                "rules": rule_count,
            },
            "sample_rules": sample_rules,
            "preview_charts_json": json.dumps(preview_metrics["charts"]) if preview_metrics else "null",
        },
    )


def health_view(request):
    return JsonResponse({"status": "ok", "service": "BasketIQ"})
