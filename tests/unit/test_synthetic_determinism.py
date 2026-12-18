from ml.synthetic_data import generate_synthetic_transactions_csv


def test_synthetic_generator_is_deterministic(tmp_path):
    p1 = tmp_path / "s1.csv"
    p2 = tmp_path / "s2.csv"
    m1 = generate_synthetic_transactions_csv(p1, num_customers=30, seed=77)
    m2 = generate_synthetic_transactions_csv(p2, num_customers=30, seed=77)
    assert m1["total_rows"] == m2["total_rows"]
    assert p1.read_text(encoding="utf-8") == p2.read_text(encoding="utf-8")
