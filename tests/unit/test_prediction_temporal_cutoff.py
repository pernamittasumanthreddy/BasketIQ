import pandas as pd

from ml.prediction_engine import train_and_predict_patterns


def test_prediction_rejects_fewer_than_20_pre_cutoff_customers():
    txns = pd.DataFrame([
        {"transaction_id": i, "customer_id": i % 6, "transaction_date": f"2026-0{(i % 4) + 1}-15 10:00:00", "total_amount": 30.0, "item_count": 2}
        for i in range(24)
    ])
    items = pd.DataFrame([{"transaction_id": i, "customer_id": i % 6, "category": "Dairy"} for i in range(24)])
    res = train_and_predict_patterns(txns, items)
    assert res["sufficient_data"] is False
