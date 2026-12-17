"""Scikit-learn StandardScaler + K-Means RFM customer segmentation engine."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd
from sklearn.cluster import KMeans
from sklearn.metrics import silhouette_score
from sklearn.preprocessing import StandardScaler

SEGMENT_PALETTE = [
    "#1b4332",
    "#2d6a4f",
    "#bc6c25",
    "#ca6702",
    "#52796f",
    "#9b2226",
    "#6b705c",
    "#40916c",
]


def _characterize_cluster(
    cluster_stats: dict[str, Any],
    pop_stats: dict[str, float],
    used_names: set[str],
) -> tuple[str, str]:
    """Derive an evidence-based segment name and explanation from cluster centroid statistics."""
    rec = cluster_stats["avg_recency_days"]
    freq = cluster_stats["avg_frequency"]
    mon = cluster_stats["avg_monetary"]
    bsk = cluster_stats["avg_basket_size"]

    med_rec = pop_stats["median_recency"]
    med_freq = pop_stats["median_frequency"]
    med_mon = pop_stats["median_monetary"]
    p75_mon = pop_stats["p75_monetary"]
    p75_rec = pop_stats["p75_recency"]

    if mon >= p75_mon and freq >= med_freq and rec <= med_rec:
        base_name = "High-Value Champions"
        rationale = "Top-quartile spend combined with above-median order frequency and recent activity."
    elif freq >= med_freq and rec <= med_rec:
        base_name = "Loyal Frequent Shoppers"
        rationale = "Consistent above-median purchase frequency with recent store visits."
    elif rec <= max(30.0, med_rec * 0.6) and freq < med_freq:
        base_name = "New & Emerging Buyers"
        rationale = "Recently active shoppers with low cumulative order count so far."
    elif rec >= p75_rec and freq >= med_freq:
        base_name = "At-Risk Historical Regulars"
        rationale = "Previously frequent shoppers whose days since last purchase now exceed the 75th percentile."
    elif rec >= p75_rec and mon < med_mon:
        base_name = "Inactive / Lapsed Shoppers"
        rationale = "Long time since last purchase paired with below-median cumulative spend."
    else:
        base_name = "Regular Balanced Shoppers"
        rationale = "Moderate recency, frequency, and basket spend near population medians."

    name = base_name
    suffix = 2
    while name in used_names:
        name = f"{base_name} ({suffix})"
        suffix += 1
    used_names.add(name)

    top_cats = ", ".join(cluster_stats["top_categories"][:3]) or "Mixed Categories"
    description = (
        f"{rationale} Calculated cluster averages: {rec:.1f} days recency, "
        f"{freq:.1f} baskets, ${mon:,.2f} spend, {bsk:.1f} items/basket. "
        f"Leading categories: {top_cats}."
    )
    return name, description


def run_kmeans_segmentation(
    customer_df: pd.DataFrame,
    n_clusters: int = 4,
    random_state: int = 42,
) -> dict[str, Any]:
    """Scale customer RFM & behavioral features and fit K-Means clustering."""
    if customer_df.empty or len(customer_df) < 3:
        return {
            "segments": [],
            "assignments": [],
            "silhouette_score": None,
            "message": "At least 3 customers with transaction history are required for K-Means clustering.",
        }

    k = max(2, min(int(n_clusters), len(customer_df) - 1, 8))

    feature_cols = [
        "recency_days",
        "frequency",
        "monetary",
        "avg_basket_size",
        "purchase_frequency_per_month",
        "category_diversity",
    ]
    X = customer_df[feature_cols].astype(float).values
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)

    model = KMeans(n_clusters=k, n_init=20, random_state=random_state)
    labels = model.fit_predict(X_scaled)
    distances = np.linalg.norm(X_scaled - model.cluster_centers_[labels], axis=1)

    sil_score = None
    if k >= 2 and len(customer_df) > k and len(set(labels)) > 1:
        sil_score = round(float(silhouette_score(X_scaled, labels)), 4)

    work = customer_df.copy()
    work["cluster_index"] = labels
    work["distance_to_centroid"] = np.round(distances, 4)

    pop_stats = {
        "median_recency": float(work["recency_days"].median()),
        "p75_recency": float(work["recency_days"].quantile(0.75)),
        "median_frequency": float(work["frequency"].median()),
        "median_monetary": float(work["monetary"].median()),
        "p75_monetary": float(work["monetary"].quantile(0.75)),
    }

    used_names: set[str] = set()
    segments = []
    # Sort clusters by descending avg monetary so palette/ordering is deterministic and intuitive
    cluster_order = (
        work.groupby("cluster_index")["monetary"]
        .mean()
        .sort_values(ascending=False)
        .index.tolist()
    )

    for rank_idx, c_idx in enumerate(cluster_order):
        sub = work[work["cluster_index"] == c_idx]
        top_cats = sub["preferred_category"].value_counts().head(3).index.tolist()
        stats = {
            "cluster_index": int(c_idx),
            "customer_count": int(len(sub)),
            "avg_recency_days": round(float(sub["recency_days"].mean()), 2),
            "avg_frequency": round(float(sub["frequency"].mean()), 2),
            "avg_monetary": round(float(sub["monetary"].mean()), 2),
            "avg_basket_size": round(float(sub["avg_basket_size"].mean()), 2),
            "top_categories": top_cats,
        }
        seg_name, seg_desc = _characterize_cluster(stats, pop_stats, used_names)
        segments.append(
            {
                **stats,
                "name": seg_name,
                "description": seg_desc,
                "color_hex": SEGMENT_PALETTE[rank_idx % len(SEGMENT_PALETTE)],
            }
        )

    assignments = work.to_dict(orient="records")
    return {
        "segments": segments,
        "assignments": assignments,
        "silhouette_score": sil_score,
        "n_clusters": k,
        "total_customers": len(work),
        "message": f"K-Means clustering grouped {len(work)} customers into {k} statistical segments.",
    }
