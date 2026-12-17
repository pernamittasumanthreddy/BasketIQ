"""Temporal leakage-free predictive ML pipelines for BasketIQ.

Builds historical feature snapshots strictly prior to a date cutoff and evaluates
targets strictly after the cutoff before scoring current customer behavior.
"""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import timedelta
from pathlib import Path
from typing import Any

import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingClassifier, RandomForestClassifier, RandomForestRegressor
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    mean_absolute_error,
    precision_score,
    r2_score,
    recall_score,
    roc_auc_score,
    root_mean_squared_error,
)
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

FEATURE_COLUMNS = [
    "recency_days",
    "frequency",
    "monetary",
    "avg_basket_size",
    "avg_basket_value",
    "category_diversity",
    "tenure_days",
    "recent_30d_orders",
    "prior_60d_orders",
]

LIMITATIONS_DISCLAIMER = (
    "Predictions represent probabilistic statistical estimates derived from historical transaction cadence. "
    "They indicate likelihoods rather than deterministic knowledge of what any individual customer will buy next."
)


def _build_window_features(
    txns_df: pd.DataFrame,
    items_df: pd.DataFrame,
    as_of_date: pd.Timestamp,
) -> pd.DataFrame:
    """Compute customer feature rows strictly using transactions <= as_of_date."""
    sub_txns = txns_df[txns_df["transaction_date"] <= as_of_date]
    if sub_txns.empty:
        return pd.DataFrame()

    sub_items = items_df[items_df["transaction_id"].isin(sub_txns["transaction_id"])]
    cat_div = sub_items.groupby("customer_id")["category"].nunique().to_dict()

    recent_cut = as_of_date - timedelta(days=30)
    prior_cut = as_of_date - timedelta(days=90)

    rows = []
    for cid, grp in sub_txns.groupby("customer_id"):
        last_dt = grp["transaction_date"].max()
        first_dt = grp["transaction_date"].min()
        freq = int(len(grp))
        monetary = float(grp["total_amount"].sum())
        avg_bsk_size = float(grp["item_count"].mean())
        avg_bsk_val = monetary / freq if freq else 0.0
        recency = max(0.0, (as_of_date - last_dt).total_seconds() / 86400.0)
        tenure = max(1.0, (as_of_date - first_dt).total_seconds() / 86400.0)
        recent_30 = int((grp["transaction_date"] > recent_cut).sum())
        prior_60 = int(((grp["transaction_date"] > prior_cut) & (grp["transaction_date"] <= recent_cut)).sum())
        rows.append(
            {
                "customer_id": cid,
                "recency_days": round(recency, 2),
                "frequency": freq,
                "monetary": round(monetary, 2),
                "avg_basket_size": round(avg_bsk_size, 2),
                "avg_basket_value": round(avg_bsk_val, 2),
                "category_diversity": int(cat_div.get(cid, 1)),
                "tenure_days": round(tenure, 2),
                "recent_30d_orders": recent_30,
                "prior_60d_orders": prior_60,
            }
        )
    return pd.DataFrame(rows)


def _make_classifier(algorithm: str):
    if algorithm == "LogisticRegression":
        return Pipeline([("scaler", StandardScaler()), ("clf", LogisticRegression(max_iter=1000, random_state=42))])
    if algorithm == "GradientBoostingClassifier":
        return GradientBoostingClassifier(n_estimators=80, max_depth=3, random_state=42)
    return RandomForestClassifier(n_estimators=120, max_depth=8, random_state=42)


def _extract_feature_importance(model, feature_names: list[str]) -> list[dict[str, Any]]:
    estimator = model.named_steps["clf"] if isinstance(model, Pipeline) else model
    if hasattr(estimator, "feature_importances_"):
        raw = estimator.feature_importances_
    elif hasattr(estimator, "coef_"):
        coef = np.asarray(estimator.coef_)
        raw = np.mean(np.abs(coef), axis=0) if coef.ndim > 1 else np.abs(coef)
    else:
        return []
    total = float(np.sum(raw)) or 1.0
    items = [
        {"feature": name, "importance": round(float(val) / total, 4)}
        for name, val in zip(feature_names, raw)
    ]
    items.sort(key=lambda x: -x["importance"])
    return items


def _evaluate_binary_classifier(y_true, y_pred, y_prob) -> dict[str, Any]:
    cm = confusion_matrix(y_true, y_pred, labels=[0, 1]).tolist()
    roc_auc = None
    if len(set(y_true)) > 1 and y_prob is not None:
        roc_auc = round(float(roc_auc_score(y_true, y_prob)), 4)
    return {
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1_score": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "roc_auc": roc_auc,
        "confusion_matrix": cm,
        "labels": ["No", "Yes"],
    }


def train_and_predict_patterns(
    txns_df: pd.DataFrame,
    items_df: pd.DataFrame,
    algorithm: str = "RandomForestClassifier",
    artifact_dir: str | Path = "ml_artifacts",
    version_tag: str = "v1",
) -> dict[str, Any]:
    """Train temporal predictive models without data leakage and score current customers."""
    if txns_df.empty or len(txns_df) < 20:
        return {
            "sufficient_data": False,
            "message": "Insufficient transaction history (at least 20 baskets required) to train predictive models.",
        }

    txns_df = txns_df.copy()
    txns_df["transaction_date"] = pd.to_datetime(txns_df["transaction_date"])
    min_dt = txns_df["transaction_date"].min()
    max_dt = txns_df["transaction_date"].max()
    span_days = (max_dt - min_dt).total_seconds() / 86400.0

    if span_days < 30:
        return {
            "sufficient_data": False,
            "message": (
                f"Transaction history spans only {span_days:.1f} days. At least 30 days of temporal history "
                "are required to build a leakage-free train/target cutoff."
            ),
        }

    cutoff_dt = min_dt + timedelta(days=span_days * 0.67)
    future_days = max(1.0, (max_dt - cutoff_dt).total_seconds() / 86400.0)

    obs_features = _build_window_features(txns_df, items_df, cutoff_dt)
    if len(obs_features) < 20:
        return {
            "sufficient_data": False,
            "message": (
                f"Only {len(obs_features)} customers have transactions prior to the temporal cutoff "
                f"({cutoff_dt.date()}). At least 20 historical customers are needed for reliable validation."
            ),
        }

    # Build strict post-cutoff targets
    future_txns = txns_df[txns_df["transaction_date"] > cutoff_dt]
    future_items = items_df[items_df["transaction_id"].isin(future_txns["transaction_id"])]

    future_counts = future_txns.groupby("customer_id").size().to_dict()
    future_cat_mode: dict[Any, str] = {}
    for cid, grp in future_items.groupby("customer_id"):
        future_cat_mode[cid] = grp["category"].value_counts().index[0]

    obs_features["target_repeat"] = obs_features["customer_id"].map(lambda c: 1 if future_counts.get(c, 0) > 0 else 0)
    obs_features["target_freq_30d"] = obs_features["customer_id"].map(
        lambda c: round((future_counts.get(c, 0) / future_days) * 30.0, 3)
    )

    # Declining activity target: post-cutoff 30d rate < 50% of pre-cutoff 30d rate
    def _declining_label(row) -> int:
        pre_rate = (row["frequency"] / max(30.0, row["tenure_days"])) * 30.0
        post_rate = row["target_freq_30d"]
        return 1 if post_rate < pre_rate * 0.5 else 0

    obs_features["target_declining"] = obs_features.apply(_declining_label, axis=1)

    if obs_features["target_repeat"].nunique() < 2:
        return {
            "sufficient_data": False,
            "message": (
                "All historical customers in the training window share the same repeat outcome after the cutoff date; "
                "cannot evaluate binary classification meaningfully."
            ),
        }

    X = obs_features[FEATURE_COLUMNS].astype(float)
    y_repeat = obs_features["target_repeat"].astype(int)
    y_freq = obs_features["target_freq_30d"].astype(float)
    y_decline = obs_features["target_declining"].astype(int)

    indices = np.arange(len(obs_features))
    train_idx, test_idx = train_test_split(
        indices,
        test_size=0.25,
        random_state=42,
        stratify=y_repeat if y_repeat.value_counts().min() >= 2 else None,
    )

    X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]

    artifact_root = Path(artifact_dir)
    artifact_root.mkdir(parents=True, exist_ok=True)

    # 1. Repeat Purchase Classifier
    repeat_clf = _make_classifier(algorithm)
    repeat_clf.fit(X_train, y_repeat.iloc[train_idx])
    repeat_pred = repeat_clf.predict(X_test)
    repeat_prob = repeat_clf.predict_proba(X_test)[:, 1] if hasattr(repeat_clf, "predict_proba") else None
    repeat_metrics = _evaluate_binary_classifier(y_repeat.iloc[test_idx], repeat_pred, repeat_prob)
    repeat_fi = _extract_feature_importance(repeat_clf, FEATURE_COLUMNS)
    repeat_path = artifact_root / f"repeat_purchase_{version_tag}.joblib"
    joblib.dump(repeat_clf, repeat_path)

    # 2. Purchase Frequency Regressor
    freq_reg = RandomForestRegressor(n_estimators=120, max_depth=8, random_state=42)
    freq_reg.fit(X_train, y_freq.iloc[train_idx])
    freq_pred = freq_reg.predict(X_test)
    freq_metrics = {
        "mae": round(float(mean_absolute_error(y_freq.iloc[test_idx], freq_pred)), 4),
        "rmse": round(float(root_mean_squared_error(y_freq.iloc[test_idx], freq_pred)), 4),
        "r2": round(float(r2_score(y_freq.iloc[test_idx], freq_pred)), 4),
    }
    freq_fi = _extract_feature_importance(freq_reg, FEATURE_COLUMNS)
    freq_path = artifact_root / f"purchase_frequency_{version_tag}.joblib"
    joblib.dump(freq_reg, freq_path)

    # 3. Declining Activity Classifier
    decline_metrics = {}
    decline_fi = []
    decline_clf = None
    decline_path = artifact_root / f"declining_activity_{version_tag}.joblib"
    if y_decline.iloc[train_idx].nunique() >= 2 and y_decline.iloc[test_idx].nunique() >= 2:
        decline_clf = _make_classifier(algorithm)
        decline_clf.fit(X_train, y_decline.iloc[train_idx])
        dec_pred = decline_clf.predict(X_test)
        dec_prob = decline_clf.predict_proba(X_test)[:, 1] if hasattr(decline_clf, "predict_proba") else None
        decline_metrics = _evaluate_binary_classifier(y_decline.iloc[test_idx], dec_pred, dec_prob)
        decline_fi = _extract_feature_importance(decline_clf, FEATURE_COLUMNS)
        joblib.dump(decline_clf, decline_path)
    else:
        decline_metrics = {"note": "Single class in split; skipped supervised declining-activity model."}

    # 4. Likely Next Product Category Classifier (trained on customers with post-cutoff purchases)
    cat_df = obs_features[obs_features["customer_id"].isin(future_cat_mode.keys())].copy()
    cat_df["target_category"] = cat_df["customer_id"].map(future_cat_mode)
    cat_clf = None
    cat_metrics: dict[str, Any] = {}
    cat_fi: list[dict[str, Any]] = []
    cat_path = artifact_root / f"next_category_{version_tag}.joblib"
    valid_cat_classes = cat_df["target_category"].value_counts()
    keep_cats = valid_cat_classes[valid_cat_classes >= 2].index.tolist()
    cat_df = cat_df[cat_df["target_category"].isin(keep_cats)]

    if len(cat_df) >= 16 and len(keep_cats) >= 2:
        Xc = cat_df[FEATURE_COLUMNS].astype(float)
        yc = cat_df["target_category"].astype(str)
        Xc_tr, Xc_te, yc_tr, yc_te = train_test_split(Xc, yc, test_size=0.25, random_state=42, stratify=yc)
        cat_clf = _make_classifier(algorithm)
        cat_clf.fit(Xc_tr, yc_tr)
        yc_pred = cat_clf.predict(Xc_te)
        cat_metrics = {
            "accuracy": round(float(accuracy_score(yc_te, yc_pred)), 4),
            "f1_weighted": round(float(f1_score(yc_te, yc_pred, average="weighted", zero_division=0)), 4),
            "classes": sorted(list(cat_clf.classes_)),
        }
        cat_fi = _extract_feature_importance(cat_clf, FEATURE_COLUMNS)
        joblib.dump(cat_clf, cat_path)
    else:
        cat_metrics = {"note": "Insufficient repeat-category diversity for multiclass evaluation."}

    # Score all current customers using full window <= max_dt
    live_features = _build_window_features(txns_df, items_df, max_dt)
    X_live = live_features[FEATURE_COLUMNS].astype(float)

    live_repeat_probs = repeat_clf.predict_proba(X_live)[:, 1]
    live_freq_preds = np.clip(freq_reg.predict(X_live), 0.0, None)
    if decline_clf is not None:
        live_decline_probs = decline_clf.predict_proba(X_live)[:, 1]
    else:
        live_decline_probs = np.where(live_features["recent_30d_orders"] < live_features["prior_60d_orders"] * 0.5, 0.70, 0.25)

    # Historical fallback category per customer
    cust_hist_cat: dict[Any, str] = {}
    for cid, grp in items_df.groupby("customer_id"):
        cust_hist_cat[cid] = grp["category"].value_counts().index[0]

    cat_probs_matrix = cat_clf.predict_proba(X_live) if cat_clf is not None else None
    cat_classes = list(cat_clf.classes_) if cat_clf is not None else []

    customer_predictions = []
    for idx, row in live_features.iterrows():
        cid = row["customer_id"]
        rep_p = round(float(live_repeat_probs[idx]), 4)
        dec_p = round(float(live_decline_probs[idx]), 4)
        if dec_p >= 0.60:
            trend = "declining"
        elif rep_p >= 0.65 and dec_p < 0.35:
            trend = "growing"
        else:
            trend = "stable"

        if cat_probs_matrix is not None:
            probs_row = {cls: round(float(p), 4) for cls, p in zip(cat_classes, cat_probs_matrix[idx])}
            top_cat = max(probs_row.items(), key=lambda x: x[1])[0]
        else:
            top_cat = cust_hist_cat.get(cid, "General")
            probs_row = {top_cat: 1.0}

        customer_predictions.append(
            {
                "customer_id": cid,
                "repeat_purchase_probability": rep_p,
                "predicted_frequency_30d": round(float(live_freq_preds[idx]), 2),
                "predicted_top_category": top_cat,
                "category_probabilities": probs_row,
                "declining_activity_probability": dec_p,
                "activity_trend": trend,
            }
        )

    return {
        "sufficient_data": True,
        "cutoff_date": cutoff_dt.date(),
        "train_size": len(X_train),
        "test_size": len(X_test),
        "algorithm": algorithm,
        "limitations_note": LIMITATIONS_DISCLAIMER,
        "models": {
            "repeat_purchase": {"metrics": repeat_metrics, "feature_importance": repeat_fi, "artifact_path": str(repeat_path)},
            "purchase_frequency": {"metrics": freq_metrics, "feature_importance": freq_fi, "artifact_path": str(freq_path)},
            "declining_activity": {"metrics": decline_metrics, "feature_importance": decline_fi, "artifact_path": str(decline_path) if decline_clf else ""},
            "next_category": {"metrics": cat_metrics, "feature_importance": cat_fi, "artifact_path": str(cat_path) if cat_clf else ""},
        },
        "predictions": customer_predictions,
        "message": f"Trained temporal prediction models with cutoff {cutoff_dt.date()} and scored {len(customer_predictions)} customers.",
    }
