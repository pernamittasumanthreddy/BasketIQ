# BasketIQ — Customer Purchase Intelligence & Market Basket Analytics

**Understand Every Basket. Discover Every Opportunity.**

BasketIQ is a full-stack retail intelligence platform built with **Django 6, Django REST Framework, Pandas, NumPy, Scikit-learn, Mlxtend, ReportLab, OpenPyXL, Chart.js, and GSAP**. It runs **100% locally** with zero external API dependencies.

---

## Core Capabilities

- **Editorial Retail Interface**: Warm ivory, deep forest green, and muted terracotta design system with a responsive 11-module numbered sidebar (`01. Overview` through `11. Settings`), locally bundled Chart.js & GSAP, and a 10-section landing page featuring bespoke grocery photography.
- **Role-Based Authentication (`accounts/`)**: Registration, login/logout, profile & store preferences, local token-based password reset workflow, and Admin vs. Analyst RBAC guards.
- **Dataset Studio (`datasets/`)**: CSV upload, sample template download, alternative column mapping, strict row validation (missing values, invalid SKUs, duplicate `(transaction_id, product_id)` merging—never silently discarded), line-level anomaly reports, cleaned CSV export, and a fixed-seed synthetic data generator clearly tagged as synthetic.
- **Market Basket Analysis — Apriori (`basket_analysis/`)**: Real `mlxtend` `TransactionEncoder` + `apriori` + `association_rules` with configurable minimum support, confidence, lift, and max itemset length, side-by-side rule comparison, plain-English explanations, and CSV export.
- **Product Relationship Explorer (`basket_analysis/`)**: Interactive SVG association network graph, SKU complementary product discovery, and category-to-category association matrices.
- **Customer Segmentation — K-Means (`customer_segmentation/`)**: `StandardScaler` + `KMeans` clustering on RFM, basket size, purchase cadence, and category diversity, with silhouette scoring and dynamic statistical segment naming derived from cluster centroids.
- **Purchase Pattern Prediction (`predictions/`)**: Leakage-free temporal train/target splitting (`cutoff_date`) training Random Forest, Gradient Boosting, and Logistic Regression models with ROC-AUC, precision/recall/F1, confusion matrix, feature importance, and explicit probability disclaimers.
- **Product Performance & Business Insights (`products/`, `recommendations/`)**: SKU/category velocity, revenue, MoM shifts, and evidence-backed merchandising recommendations tied directly to ML outputs.
- **Multi-Format Reports (`reports/`)**: Downloadable CSV, styled Excel (`.xlsx`), and ReportLab PDF reports with embedded Matplotlib charts across 7 analytical domains.
- **Administration Console (`administration/`)**: User & role management, dataset import history, ML job tracking, model version registry, category CRUD, activity/error logs, and threshold settings.

---

## Quick Start (Local Development)

```bash
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

Visit `http://127.0.0.1:8000/`.

### Development Login Credentials
- **Administrator**: `admin` / `BasketIQ!Admin2026`
- **Retail Analyst**: `analyst` / `BasketIQ!Analyst2026`

*(For local development and evaluation only.)*

---

## Project Layout

```text
basketiq/
├── accounts/               # Custom User, UserProfile, RBAC, local password reset
├── administration/         # Admin console (users, roles, jobs, logs, categories, settings)
├── basket_analysis/        # Mlxtend Apriori rules & Product Relationships Explorer
├── basketiq/               # Django settings, root URLs, DRF /api/v1/ router
├── core/                   # Store, AnalysisRun, ActivityLog, SystemSetting, landing, DRF APIs
├── customer_segmentation/  # K-Means RFM clustering & statistical segment profiling
├── dashboard/              # Filtered 7-chart Overview Dashboard & Global Search
├── datasets/               # Dataset Studio, CSV validator/mapper, synthetic generator
├── docs/                   # Architecture, DB schema, ML methodology, API & setup docs
├── ml/                     # Pure Python/ML engines (Apriori, K-Means, Temporal ML, CLI)
├── predictions/            # Temporal MLModelVersion & customer Prediction tracking
├── products/               # ProductCategory, Product, SKU/category performance analytics
├── recommendations/        # Evidence-backed BusinessRecommendation engine
├── reports/                # CSV, Excel (.xlsx), and ReportLab PDF export engine
├── sample_datasets/        # Reproducible seed=42 synthetic CSV & upload template
├── static/                 # Local Chart.js, GSAP, Bootstrap, images, theme CSS/JS
├── templates/              # Editorial HTML5 templates across all 11 modules
└── tests/                  # Pytest + Django end-to-end automated test suite
```

---

## Verification & Documentation

- Run automated tests: `pytest`
- Run linter: `ruff check .`
- Run offline ML CLI: `python -m ml.train_cli sample_datasets/synthetic_retail_transactions_seed42.csv`
- Detailed guides in [docs/](docs/deployment_and_setup.md):
  - [System Architecture](docs/architecture.md)
  - [Database Schema](docs/database_schema.md)
  - [ML Methodology](docs/ml_methodology.md)
  - [REST API Reference](docs/api_reference.md)
  - [Deployment & Setup](docs/deployment_and_setup.md)
- Re-run all ML pipelines from CLI: `python manage.py run_analytics`
- QA & test coverage matrix: [Testing & QA](docs/testing_and_qa.md)
- Release notes: [CHANGELOG](CHANGELOG.md)
