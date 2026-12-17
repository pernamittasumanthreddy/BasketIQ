"""Unit tests for form validation boundaries across accounts, datasets, and ML configs."""

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile

from accounts.forms import RegistrationForm
from basket_analysis.forms import AprioriConfigForm
from customer_segmentation.forms import SegmentationConfigForm
from datasets.forms import DatasetUploadForm


@pytest.mark.django_db
def test_registration_form_rejects_mismatched_passwords():
    form = RegistrationForm(
        data={
            "username": "form_tester",
            "email": "tester@basketiq.local",
            "first_name": "Test",
            "last_name": "User",
            "password": "StrongPassword!2026",
            "confirm_password": "DifferentPassword!2026",
        }
    )
    assert not form.is_valid()
    assert "confirm_password" in form.errors


def test_dataset_upload_form_rejects_non_csv_files():
    bad_file = SimpleUploadedFile("not_csv.xlsx", b"PK...", content_type="application/octet-stream")
    form = DatasetUploadForm(data={"name": "Bad Upload"}, files={"csv_file": bad_file})
    assert not form.is_valid()
    assert "csv_file" in form.errors


@pytest.mark.django_db
def test_ml_config_forms_validate_bounds():
    bad_apriori = AprioriConfigForm(data={"min_support": 2.0, "min_confidence": 0.3, "min_lift": 1.1, "max_len": 3})
    assert not bad_apriori.is_valid()

    bad_kmeans = SegmentationConfigForm(data={"n_clusters": 15})
    assert not bad_kmeans.is_valid()
