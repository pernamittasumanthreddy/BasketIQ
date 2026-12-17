"""Dataset ingestion, validation, cleaning, and database persistence services."""

from __future__ import annotations

import io
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from typing import Any

from django.conf import settings
from django.core.files.base import ContentFile
from django.db import transaction
from django.utils import timezone
from django.utils.text import slugify

from core.models import ActivityLog, AnalysisRun, Store
from core.services import log_activity
from datasets.models import Dataset, DatasetImport
from ml.preprocessing import (
    ALL_CANONICAL_COLUMNS,
    infer_column_mapping,
    read_csv_safely,
    validate_and_clean_transactions,
)
from ml.synthetic_data import generate_synthetic_transactions_csv
from products.models import Product, ProductCategory
from transactions.models import Customer, Transaction, TransactionItem


CATEGORY_PALETTE = [
    "#1b4332",
    "#2d6a4f",
    "#bc6c25",
    "#ca6702",
    "#52796f",
    "#6b705c",
    "#9b2226",
    "#40916c",
]


def create_uploaded_dataset(uploaded_file, name: str, description: str, user) -> Dataset:
    """Persist an uploaded CSV file and infer its initial column mapping."""
    raw_bytes = uploaded_file.read()
    df = read_csv_safely(raw_bytes)
    cols = list(df.columns)
    inferred = infer_column_mapping(cols)

    dataset = Dataset.objects.create(
        name=name.strip() or uploaded_file.name,
        description=description.strip(),
        source_type=Dataset.SourceType.UPLOADED,
        is_synthetic=False,
        original_filename=uploaded_file.name,
        row_count=len(df),
        detected_columns=cols,
        column_mapping=inferred,
        status=Dataset.Status.DRAFT,
        uploaded_by=user,
    )
    dataset.raw_file.save(uploaded_file.name, ContentFile(raw_bytes), save=True)
    log_activity(
        f"Uploaded dataset '{dataset.name}' ({dataset.row_count} rows)",
        module="datasets",
        user=user,
        details={"dataset_id": dataset.pk, "columns": cols},
    )
    return dataset


def preview_dataset(dataset: Dataset, limit: int = 20) -> dict[str, Any]:
    """Return raw CSV columns, preview rows, and current validation dry-run summary."""
    with dataset.raw_file.open("rb") as fh:
        df = read_csv_safely(fh.read())
    validation = validate_and_clean_transactions(df, dataset.column_mapping)
    preview_rows = df.head(limit).to_dict(orient="records")
    return {
        "columns": list(df.columns),
        "preview_rows": preview_rows,
        "validation_report": validation.to_report_dict(),
        "is_valid": validation.is_valid,
        "canonical_columns": ALL_CANONICAL_COLUMNS,
    }


def process_dataset_import(dataset: Dataset, user, request=None) -> DatasetImport:
    """Clean, validate, persist cleaned CSV, and load normalized records into the DB."""
    run = AnalysisRun.objects.create(
        run_type=AnalysisRun.RunType.DATASET_IMPORT,
        status=AnalysisRun.Status.RUNNING,
        triggered_by=user,
        dataset=dataset,
        parameters={"column_mapping": dataset.column_mapping},
    )
    import_rec = DatasetImport.objects.create(
        dataset=dataset,
        imported_by=user,
        status=DatasetImport.Status.PROCESSING,
    )
    started = timezone.now()

    try:
        with dataset.raw_file.open("rb") as fh:
            raw_df = read_csv_safely(fh.read())

        validation = validate_and_clean_transactions(raw_df, dataset.column_mapping)
        report_dict = validation.to_report_dict()

        if not validation.is_valid:
            dataset.status = Dataset.Status.FAILED
            dataset.row_count = validation.total_rows
            dataset.valid_row_count = validation.valid_rows
            dataset.invalid_row_count = validation.invalid_rows
            dataset.duplicate_row_count = validation.duplicate_rows
            dataset.save()

            import_rec.status = DatasetImport.Status.FAILED
            import_rec.total_rows = validation.total_rows
            import_rec.skipped_rows = validation.invalid_rows
            import_rec.validation_report = report_dict
            import_rec.error_message = "; ".join(validation.warnings) or "No valid rows found."
            import_rec.completed_at = timezone.now()
            import_rec.save()

            run.status = AnalysisRun.Status.FAILED
            run.error_message = import_rec.error_message
            run.completed_at = timezone.now()
            run.save()
            return import_rec

        cleaned_df = validation.cleaned_df
        csv_buf = io.StringIO()
        cleaned_df.to_csv(csv_buf, index=False)
        cleaned_filename = f"cleaned_{dataset.pk}_{Path(dataset.original_filename).stem}.csv"
        dataset.cleaned_file.save(cleaned_filename, ContentFile(csv_buf.getvalue().encode("utf-8")), save=False)

        inserted_txns = 0
        inserted_items = 0

        with transaction.atomic():
            # Upsert Stores
            store_cache: dict[str, Store] = {s.code: s for s in Store.objects.all()}
            unique_stores = cleaned_df[["store_code", "store_name"]].drop_duplicates()
            for _, srow in unique_stores.iterrows():
                code = srow["store_code"]
                if code not in store_cache:
                    store_cache[code] = Store.objects.create(code=code, name=srow["store_name"])

            # Upsert Categories
            cat_cache: dict[str, ProductCategory] = {c.name: c for c in ProductCategory.objects.all()}
            for idx, cat_name in enumerate(cleaned_df["category"].unique()):
                if cat_name not in cat_cache:
                    base_slug = slugify(cat_name) or f"cat-{idx}"
                    slug = base_slug
                    suffix = 1
                    while ProductCategory.objects.filter(slug=slug).exists():
                        slug = f"{base_slug}-{suffix}"
                        suffix += 1
                    cat_cache[cat_name] = ProductCategory.objects.create(
                        name=cat_name,
                        slug=slug,
                        display_color=CATEGORY_PALETTE[(len(cat_cache)) % len(CATEGORY_PALETTE)],
                    )

            # Upsert Products
            prod_cache: dict[str, Product] = {p.product_code: p for p in Product.objects.all()}
            prod_rows = cleaned_df.drop_duplicates(subset=["product_id"], keep="last")
            for _, prow in prod_rows.iterrows():
                pcode = prow["product_id"]
                if pcode not in prod_cache:
                    prod_cache[pcode] = Product.objects.create(
                        product_code=pcode,
                        name=prow["product_name"],
                        category=cat_cache[prow["category"]],
                        unit_price=Decimal(str(prow["unit_price"])),
                    )

            # Upsert Customers
            cust_cache: dict[str, Customer] = {c.customer_code: c for c in Customer.objects.all()}
            cust_dates = cleaned_df.groupby("customer_id")["transaction_date"].agg(["min", "max"]).reset_index()
            cust_store = cleaned_df.groupby("customer_id")["store_code"].first().to_dict()
            for _, crow in cust_dates.iterrows():
                ccode = crow["customer_id"]
                min_d = datetime.strptime(crow["min"], "%Y-%m-%d %H:%M:%S").date()
                max_d = datetime.strptime(crow["max"], "%Y-%m-%d %H:%M:%S").date()
                if ccode not in cust_cache:
                    cust_cache[ccode] = Customer.objects.create(
                        customer_code=ccode,
                        primary_store=store_cache.get(cust_store.get(ccode, "STR-01")),
                        first_purchase_date=min_d,
                        last_purchase_date=max_d,
                    )
                else:
                    cust_obj = cust_cache[ccode]
                    changed = False
                    if not cust_obj.first_purchase_date or min_d < cust_obj.first_purchase_date:
                        cust_obj.first_purchase_date = min_d
                        changed = True
                    if not cust_obj.last_purchase_date or max_d > cust_obj.last_purchase_date:
                        cust_obj.last_purchase_date = max_d
                        changed = True
                    if changed:
                        cust_obj.save(update_fields=["first_purchase_date", "last_purchase_date"])

            # Upsert Transactions and TransactionItems
            existing_txn_codes = set(
                Transaction.objects.filter(
                    transaction_code__in=cleaned_df["transaction_id"].unique().tolist()
                ).values_list("transaction_code", flat=True)
            )
            grouped = cleaned_df.groupby("transaction_id", sort=False)
            items_to_create: list[TransactionItem] = []

            for txn_code, grp in grouped:
                if txn_code in existing_txn_codes:
                    continue
                first_row = grp.iloc[0]
                dt = timezone.make_aware(datetime.strptime(first_row["transaction_date"], "%Y-%m-%d %H:%M:%S"))
                total_amt = Decimal(str(round(float(grp["total_price"].sum()), 2)))
                txn_obj = Transaction.objects.create(
                    transaction_code=txn_code,
                    customer=cust_cache[first_row["customer_id"]],
                    store=store_cache.get(first_row["store_code"]),
                    dataset=dataset,
                    transaction_date=dt,
                    total_amount=total_amt,
                    item_count=len(grp),
                    payment_method=first_row["payment_method"],
                )
                inserted_txns += 1
                for _, item_row in grp.iterrows():
                    items_to_create.append(
                        TransactionItem(
                            transaction=txn_obj,
                            product=prod_cache[item_row["product_id"]],
                            quantity=Decimal(str(item_row["quantity"])),
                            unit_price=Decimal(str(item_row["unit_price"])),
                            line_total=Decimal(str(item_row["total_price"])),
                        )
                    )

            if items_to_create:
                TransactionItem.objects.bulk_create(items_to_create, batch_size=500)
                inserted_items = len(items_to_create)

        dataset.row_count = validation.total_rows
        dataset.valid_row_count = validation.valid_rows
        dataset.invalid_row_count = validation.invalid_rows
        dataset.duplicate_row_count = validation.duplicate_rows
        dataset.status = Dataset.Status.PROCESSED
        dataset.save()

        has_warnings = validation.invalid_rows > 0 or validation.duplicate_rows > 0
        import_rec.status = (
            DatasetImport.Status.COMPLETED_WITH_WARNINGS if has_warnings else DatasetImport.Status.COMPLETED
        )
        import_rec.total_rows = validation.total_rows
        import_rec.inserted_transactions = inserted_txns
        import_rec.inserted_items = inserted_items
        import_rec.skipped_rows = validation.invalid_rows
        import_rec.validation_report = report_dict
        import_rec.completed_at = timezone.now()
        import_rec.save()

        duration_ms = int((timezone.now() - started).total_seconds() * 1000)
        run.status = AnalysisRun.Status.COMPLETED
        run.completed_at = timezone.now()
        run.duration_ms = duration_ms
        run.result_summary = {
            "inserted_transactions": inserted_txns,
            "inserted_items": inserted_items,
            "invalid_rows": validation.invalid_rows,
            "duplicate_rows": validation.duplicate_rows,
        }
        run.save()

        log_activity(
            f"Imported dataset '{dataset.name}': {inserted_txns} baskets, {inserted_items} items",
            module="datasets",
            user=user,
            severity=ActivityLog.Severity.WARNING if has_warnings else ActivityLog.Severity.INFO,
            details=run.result_summary,
            request=request,
        )
        return import_rec
    except Exception as exc:
        dataset.status = Dataset.Status.FAILED
        dataset.save(update_fields=["status", "updated_at"])
        import_rec.status = DatasetImport.Status.FAILED
        import_rec.error_message = str(exc)
        import_rec.completed_at = timezone.now()
        import_rec.save()
        run.status = AnalysisRun.Status.FAILED
        run.error_message = str(exc)
        run.completed_at = timezone.now()
        run.save()
        log_activity(
            f"Dataset import failed for '{dataset.name}': {exc}",
            module="datasets",
            user=user,
            severity=ActivityLog.Severity.ERROR,
            request=request,
        )
        return import_rec


def generate_and_ingest_synthetic_dataset(
    user,
    num_customers: int = 160,
    seed: int = 42,
    request=None,
) -> tuple[Dataset, DatasetImport]:
    """Generate a clearly-labeled synthetic CSV dataset and ingest it into the DB."""
    out_dir = Path(settings.MEDIA_ROOT) / "datasets" / "synthetic"
    out_dir.mkdir(parents=True, exist_ok=True)
    filename = f"synthetic_retail_baskets_seed{seed}_c{num_customers}.csv"
    out_path = out_dir / filename
    meta = generate_synthetic_transactions_csv(out_path, num_customers=num_customers, seed=seed)

    raw_bytes = out_path.read_bytes()
    df = read_csv_safely(raw_bytes)
    dataset = Dataset.objects.create(
        name=f"Synthetic Retail Dataset (Seed {seed}, {num_customers} Customers)",
        description=(
            "SYNTHETIC DATA: Reproducibly generated retail transaction history across 4 stores, "
            "6 grocery & household categories, and realistic co-purchase affinities."
        ),
        source_type=Dataset.SourceType.SYNTHETIC,
        is_synthetic=True,
        original_filename=filename,
        row_count=meta["total_rows"],
        detected_columns=list(df.columns),
        column_mapping=infer_column_mapping(list(df.columns)),
        status=Dataset.Status.DRAFT,
        uploaded_by=user,
    )
    dataset.raw_file.save(filename, ContentFile(raw_bytes), save=True)
    import_rec = process_dataset_import(dataset, user=user, request=request)
    return dataset, import_rec
