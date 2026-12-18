from ml.apriori_engine import AprioriConfig, run_apriori_pipeline


def test_apriori_returns_jaccard_and_rule_text():
    baskets = [["A", "B"], ["A", "B"], ["A", "B"], ["C", "D"]]
    res = run_apriori_pipeline(baskets, {"A": "Coffee", "B": "Sugar", "C": "Tea", "D": "Honey"}, AprioriConfig(min_support=0.5, min_confidence=0.8, min_lift=1.0))
    assert len(res["association_rules"]) >= 2
    rule = res["association_rules"][0]
    assert rule["jaccard"] == 1.0
    assert "frequently purchase" in rule["rule_text"]
