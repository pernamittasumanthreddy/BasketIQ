from ml.preprocessing import infer_column_mapping


def test_infer_column_mapping_handles_pos_aliases():
    cols = ["Invoice No", "Shopper ID", "Order Date", "SKU Code", "Item Title", "Department", "Qty", "Price"]
    mapped = infer_column_mapping(cols)
    assert mapped["transaction_id"] == "Invoice No"
    assert mapped["customer_id"] == "Shopper ID"
    assert mapped["transaction_date"] == "Order Date"
    assert mapped["product_id"] == "SKU Code"
    assert mapped["product_name"] == "Item Title"
    assert mapped["category"] == "Department"
    assert mapped["quantity"] == "Qty"
    assert mapped["unit_price"] == "Price"
