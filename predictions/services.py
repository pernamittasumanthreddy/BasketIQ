"""Service layer connecting DB transactions to temporal purchase pattern predictions."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd
from django.conf import settings
from django.db import transaction
from django.utils import timezone

from core.models import ActivityLog, AnalysisRun
from core.services import log_activity
from ml.prediction_engine import train_and_predict_patterns
from predictions.models import MLModelVersion, Prediction
from transactions.models import Transaction, TransactionItem


def execute_prediction_pipeline(
    user,
    algorithm: str = "RandomForestClassifier",
    dataset_id: int | None = None,
    store_id: int | None = None,
    request=None,
) -> tuple[AnalysisRun, dict[str, Any]]:
    """Run leakage-free temporal training & scoring and persist MLModelVersion + Prediction rows."""
    started = timezone.now()
    run = AnalysisRun.objects.create(
        run_type=AnalysisRun.RunType.PREDICTION,
        status=AnalysisRun.Status.RUNNING,
        triggered_by=user,
        dataset_id=dataset_id,
        parameters={"algorithm": algorithm, "store_id": store_id},
    )

    try:
        txn_qs = Transaction.objects.filter(customer__isnull=False)
        if dataset_id:
            txn_qs = txn_qs.filter(dataset_id=dataset_id)
        if store_id:
            txn_qs = txn_qs.filter(store_id=store_id)

        txn_rows = list(
            txn_qs.values("id", "customer_id", "transaction_date", "total_amount", "item_count")
        )
        if not txn_rows:
            res = {
                "sufficient_data": False,
                "message": "No customer transactions available in the database. Import a dataset first.",
            }
            run.status = AnalysisRun.Status.COMPLETED
            run.completed_at = timezone.now()
            run.result_summary = res
            run.save()
            return run, res

        txns_df = pd.DataFrame(txn_rows).rename(columns={"id": "transaction_id"})
        item_rows = list(
            TransactionItem.objects.filter(transaction_id__in=txns_df["transaction_id"].tolist())
            .values("transaction_id", "transaction__customer_id", "product__category__name")
        )
        items_df = pd.DataFrame(item_rows).rename(
            columns={"transaction__customer_id": "customer_id", "product__category__name": "category"}
        )

        version_tag = f"v{run.pk}"
        artifact_dir = Path(settings.BASE_DIR) / "ml_artifacts" / f"run_{run.pk}"
        result = train_and_predict_patterns(
            txns_df=txns_df,
            items_df=items_df,
            algorithm=algorithm,
            artifact_dir=artifact_dir,
            version_tag=version_tag,
        )

        if not result.get("sufficient_data"):
            run.status = AnalysisRun.Status.COMPLETED
            run.completed_at = timezone.now()
            run.result_summary = {"sufficient_data": False, "message": result["message"]}
            run.save()
            return run, result

        with transaction.atomic():
            # Deactivate previous active versions
            MLModelVersion.objects.filter(is_active=True).update(is_active=False)

            primary_model = None
            for model_key, info in result["models"].items():
                algo_name = "RandomForestRegressor" if model_key == "purchase_frequency" else algorithm
                mv = MLModelVersion.objects.create(
                    model_name=model_key,
                    algorithm=algo_name,
                    version=version_tag,
                    analysis_run=run,
                    train_size=result["train_size"],
                    test_size=result["test_size"],
                    cutoff_date=result["cutoff_date"],
                    metrics=info["metrics"],
                    feature_importance=info["feature_importance"],
                    artifact_path=info["artifact_path"],
                    is_active=True,
                    limitations_note=result["limitations_note"],
                )
                if model_key == "repeat_purchase":
                    primary_model = mv

            Prediction.objects.bulk_create(
                [
                    Prediction(
                        model_version=primary_model,
                        customer_id=int(p["customer_id"]),
                        repeat_purchase_probability=p["repeat_purchase_probability"],
                        predicted_frequency_30d=p["predicted_frequency_30d"],
                        predicted_top_category=p["predicted_top_category"],
                        category_probabilities=p["category_probabilities"],
                        declining_activity_probability=p["declining_activity_probability"],
                        activity_trend=p["activity_trend"],
                    )
                    for p in result["predictions"]
                ],
                batch_size=500,
            )

        run.status = AnalysisRun.Status.COMPLETED
        run.completed_at = timezone.now()
        run.duration_ms = int((run.completed_at - started).total_seconds() * 1000)
        run.result_summary = {
            "sufficient_data": True,
            "cutoff_date": result["cutoff_date"].isoformat(),
            "train_size": result["train_size"],
            "test_size": result["test_size"],
            "scored_customers": len(result["predictions"]),
            "repeat_metrics": result["models"]["repeat_purchase"]["metrics"],
            "message": result["message"],
        }
        run.save()

        log_activity(
            f"Trained temporal prediction models ({algorithm}, cutoff {result['cutoff_date']}) for {len(result['predictions'])} customers",
            module="predictions",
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
            f"Prediction pipeline failed: {exc}",
            module="predictions",
            user=user,
            severity=ActivityLog.Severity.ERROR,
            request=request,
        )
        raise
