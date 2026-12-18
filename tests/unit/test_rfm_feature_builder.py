import pytest

from customer_segmentation.services import build_customer_feature_dataframe


@pytest.mark.django_db
def test_rfm_builder_returns_empty_without_transactions():
    df = build_customer_feature_dataframe()
    assert df.empty
