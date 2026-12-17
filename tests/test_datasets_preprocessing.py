"""Automated tests for CSV validation, column mapping, duplicate detection, and ingestion."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from accounts.models import User
from datasets.models import Dataset, DatasetImport
from datasets.services import (
    create_uploaded_dataset,
    generate_and_ingest_synthetic_dataset,
    process_dataset_import,
)
from ml.preprocessing import infer_column_mapping, read_csv_safely, validate_and_clean_transactions
from transactions.models import Transaction, TransactionItem


def test_csv_validation_detects_missing_invalid_and_duplicates():
    csv_bytes = (
        b"txn_id,cust_id,date,sku,item_name,department,qty,price\n"
        b"T-1,C-1,2026-10-01 10:00:00,SKU-1,Sourdough Bread,Bakery,1,5.50\n"
        b"T-1,C-1,2026-10-01 10:00:00,SKU-1,Sourdough Bread,Bakery,2,5.50\n"  # duplicate (T-1, SKU-1)
        b"T-2,C-2,2026-10-02 12:00:00,BAD SKU!,Bad Item,Bakery,1,3.00\n"      # invalid product_id
        b"T-3,,2026-10-03 12:00:00,SKU-2,Butter,Dairy,-1,4.00\n"              # missing customer + negative qty
    )
    df = read_csv_safely(csv_bytes)
    mapping = infer_column_mapping(list(df.columns))
    res = validate_and_clean_transactions(df, mapping)

    assert res.total_rows == 4
    assert res.valid_rows == 1
    assert res.invalid_rows == 2
    assert res.duplicate_rows == 1
    assert float(res.cleaned_df.iloc[0]["quantity"]) == 3.0
    assert len(res.issues) == 3  # 1 duplicate warning + 2 invalid errors


@pytest.mark.django_db
def test_dataset_upload_and_import_pipeline(client, tmp_path, settings):
    settings.MEDIA_ROOT = str(tmp_path)
    user = User.objects.create_user(username="ds_user", email="ds@basketiq.local", password="StrongPassword!2026")
    client.force_login(user)

    csv_content = (
        b"transaction_id,customer_id,transaction_date,product_id,product_name,category,quantity,unit_price,total_price\n"
        b"TXN-501,CUST-51,2026-11-01 09:30:00,SKU-A,Coffee Beans,Beverages,1,12.00,12.00\n"
        b"TXN-501,CUST-51,2026-11-01 09:30:00,SKU-B,Cane Sugar,Beverages,1,3.50,3.50\n"
        b"TXN-502,CUST-52,2026-11-02 11:00:00,SKU-A,Coffee Beans,Beverages,2,12.00,24.00\n"
    )
    uploaded = SimpleUploadedFile("sample_pos.csv", csv_content, content_type="text/csv")
    ds = create_uploaded_dataset(uploaded, "POS Test", "Unit test upload", user)
    imp = process_dataset_import(ds, user)

    assert imp.status == DatasetImport.Status.COMPLETED
    assert imp.inserted_transactions == 2
    assert imp.inserted_items == 3
    assert Transaction.objects.count() == 2
    assert TransactionItem.objects.count() == 3

    dl = client.get(reverse("datasets:download_cleaned", kwargs={"pk": ds.pk}))
    assert dl.status_code == 200
    assert b"SKU-A" in dl.content

    tpl = client.get(reverse("datasets:download_template"))
    assert tpl.status_code == 200
    assert b"transaction_id" in tpl.content


@pytest.mark.django_db
def test_synthetic_generator_is_labeled_and_reproducible(tmp_path, settings):
    settings.MEDIA_ROOT = str(tmp_path)
    user = User.objects.create_user(username="syn_user", email="syn@basketiq.local", password="StrongPassword!2026")
    ds, imp = generate_and_ingest_synthetic_dataset(user, num_customers=45, seed=42)
    assert ds.is_synthetic is True
    assert ds.status == Dataset.Status.PROCESSED
    assert imp.inserted_transactions > 100
