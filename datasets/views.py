"""Views for Dataset Studio: upload, map columns, preview, clean, ingest, generate synthetic data, export."""

import csv

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from core.services import get_setting_value, log_activity
from datasets.forms import DatasetUploadForm, SyntheticDatasetForm
from datasets.models import Dataset, DatasetImport
from datasets.services import (
    create_uploaded_dataset,
    generate_and_ingest_synthetic_dataset,
    preview_dataset,
    process_dataset_import,
)
from ml.preprocessing import ALL_CANONICAL_COLUMNS, REQUIRED_CANONICAL_COLUMNS


@login_required
def studio_view(request):
    upload_form = DatasetUploadForm(request.POST or None, request.FILES or None)
    synthetic_form = SyntheticDatasetForm()

    if request.method == "POST" and request.POST.get("action") == "upload":
        if upload_form.is_valid():
            try:
                ds = create_uploaded_dataset(
                    uploaded_file=upload_form.cleaned_data["csv_file"],
                    name=upload_form.cleaned_data["name"],
                    description=upload_form.cleaned_data["description"],
                    user=request.user,
                )
                messages.success(request, f"Dataset '{ds.name}' uploaded. Review column mapping and validate before importing.")
                return redirect("datasets:detail", pk=ds.pk)
            except Exception as exc:
                messages.error(request, f"Failed to parse CSV: {exc}")

    datasets_qs = Dataset.objects.select_related("uploaded_by").all()
    imports_qs = DatasetImport.objects.select_related("dataset", "imported_by").all()[:20]
    return render(
        request,
        "datasets/studio.html",
        {
            "upload_form": upload_form,
            "synthetic_form": synthetic_form,
            "datasets": datasets_qs,
            "imports": imports_qs,
        },
    )


@login_required
@require_POST
def generate_synthetic_view(request):
    form = SyntheticDatasetForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Invalid parameters for synthetic dataset generation.")
        return redirect("datasets:studio")
    ds, import_rec = generate_and_ingest_synthetic_dataset(
        user=request.user,
        num_customers=form.cleaned_data["num_customers"],
        seed=form.cleaned_data["seed"],
        request=request,
    )
    messages.success(
        request,
        f"Generated synthetic dataset '{ds.name}': {import_rec.inserted_transactions} baskets and "
        f"{import_rec.inserted_items} line items persisted.",
    )
    return redirect("datasets:detail", pk=ds.pk)


@login_required
def dataset_detail_view(request, pk: int):
    dataset = get_object_or_404(Dataset, pk=pk)

    if request.method == "POST":
        action = request.POST.get("action")
        if action == "save_mapping":
            new_mapping = {}
            for canonical in ALL_CANONICAL_COLUMNS:
                selected = (request.POST.get(f"map_{canonical}") or "").strip()
                if selected:
                    new_mapping[canonical] = selected
            dataset.column_mapping = new_mapping
            dataset.status = Dataset.Status.VALIDATED
            dataset.save(update_fields=["column_mapping", "status", "updated_at"])
            log_activity(
                f"Updated column mapping for '{dataset.name}'",
                module="datasets",
                user=request.user,
                details={"dataset_id": dataset.pk, "mapping": new_mapping},
                request=request,
            )
            messages.success(request, "Column mapping saved and dry-run validation refreshed.")
            return redirect("datasets:detail", pk=dataset.pk)

        if action == "process_import":
            import_rec = process_dataset_import(dataset, user=request.user, request=request)
            if import_rec.status == DatasetImport.Status.FAILED:
                messages.error(request, f"Import failed: {import_rec.error_message}")
            elif import_rec.status == DatasetImport.Status.COMPLETED_WITH_WARNINGS:
                messages.warning(
                    request,
                    f"Import completed with warnings: {import_rec.inserted_transactions} baskets saved, "
                    f"{import_rec.skipped_rows} invalid rows excluded.",
                )
            else:
                messages.success(
                    request,
                    f"Successfully imported {import_rec.inserted_transactions} baskets and {import_rec.inserted_items} items.",
                )
            return redirect("datasets:detail", pk=dataset.pk)

    preview = preview_dataset(dataset, limit=20)
    latest_import = dataset.imports.first()
    mapping_rows = [
        {
            "canonical": col,
            "required": col in REQUIRED_CANONICAL_COLUMNS,
            "mapped_to": dataset.column_mapping.get(col, ""),
        }
        for col in ALL_CANONICAL_COLUMNS
    ]

    can_delete = request.user.is_admin_role or bool(get_setting_value("allow_analyst_dataset_delete", False))
    return render(
        request,
        "datasets/detail.html",
        {
            "dataset": dataset,
            "preview": preview,
            "latest_import": latest_import,
            "mapping_rows": mapping_rows,
            "can_delete": can_delete,
        },
    )


@login_required
def download_template_view(request):
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="basketiq_transaction_template.csv"'
    writer = csv.writer(response)
    writer.writerow(ALL_CANONICAL_COLUMNS)
    writer.writerow(["TXN-9001", "CUST-101", "2026-11-01 10:15:00", "SKU-101", "Artisan Sourdough Bread", "Dairy & Bakery", "1", "5.50", "5.50", "STR-01", "Downtown Flagship", "Card"])
    writer.writerow(["TXN-9001", "CUST-101", "2026-11-01 10:15:00", "SKU-102", "Cultured Sea Salt Butter", "Dairy & Bakery", "1", "4.80", "4.80", "STR-01", "Downtown Flagship", "Card"])
    writer.writerow(["TXN-9002", "CUST-102", "2026-11-01 11:40:00", "SKU-301", "Ethiopian Roast Coffee", "Pantry & Beverages", "2", "12.90", "25.80", "STR-02", "Westside Market", "Mobile Pay"])
    return response


@login_required
def download_cleaned_dataset_view(request, pk: int):
    dataset = get_object_or_404(Dataset, pk=pk)
    if not dataset.cleaned_file:
        messages.error(request, "Cleaned CSV is available after processing the dataset.")
        return redirect("datasets:detail", pk=pk)
    with dataset.cleaned_file.open("rb") as fh:
        response = HttpResponse(fh.read(), content_type="text/csv")
    response["Content-Disposition"] = f'attachment; filename="cleaned_{dataset.pk}.csv"'
    return response


@login_required
@require_POST
def delete_dataset_view(request, pk: int):
    dataset = get_object_or_404(Dataset, pk=pk)
    can_delete = request.user.is_admin_role or bool(get_setting_value("allow_analyst_dataset_delete", False))
    if not can_delete and dataset.uploaded_by_id != request.user.id:
        raise PermissionDenied("You do not have permission to delete this dataset.")
    name = dataset.name
    dataset.delete()
    log_activity(f"Deleted dataset '{name}'", module="datasets", user=request.user, request=request)
    messages.success(request, f"Dataset '{name}' and its associated transaction records were deleted.")
    return redirect("datasets:studio")
