"""Tests for Django management commands (seed_demo and run_analytics)."""

from io import StringIO

import pytest
from django.core.management import call_command

from basket_analysis.models import AssociationRule
from customer_segmentation.models import CustomerSegment
from predictions.models import Prediction
from recommendations.models import BusinessRecommendation


@pytest.mark.django_db
def test_seed_demo_and_run_analytics_commands(tmp_path, settings):
    settings.MEDIA_ROOT = str(tmp_path)
    out = StringIO()
    call_command("seed_demo", customers=45, seed=42, stdout=out)
    text = out.getvalue()
    assert "Apriori Run" in text
    assert AssociationRule.objects.exists()
    assert CustomerSegment.objects.exists()
    assert Prediction.objects.exists()
    assert BusinessRecommendation.objects.exists()

    out2 = StringIO()
    call_command("run_analytics", min_support=0.05, clusters=3, stdout=out2)
    assert "K-Means" in out2.getvalue()
    assert "3 clusters" in out2.getvalue()
