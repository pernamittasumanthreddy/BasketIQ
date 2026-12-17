"""Service layer for RFM feature extraction and K-Means customer segmentation persistence."""

from __future__ import annotations

from collections import Counter, defaultdict
from decimal import Decimal
from typing import Any

import pandas as pd
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from core.models import ActivityLog, AnalysisRun
from core.services import log_activity
from customer_segmentation.models import CustomerCluster, CustomerSegment
from ml.segmentation_engine import run_kmeans_segmentation
from transactions.models import Customer, Transaction, TransactionItem


def build_customer_feature_dataframe(
    dataset_id: int | None = None,
    store_id: int | None = None,
) -> pd.DataFrame:
    """Compute customer-level RFM, basket size, purchase rate, and category preference features."""
    txn_qs = Transaction.objects.select_related("customer").filter(customer__isnull=False)
    if dataset_id:
        txn_qs = txn_qs.filter(dataset_id=dataset_id)
    if store_id:
        txn_qs = txn_qs.filter(store_id=store_id)

    max_dt = txn_qs.aggregate(mx=Max("transaction_date"))["mx"]
    if not max_dt:
        return pd.DataFrame()

    txn_rows = list(
        txn_qs.values("id", "customer_id", "customer__customer_code", "transaction_date", "total_amount", "item_count")
    )
    if not txn_rows:
        return pd.DataFrame()

    txn_ids = [r["id"] for r in txn_rows]
    item_rows = list(
        TransactionItem.objects.filter(transaction_id__in=txn_ids)
        .values_list("transaction__customer_id", "product__category__name", "line_total")
    )

    cust_cats: dict[int, Counter] = defaultdict(Counter)
    cust_cat_spend: dict[int, defaultdict] = defaultdict(lambda: defaultdict(float))
    for cid, cat_name, line_total in item_rows:
        cust_cats[cid][cat_name] += 1
        cust_cat_spend[cid][cat_name] += float(line_total)

    cust_txns: dict[int, list[dict]] = defaultdict(list)
    for r in txn_rows:
        cust_txns[r["customer_id"]].append(r)

    records = []
    for cid, tlist in cust_txns.items():
        dates = [t["transaction_date"] for t in tlist]
        last_dt = max(dates)
        first_dt = min(dates)
        recency_days = max(0.0, (max_dt - last_dt).total_seconds() / 86400.0)
        frequency = len(tlist)
        monetary = sum(float(t["total_amount"]) for t in tlist)
        avg_basket_size = sum(int(t["item_count"]) for t in tlist) / frequency
        span_months = max(1.0, ((max_dt - first_dt).total_seconds() / 86400.0) / 30.0)
        freq_per_month = frequency / span_months
        cat_counts = cust_cats.get(cid, Counter())
        preferred_cat = (
            max(cust_cat_spend[cid].items(), key=lambda x: x[1])[0]
            if cust_cat_spend.get(cid)
            else "General"
        )
        records.append(
            {
                "customer_pk": cid,
                "customer_code": tlist[0]["customer__customer_code"],
                "recency_days": round(recency_days, 2),
                "frequency": frequency,
                "monetary": round(monetary, 2),
                "avg_basket_size": round(avg_basket_size, 2),
                "purchase_frequency_per_month": round(freq_per_month, 3),
                "category_diversity": len(cat_counts),
                "preferred_category": preferred_cat,
            }
        )
    return pd.DataFrame(records)


def execute_kmeans_segmentation(
    user,
    n_clusters: int = 4,
    dataset_id: int | None = None,
    store_id: int | None = None,
    request=None,
) -> tuple[AnalysisRun, dict[str, Any]]:
    """Run K-Means segmentation and persist CustomerSegment & CustomerCluster records."""
    started = timezone.now()
    run = AnalysisRun.objects.create(
        run_type=AnalysisRun.RunType.KMEANS,
        status=AnalysisRun.Status.RUNNING,
        triggered_by=user,
        dataset_id=dataset_id,
        parameters={"n_clusters": n_clusters, "store_id": store_id},
    )

    try:
        df = build_customer_feature_dataframe(dataset_id=dataset_id, store_id=store_id)
        result = run_kmeans_segmentation(df, n_clusters=n_clusters)

        if not result["segments"]:
            run.status = AnalysisRun.Status.COMPLETED
            run.completed_at = timezone.now()
            run.result_summary = {"message": result["message"], "total_customers": 0}
            run.save()
            return run, result

        with transaction.atomic():
            seg_map: dict[int, CustomerSegment] = {}
            for seg in result["segments"]:
                seg_obj = CustomerSegment.objects.create(
                    analysis_run=run,
                    cluster_index=seg["cluster_index"],
                    name=seg["name"],
                    description=seg["description"],
                    customer_count=seg["customer_count"],
                    avg_recency_days=seg["avg_recency_days"],
                    avg_frequency=seg["avg_frequency"],
                    avg_monetary=Decimal(str(seg["avg_monetary"])),
                    avg_basket_size=seg["avg_basket_size"],
                    top_categories=seg["top_categories"],
                    color_hex=seg["color_hex"],
                )
                seg_map[seg["cluster_index"]] = seg_obj

            CustomerCluster.objects.bulk_create(
                [
                    CustomerCluster(
                        analysis_run=run,
                        customer_id=int(row["customer_pk"]),
                        segment=seg_map[int(row["cluster_index"])],
                        recency_days=float(row["recency_days"]),
                        frequency=int(row["frequency"]),
                        monetary=Decimal(str(row["monetary"])),
                        avg_basket_size=float(row["avg_basket_size"]),
                        purchase_frequency_per_month=float(row["purchase_frequency_per_month"]),
                        preferred_category=str(row["preferred_category"]),
                        distance_to_centroid=float(row["distance_to_centroid"]),
                    )
                    for row in result["assignments"]
                ],
                batch_size=500,
            )

        run.status = AnalysisRun.Status.COMPLETED
        run.completed_at = timezone.now()
        run.duration_ms = int((run.completed_at - started).total_seconds() * 1000)
        run.result_summary = {
            "total_customers": result["total_customers"],
            "n_clusters": result["n_clusters"],
            "silhouette_score": result["silhouette_score"],
            "message": result["message"],
        }
        run.save()

        log_activity(
            f"K-Means grouped {result['total_customers']} customers into {result['n_clusters']} segments",
            module="customer_segmentation",
            user=user,
            details=run.result_summary,
            request=request,
        )
        return run, result
    except Exception as exc:
        run.status = AnalysisRun.Status.FAILED
        run.error_message = str(exc)
        run.completed_at = timezone.now()
        run.save()
        log_activity(
            f"K-Means segmentation failed: {exc}",
            module="customer_segmentation",
            user=user,
            severity=ActivityLog.Severity.ERROR,
            request=request,
        )
        raise
