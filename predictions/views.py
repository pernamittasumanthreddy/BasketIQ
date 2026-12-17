"""Views for Purchase Pattern Prediction evaluation, confusion matrix, feature importance, and export."""

import csv
import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import redirect, render

from core.models import AnalysisRun
from predictions.forms import PredictionConfigForm
from predictions.models import MLModelVersion, Prediction
from predictions.services import execute_prediction_pipeline


@login_required
def predictions_index_view(request):
    form = PredictionConfigForm(request.POST or None)

    if request.method == "POST" and form.is_valid():
        ds = form.cleaned_data["dataset"]
        st = form.cleaned_data["store"]
        run, res = execute_prediction_pipeline(
            user=request.user,
            algorithm=form.cleaned_data["algorithm"],
            dataset_id=ds.pk if ds else None,
            store_id=st.pk if st else None,
            request=request,
        )
        if res.get("sufficient_data"):
            messages.success(request, res["message"])
        else:
            messages.warning(request, res["message"])
        return redirect(f"{request.path}?run={run.pk}")

    runs = list(
        AnalysisRun.objects.filter(
            run_type=AnalysisRun.RunType.PREDICTION,
            status=AnalysisRun.Status.COMPLETED,
        )[:15]
    )
    selected_run_id = request.GET.get("run")
    active_run = (
        AnalysisRun.objects.filter(pk=selected_run_id, run_type=AnalysisRun.RunType.PREDICTION).first()
        if selected_run_id
        else (runs[0] if runs else None)
    )

    model_versions = list(MLModelVersion.objects.filter(analysis_run=active_run)) if active_run else []
    model_map = {mv.model_name: mv for mv in model_versions}
    repeat_mv = model_map.get("repeat_purchase")

    preds_qs = (
        Prediction.objects.filter(model_version=repeat_mv).select_related("customer")
        if repeat_mv
        else Prediction.objects.none()
    )

    trend_filter = request.GET.get("trend") or ""
    q = (request.GET.get("q") or "").strip()
    if trend_filter:
        preds_qs = preds_qs.filter(activity_trend=trend_filter)
    if q:
        preds_qs = preds_qs.filter(
            Q(customer__customer_code__icontains=q) | Q(predicted_top_category__icontains=q)
        )

    paginator = Paginator(preds_qs, 25)
    preds_page = paginator.get_page(request.GET.get("page"))

    trend_counts = {
        "growing": Prediction.objects.filter(model_version=repeat_mv, activity_trend="growing").count() if repeat_mv else 0,
        "stable": Prediction.objects.filter(model_version=repeat_mv, activity_trend="stable").count() if repeat_mv else 0,
        "declining": Prediction.objects.filter(model_version=repeat_mv, activity_trend="declining").count() if repeat_mv else 0,
    }

    chart_payload = {
        "feature_importance": repeat_mv.feature_importance if repeat_mv else [],
        "trend_counts": trend_counts,
        "confusion_matrix": repeat_mv.metrics.get("confusion_matrix", []) if repeat_mv else [],
    }

    return render(
        request,
        "predictions/index.html",
        {
            "form": form,
            "runs": runs,
            "active_run": active_run,
            "model_versions": model_versions,
            "model_map": model_map,
            "repeat_mv": repeat_mv,
            "preds_page": preds_page,
            "trend_counts": trend_counts,
            "chart_payload_json": json.dumps(chart_payload),
            "filters": {"trend": trend_filter, "q": q},
        },
    )


@login_required
def export_predictions_csv_view(request):
    run_id = request.GET.get("run")
    mv = (
        MLModelVersion.objects.filter(analysis_run_id=run_id, model_name="repeat_purchase").first()
        if run_id
        else MLModelVersion.objects.filter(is_active=True, model_name="repeat_purchase").first()
    )
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="basketiq_purchase_predictions.csv"'
    writer = csv.writer(response)
    writer.writerow(
        ["customer_id", "repeat_purchase_probability", "predicted_frequency_30d", "predicted_top_category", "declining_activity_probability", "activity_trend"]
    )
    if mv:
        for p in Prediction.objects.filter(model_version=mv).select_related("customer"):
            writer.writerow([
                p.customer.customer_code,
                p.repeat_purchase_probability,
                p.predicted_frequency_30d,
                p.predicted_top_category,
                p.declining_activity_probability,
                p.activity_trend,
            ])
    return response
