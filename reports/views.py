"""Views for Report Generation, Preview, and Local Download."""

from pathlib import Path

from django.conf import settings
from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from core.models import Store
from products.models import ProductCategory
from reports.models import GeneratedReport
from reports.services import generate_report_file


@login_required
def reports_index_view(request):
    if request.method == "POST":
        report_type = request.POST.get("report_type") or GeneratedReport.ReportType.COMPLETE_ANALYTICS
        export_format = request.POST.get("export_format") or GeneratedReport.ExportFormat.PDF
        custom_title = request.POST.get("title") or ""
        filters = {
            k: request.POST.get(k)
            for k in ["date_from", "date_to", "category", "store"]
            if request.POST.get(k)
        }
        report = generate_report_file(
            user=request.user,
            report_type=report_type,
            export_format=export_format,
            filters=filters,
            custom_title=custom_title,
            request=request,
        )
        messages.success(request, f"Generated '{report.title}' ({report.export_format.upper()}).")
        return redirect("reports:index")

    reports_list = GeneratedReport.objects.select_related("generated_by").all()[:40]
    return render(
        request,
        "reports/index.html",
        {
            "reports": reports_list,
            "report_types": GeneratedReport.ReportType.choices,
            "export_formats": GeneratedReport.ExportFormat.choices,
            "categories": ProductCategory.objects.all(),
            "stores": Store.objects.filter(is_active=True),
        },
    )


@login_required
def download_report_view(request, pk: int):
    report = get_object_or_404(GeneratedReport, pk=pk)
    full_path = Path(settings.MEDIA_ROOT) / report.file_path
    if not full_path.exists():
        raise Http404("Report file not found on local storage.")
    return FileResponse(open(full_path, "rb"), as_attachment=True, filename=full_path.name)


@login_required
@require_POST
def delete_report_view(request, pk: int):
    report = get_object_or_404(GeneratedReport, pk=pk)
    full_path = Path(settings.MEDIA_ROOT) / report.file_path
    if full_path.exists():
        full_path.unlink(missing_ok=True)
    report.delete()
    messages.info(request, "Generated report removed.")
    return redirect("reports:index")
