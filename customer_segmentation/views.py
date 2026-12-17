"""Views for K-Means RFM customer segmentation, comparison, inspection, and CSV export."""

import csv
import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse
from django.shortcuts import redirect, render

from core.models import AnalysisRun
from core.services import get_setting_value
from customer_segmentation.forms import SegmentationConfigForm
from customer_segmentation.models import CustomerCluster, CustomerSegment
from customer_segmentation.services import execute_kmeans_segmentation


@login_required
def segmentation_index_view(request):
    initial = {"n_clusters": get_setting_value("kmeans_default_clusters", 4)}
    form = SegmentationConfigForm(request.POST or None, initial=initial)

    if request.method == "POST" and form.is_valid():
        ds = form.cleaned_data["dataset"]
        st = form.cleaned_data["store"]
        run, res = execute_kmeans_segmentation(
            user=request.user,
            n_clusters=form.cleaned_data["n_clusters"],
            dataset_id=ds.pk if ds else None,
            store_id=st.pk if st else None,
            request=request,
        )
        if res["segments"]:
            messages.success(request, res["message"])
        else:
            messages.warning(request, res["message"])
        return redirect(f"{request.path}?run={run.pk}")

    runs = list(
        AnalysisRun.objects.filter(
            run_type=AnalysisRun.RunType.KMEANS,
            status=AnalysisRun.Status.COMPLETED,
        )[:15]
    )
    selected_run_id = request.GET.get("run")
    active_run = (
        AnalysisRun.objects.filter(pk=selected_run_id, run_type=AnalysisRun.RunType.KMEANS).first()
        if selected_run_id
        else (runs[0] if runs else None)
    )

    segments = list(CustomerSegment.objects.filter(analysis_run=active_run)) if active_run else []
    members_qs = (
        CustomerCluster.objects.filter(analysis_run=active_run).select_related("customer", "segment")
        if active_run
        else CustomerCluster.objects.none()
    )

    segment_filter = request.GET.get("segment") or ""
    q = (request.GET.get("q") or "").strip()
    if segment_filter.isdigit():
        members_qs = members_qs.filter(segment_id=int(segment_filter))
    if q:
        members_qs = members_qs.filter(
            Q(customer__customer_code__icontains=q) | Q(preferred_category__icontains=q)
        )

    paginator = Paginator(members_qs, 25)
    members_page = paginator.get_page(request.GET.get("page"))

    chart_payload = {
        "segments": [
            {
                "name": s.name,
                "count": s.customer_count,
                "avg_monetary": float(s.avg_monetary),
                "avg_frequency": s.avg_frequency,
                "avg_recency_days": s.avg_recency_days,
                "avg_basket_size": s.avg_basket_size,
                "color": s.color_hex,
            }
            for s in segments
        ]
    }

    return render(
        request,
        "customer_segmentation/index.html",
        {
            "form": form,
            "runs": runs,
            "active_run": active_run,
            "segments": segments,
            "members_page": members_page,
            "chart_payload_json": json.dumps(chart_payload),
            "filters": {"segment": segment_filter, "q": q},
        },
    )


@login_required
def export_segments_csv_view(request):
    run_id = request.GET.get("run")
    run = (
        AnalysisRun.objects.filter(pk=run_id, run_type=AnalysisRun.RunType.KMEANS).first()
        if run_id
        else AnalysisRun.objects.filter(run_type=AnalysisRun.RunType.KMEANS, status=AnalysisRun.Status.COMPLETED).first()
    )
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="basketiq_customer_segments.csv"'
    writer = csv.writer(response)
    writer.writerow(
        ["customer_id", "segment_name", "cluster_index", "recency_days", "frequency", "monetary", "avg_basket_size", "freq_per_month", "preferred_category"]
    )
    if run:
        for m in CustomerCluster.objects.filter(analysis_run=run).select_related("customer", "segment"):
            writer.writerow([
                m.customer.customer_code,
                m.segment.name,
                m.segment.cluster_index,
                m.recency_days,
                m.frequency,
                f"{m.monetary:.2f}",
                m.avg_basket_size,
                m.purchase_frequency_per_month,
                m.preferred_category,
            ])
    return response
