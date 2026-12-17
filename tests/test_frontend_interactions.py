"""Tests covering UI workflows: filters, rule comparison, global search, profile, admin tabs, dismissal."""

import pytest
from django.urls import reverse

from accounts.models import User
from basket_analysis.models import AssociationRule
from basket_analysis.services import execute_apriori_analysis
from core.models import Store
from customer_segmentation.services import execute_kmeans_segmentation
from datasets.services import generate_and_ingest_synthetic_dataset
from predictions.services import execute_prediction_pipeline
from recommendations.models import BusinessRecommendation
from recommendations.services import generate_business_recommendations
from transactions.models import Customer, Transaction


@pytest.mark.django_db
def test_end_to_end_ui_interactions_and_filters(client, tmp_path, settings):
    settings.MEDIA_ROOT = str(tmp_path)
    admin = User.objects.create_user(
        username="ui_admin",
        email="ui_admin@basketiq.local",
        password="StrongPassword!2026",
        role=User.Role.ADMIN,
    )
    generate_and_ingest_synthetic_dataset(admin, num_customers=65, seed=42)
    ap_run, _ = execute_apriori_analysis(admin, min_support=0.04, min_confidence=0.30, min_lift=1.10)
    execute_kmeans_segmentation(admin, n_clusters=4)
    execute_prediction_pipeline(admin, algorithm="RandomForestClassifier")
    _, recs = generate_business_recommendations(admin)

    client.force_login(admin)

    # Transaction detail JSON & HTML + Customer detail page
    txn = Transaction.objects.first()
    cust = Customer.objects.first()
    assert client.get(reverse("transactions:detail", kwargs={"pk": txn.pk})).status_code == 200
    txn_json = client.get(reverse("transactions:detail", kwargs={"pk": txn.pk}) + "?format=json").json()
    assert txn_json["transaction_code"] == txn.transaction_code
    assert len(txn_json["items"]) >= 1
    assert client.get(reverse("transactions:customer_detail", kwargs={"pk": cust.pk})).status_code == 200

    # Global search HTML & JSON
    search_json = client.get(reverse("dashboard:search") + "?q=Sourdough&format=json").json()
    assert len(search_json["products"]) >= 1
    assert client.get(reverse("dashboard:search") + "?q=TXN").status_code == 200

    # Rule detail & rule comparison view
    rules = list(AssociationRule.objects.filter(analysis_run=ap_run)[:2])
    assert client.get(reverse("basket_analysis:rule_detail", kwargs={"pk": rules[0].pk})).status_code == 200
    cmp_resp = client.get(
        reverse("basket_analysis:index") + f"?run={ap_run.pk}&compare={rules[0].pk}&compare={rules[1].pk}"
    )
    assert cmp_resp.status_code == 200
    assert b"Side-by-Side Rule Comparison" in cmp_resp.content

    # Dashboard store & transaction_id filter
    store = Store.objects.first()
    store_json = client.get(reverse("dashboard:overview") + f"?format=json&store={store.pk}").json()
    assert store_json["kpis"]["total_transactions"] >= 1
    txn_filter_json = client.get(
        reverse("dashboard:overview") + f"?format=json&transaction_id={txn.transaction_code}"
    ).json()
    assert txn_filter_json["kpis"]["total_transactions"] == 1

    # Profile update
    prof_resp = client.post(
        reverse("accounts:profile"),
        {
            "acct-first_name": "Elena",
            "acct-last_name": "Mercer",
            "acct-email": "ui_admin@basketiq.local",
            "prof-job_title": "Lead Retail Scientist",
            "prof-department": "Merchandising",
            "prof-phone": "555-0142",
            "prof-preferred_store": store.pk,
            "prof-bio": "Focused on grocery cross-sell",
        },
    )
    assert prof_resp.status_code == 302
    admin.refresh_from_db()
    assert admin.profile.job_title == "Lead Retail Scientist"

    # Admin tabs load cleanly
    for tab in ["users", "imports", "jobs", "models", "categories", "logs", "errors", "config"]:
        assert client.get(reverse("administration:index") + f"?tab={tab}").status_code == 200

    # Dismiss recommendation
    rec = recs[0]
    client.post(reverse("recommendations:dismiss", kwargs={"pk": rec.pk}))
    rec.refresh_from_db()
    assert rec.is_dismissed is True
