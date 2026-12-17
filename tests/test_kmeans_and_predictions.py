"""Automated tests for K-Means RFM segmentation and leakage-free temporal predictions."""

import pandas as pd
import pytest
from django.urls import reverse

from accounts.models import User
from customer_segmentation.models import CustomerCluster, CustomerSegment
from customer_segmentation.services import execute_kmeans_segmentation
from datasets.services import generate_and_ingest_synthetic_dataset
from ml.prediction_engine import train_and_predict_patterns
from predictions.models import MLModelVersion, Prediction
from predictions.services import execute_prediction_pipeline


@pytest.mark.django_db
def test_kmeans_segmentation_and_csv_export(client, tmp_path, settings):
    settings.MEDIA_ROOT = str(tmp_path)
    user = User.objects.create_user(username="km_user", email="km@basketiq.local", password="StrongPassword!2026")
    generate_and_ingest_synthetic_dataset(user, num_customers=70, seed=42)

    run, res = execute_kmeans_segmentation(user, n_clusters=4)
    assert res["n_clusters"] == 4
    assert res["silhouette_score"] is not None
    assert CustomerSegment.objects.filter(analysis_run=run).count() == 4
    assert CustomerCluster.objects.filter(analysis_run=run).count() == 70

    client.force_login(user)
    resp = client.get(reverse("customer_segmentation:index"))
    assert resp.status_code == 200
    csv_resp = client.get(reverse("customer_segmentation:export_csv"))
    assert csv_resp.status_code == 200
    assert b"segment_name" in csv_resp.content


def test_prediction_engine_rejects_insufficient_temporal_span():
    txns = pd.DataFrame(
        [
            {"transaction_id": i, "customer_id": i % 5, "transaction_date": "2026-12-01 10:00:00", "total_amount": 25.0, "item_count": 3}
            for i in range(25)
        ]
    )
    items = pd.DataFrame([{"transaction_id": i, "customer_id": i % 5, "category": "Bakery"} for i in range(25)])
    res = train_and_predict_patterns(txns, items)
    assert res["sufficient_data"] is False
    assert "days" in res["message"].lower()


@pytest.mark.django_db
def test_temporal_prediction_pipeline_end_to_end(client, tmp_path, settings):
    settings.MEDIA_ROOT = str(tmp_path)
    user = User.objects.create_user(username="pr_user", email="pr@basketiq.local", password="StrongPassword!2026")
    generate_and_ingest_synthetic_dataset(user, num_customers=90, seed=42)

    run, res = execute_prediction_pipeline(user, algorithm="LogisticRegression")
    assert res["sufficient_data"] is True
    assert MLModelVersion.objects.filter(analysis_run=run, is_active=True).exists()
    assert Prediction.objects.count() == 90

    mv = MLModelVersion.objects.get(analysis_run=run, model_name="repeat_purchase")
    assert "accuracy" in mv.metrics
    assert "confusion_matrix" in mv.metrics

    client.force_login(user)
    resp = client.get(reverse("predictions:index"))
    assert resp.status_code == 200
    csv_resp = client.get(reverse("predictions:export_csv"))
    assert csv_resp.status_code == 200
    assert b"repeat_purchase_probability" in csv_resp.content
