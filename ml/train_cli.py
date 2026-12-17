"""Standalone offline ML training CLI script for BasketIQ.

Runs CSV validation, Mlxtend Apriori, K-Means RFM clustering, and temporal
prediction training directly from a CSV file without requiring a web server.
"""

from __future__ import annotations

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import pandas as pd

from ml.apriori_engine import AprioriConfig, run_apriori_pipeline
from ml.prediction_engine import train_and_predict_patterns
from ml.preprocessing import read_csv_safely, validate_and_clean_transactions
from ml.segmentation_engine import run_kmeans_segmentation


def run_offline_pipeline(
    csv_path: str | Path,
    min_support: float = 0.03,
    min_confidence: float = 0.30,
    min_lift: float = 1.10,
    n_clusters: int = 4,
    algorithm: str = "RandomForestClassifier",
    artifact_dir: str | Path = "ml_artifacts/cli",
) -> dict:
    """Execute end-to-end preprocessing, Apriori, K-Means, and prediction training."""
    raw_df = read_csv_safely(csv_path)
    validation = validate_and_clean_transactions(raw_df)
    if not validation.is_valid:
        raise ValueError(f"CSV validation failed: {validation.warnings}")

    df = validation.cleaned_df.copy()
    df["transaction_date"] = pd.to_datetime(df["transaction_date"])

    # Apriori baskets
    baskets_map: dict[str, list[str]] = defaultdict(list)
    name_lookup: dict[str, str] = {}
    for _, row in df.iterrows():
        baskets_map[row["transaction_id"]].append(row["product_id"])
        name_lookup[row["product_id"]] = row["product_name"]

    ap_res = run_apriori_pipeline(
        list(baskets_map.values()),
        name_lookup,
        AprioriConfig(min_support=min_support, min_confidence=min_confidence, min_lift=min_lift),
    )

    # K-Means customer RFM table
    max_dt = df["transaction_date"].max()
    cust_rows = []
    for cid, grp in df.groupby("customer_id"):
        txn_grp = grp.groupby("transaction_id").agg(
            txn_dt=("transaction_date", "first"),
            spend=("total_price", "sum"),
            items=("product_id", "count"),
        )
        freq = len(txn_grp)
        recency = max(0.0, (max_dt - txn_grp["txn_dt"].max()).total_seconds() / 86400.0)
        span_m = max(1.0, ((max_dt - txn_grp["txn_dt"].min()).total_seconds() / 86400.0) / 30.0)
        cat_counts = Counter(grp["category"].tolist())
        pref_cat = grp.groupby("category")["total_price"].sum().idxmax()
        cust_rows.append(
            {
                "customer_pk": cid,
                "customer_code": cid,
                "recency_days": round(recency, 2),
                "frequency": freq,
                "monetary": round(float(txn_grp["spend"].sum()), 2),
                "avg_basket_size": round(float(txn_grp["items"].mean()), 2),
                "purchase_frequency_per_month": round(freq / span_m, 3),
                "category_diversity": len(cat_counts),
                "preferred_category": pref_cat,
            }
        )
    km_res = run_kmeans_segmentation(pd.DataFrame(cust_rows), n_clusters=n_clusters)

    # Temporal predictions
    txns_df = (
        df.groupby("transaction_id", as_index=False)
        .agg(
            customer_id=("customer_id", "first"),
            transaction_date=("transaction_date", "first"),
            total_amount=("total_price", "sum"),
            item_count=("product_id", "count"),
        )
    )
    items_df = df[["transaction_id", "customer_id", "category"]].copy()
    pred_res = train_and_predict_patterns(
        txns_df=txns_df,
        items_df=items_df,
        algorithm=algorithm,
        artifact_dir=artifact_dir,
        version_tag="cli",
    )

    return {
        "validation": validation.to_report_dict(),
        "apriori": {
            "total_baskets": ap_res["total_baskets"],
            "itemsets": len(ap_res["frequent_itemsets"]),
            "rules": len(ap_res["association_rules"]),
        },
        "kmeans": {
            "n_clusters": km_res.get("n_clusters"),
            "silhouette_score": km_res.get("silhouette_score"),
        },
        "predictions": {
            "sufficient_data": pred_res.get("sufficient_data"),
            "repeat_metrics": pred_res.get("models", {}).get("repeat_purchase", {}).get("metrics"),
        },
    }


def main():
    parser = argparse.ArgumentParser(description="BasketIQ offline ML pipeline trainer")
    parser.add_argument("csv_path", help="Path to transaction CSV file")
    parser.add_argument("--min-support", type=float, default=0.03)
    parser.add_argument("--min-confidence", type=float, default=0.30)
    parser.add_argument("--min-lift", type=float, default=1.10)
    parser.add_argument("--clusters", type=int, default=4)
    parser.add_argument("--algorithm", default="RandomForestClassifier")
    args = parser.parse_args()

    summary = run_offline_pipeline(
        csv_path=args.csv_path,
        min_support=args.min_support,
        min_confidence=args.min_confidence,
        min_lift=args.min_lift,
        n_clusters=args.clusters,
        algorithm=args.algorithm,
    )
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
