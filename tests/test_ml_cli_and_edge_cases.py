"""Tests for standalone ML training CLI and small-dataset boundary guards."""

import pandas as pd

from ml.apriori_engine import run_apriori_pipeline
from ml.segmentation_engine import run_kmeans_segmentation
from ml.train_cli import run_offline_pipeline


def test_offline_ml_cli_pipeline(tmp_path):
    summary = run_offline_pipeline(
        csv_path="sample_datasets/synthetic_retail_transactions_seed42.csv",
        min_support=0.04,
        min_confidence=0.35,
        min_lift=1.20,
        n_clusters=4,
        algorithm="LogisticRegression",
        artifact_dir=tmp_path / "cli_artifacts",
    )
    assert summary["apriori"]["total_baskets"] > 1000
    assert summary["apriori"]["rules"] > 10
    assert summary["kmeans"]["n_clusters"] == 4
    assert summary["predictions"]["sufficient_data"] is True


def test_ml_boundary_guards_handle_minimal_inputs():
    ap = run_apriori_pipeline([["SKU-1"]], {"SKU-1": "Solo Item"})
    assert ap["association_rules"] == []
    assert "At least 2" in ap["message"]

    km = run_kmeans_segmentation(pd.DataFrame([{"recency_days": 1, "frequency": 1, "monetary": 10, "avg_basket_size": 1, "purchase_frequency_per_month": 1, "category_diversity": 1, "preferred_category": "A"}]))
    assert km["segments"] == []
    assert "At least 3" in km["message"]
