"""Automated tests for Mlxtend Apriori and Product Relationship Explorer."""

import pytest
from django.urls import reverse

from accounts.models import User
from basket_analysis.models import AssociationRule, FrequentItemset
from basket_analysis.services import build_product_relationship_graph, execute_apriori_analysis
from datasets.services import generate_and_ingest_synthetic_dataset
from ml.apriori_engine import AprioriConfig, run_apriori_pipeline


def test_apriori_engine_computes_expected_rules():
    baskets = [
        ["SKU-1", "SKU-2"],
        ["SKU-1", "SKU-2", "SKU-3"],
        ["SKU-1", "SKU-2"],
        ["SKU-1", "SKU-2", "SKU-4"],
        ["SKU-3", "SKU-4"],
        ["SKU-4", "SKU-5"],
    ]
    names = {"SKU-1": "Bread", "SKU-2": "Butter", "SKU-3": "Milk", "SKU-4": "Coffee", "SKU-5": "Sugar"}
    res = run_apriori_pipeline(baskets, names, AprioriConfig(min_support=0.3, min_confidence=0.6, min_lift=1.1, max_len=3))
    assert res["total_baskets"] == 6
    assert len(res["frequent_itemsets"]) >= 3
    assert any("Bread" in r["antecedent_names"] and "Butter" in r["consequent_names"] for r in res["association_rules"])


@pytest.mark.django_db
def test_apriori_db_persistence_and_relationships_view(client, tmp_path, settings):
    settings.MEDIA_ROOT = str(tmp_path)
    user = User.objects.create_user(username="ap_user", email="ap@basketiq.local", password="StrongPassword!2026")
    generate_and_ingest_synthetic_dataset(user, num_customers=60, seed=42)

    run, res = execute_apriori_analysis(user, min_support=0.04, min_confidence=0.30, min_lift=1.15)
    assert FrequentItemset.objects.filter(analysis_run=run).exists()
    assert AssociationRule.objects.filter(analysis_run=run).exists()

    graph = build_product_relationship_graph(run, selected_product_code="SKU-101")
    assert len(graph["nodes"]) >= 2
    assert len(graph["edges"]) >= 1
    assert len(graph["related_products"]) >= 1

    client.force_login(user)
    resp = client.get(reverse("basket_analysis:index"))
    assert resp.status_code == 200
    rel_resp = client.get(reverse("basket_analysis:relationships") + "?product=SKU-101")
    assert rel_resp.status_code == 200
    csv_resp = client.get(reverse("basket_analysis:export_csv"))
    assert csv_resp.status_code == 200
    assert b"support,confidence,lift" in csv_resp.content
