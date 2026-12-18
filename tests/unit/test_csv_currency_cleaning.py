import pandas as pd

from ml.preprocessing import validate_and_clean_transactions


def test_currency_symbols_cleaned_during_validation():
    df = pd.DataFrame([
        {
            "transaction_id": "t-10",
            "customer_id": "c-10",
            "transaction_date": "2026-11-05 14:20:00",
            "product_id": "sku-55",
            "product_name": "  Olive   Oil ",
            "category": " pantry ",
            "quantity": "2",
            "unit_price": "$14.50",
            "total_price": "$29.00",
        }
    ])
    res = validate_and_clean_transactions(df)
    assert res.is_valid is True
    assert res.cleaned_df.iloc[0]["product_name"] == "Olive Oil"
    assert res.cleaned_df.iloc[0]["category"] == "Pantry"
    assert float(res.cleaned_df.iloc[0]["unit_price"]) == 14.50
