from ml.preprocessing import read_csv_safely


def test_read_csv_safely_supports_bom_and_latin1():
    bom_bytes = "\ufefftransaction_id,customer_id\nTXN-1,CUST-1\n".encode("utf-8-sig")
    df_bom = read_csv_safely(bom_bytes)
    assert list(df_bom.columns) == ["transaction_id", "customer_id"]

    latin_bytes = "transaction_id,product_name\nTXN-2,Crème Brûlée\n".encode("latin-1")
    df_lat = read_csv_safely(latin_bytes)
    assert len(df_lat) == 1
