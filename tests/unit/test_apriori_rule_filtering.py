from ml.apriori_engine import AprioriConfig, run_apriori_pipeline


def test_apriori_reports_when_support_too_high():
    baskets = [["A", "B"], ["C", "D"], ["E", "F"]]
    res = run_apriori_pipeline(baskets, {"A": "A"}, AprioriConfig(min_support=0.95, min_confidence=0.5, min_lift=1.0))
    assert res["frequent_itemsets"] == []
    assert "lowering minimum support" in res["message"].lower()
