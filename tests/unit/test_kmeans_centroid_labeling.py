import pandas as pd

from ml.segmentation_engine import run_kmeans_segmentation


def test_kmeans_produces_distinct_segment_names():
    rows = []
    for i in range(24):
        rows.append({
            "customer_pk": i,
            "customer_code": f"C-{i}",
            "recency_days": float((i % 4) * 30 + 2),
            "frequency": int((4 - (i % 4)) * 3),
            "monetary": float((4 - (i % 4)) * 120 + 20),
            "avg_basket_size": float(2 + (i % 3)),
            "purchase_frequency_per_month": float(1 + (i % 3)),
            "category_diversity": int(1 + (i % 4)),
            "preferred_category": "Dairy" if i % 2 == 0 else "Produce",
        })
    res = run_kmeans_segmentation(pd.DataFrame(rows), n_clusters=3)
    names = [s["name"] for s in res["segments"]]
    assert len(names) == 3
    assert len(set(names)) == 3
    assert all(s["description"] for s in res["segments"])
