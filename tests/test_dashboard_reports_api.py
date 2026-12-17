"""End-to-end tests for Dashboard filters, Recommendations, Reports (CSV/XLSX/PDF), and DRF APIs."""

import pytest
from django.urls import reverse

from accounts.models import User
from basket_analysis.services import execute_apriori_analysis
from customer_segmentation.services import execute_kmeans_segmentation
from datasets.services import generate_and_ingest_synthetic_dataset
from predictions.services import execute_prediction_pipeline
from products.models import ProductCategory
from recommendations.services import generate_business_recommendations
from reports.models import GeneratedReport
from reports.services import generate_report_file


@pytest.mark.django_db
def test_full_analytics_dashboard_recommendations_reports_and_api(client, tmp_path, settings):
    settings.MEDIA_ROOT = str(tmp_path)
    admin = User.objects.create_user(
        username="e2e_admin",
        email="e2e@basketiq.local",
        password="StrongPassword!2026",
        role=User.Role.ADMIN,
    )
    generate_and_ingest_synthetic_dataset(admin, num_customers=80, seed=42)
    execute_apriori_analysis(admin, min_support=0.04, min_confidence=0.30, min_lift=1.10)
    execute_kmeans_segmentation(admin, n_clusters=4)
    execute_prediction_pipeline(admin, algorithm="RandomForestClassifier")
    _, recs = generate_business_recommendations(admin)
    assert len(recs) >= 3

    client.force_login(admin)

    # Landing page & all core workspace routes
    for url_name in [
        "core:landing",
        "dashboard:overview",
        "transactions:list",
        "datasets:studio",
        "basket_analysis:index",
        "basket_analysis:relationships",
        "customer_segmentation:index",
        "predictions:index",
        "products:performance",
        "recommendations:index",
        "reports:index",
        "administration:index",
    ]:
        r = client.get(reverse(url_name))
        assert r.status_code == 200, f"Failed loading {url_name}"

    # Dashboard category filter reduces basket scope cleanly
    cat = ProductCategory.objects.first()
    unfiltered = client.get(reverse("dashboard:overview") + "?format=json").json()
    filtered = client.get(reverse("dashboard:overview") + f"?format=json&category={cat.pk}").json()
    assert filtered["kpis"]["total_transactions"] <= unfiltered["kpis"]["total_transactions"]

    # Generate CSV, XLSX, and PDF reports and verify binary headers
    for fmt, magic in [
        (GeneratedReport.ExportFormat.CSV, b"BasketIQ"),
        (GeneratedReport.ExportFormat.XLSX, b"PK"),
        (GeneratedReport.ExportFormat.PDF, b"%PDF"),
    ]:
        rep = generate_report_file(
            admin,
            report_type=GeneratedReport.ReportType.COMPLETE_ANALYTICS,
            export_format=fmt,
        )
        dl = client.get(reverse("reports:download", kwargs={"pk": rep.pk}))
        assert dl.status_code == 200
        body = b"".join(dl.streaming_content)
        assert body.startswith(magic)

    # DRF API endpoints
    for api_path in [
        "/api/v1/dashboard/",
        "/api/v1/transactions/",
        "/api/v1/basket-rules/",
        "/api/v1/segments/",
        "/api/v1/predictions/",
        "/api/v1/recommendations/",
        "/api/v1/products/performance/",
    ]:
        api_resp = client.get(api_path)
        assert api_resp.status_code == 200, f"API {api_path} returned {api_resp.status_code}"
