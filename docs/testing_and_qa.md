# Testing & Quality Assurance

BasketIQ includes an automated `pytest` + `pytest-django` suite under `tests/` verifying core functional workflows without external network services.

## Test Modules
- `tests/test_accounts_rbac.py`: Registration, password hashing, login/logout, local token reset, Admin vs. Analyst RBAC guards.
- `tests/test_datasets_preprocessing.py`: CSV validation (missing values, invalid SKUs, negative quantities), duplicate `(transaction_id, product_id)` merging, sample template download, cleaned CSV export, and synthetic generator reproducibility.
- `tests/test_apriori_and_relationships.py`: Mlxtend Apriori frequent itemsets, rule metrics, DB persistence, CSV export, and Product Relationships graph builder.
- `tests/test_kmeans_and_predictions.py`: Standardized K-Means RFM clustering, silhouette scoring, temporal anti-leakage cutoff validation, and insufficient-span guard.
- `tests/test_dashboard_reports_api.py`: Filtered Dashboard KPIs, Recommendations synthesis, CSV/XLSX/PDF report binary validation, and `/api/v1/` DRF endpoints.
- `tests/test_frontend_interactions.py`: Transaction/Customer detail views, global search, rule comparison, profile editing, admin tabs, and recommendation dismissal.
- `tests/test_management_commands.py`: `seed_demo` and `run_analytics` Django management commands.
- `tests/test_templatetags.py` & `tests/test_form_validations.py`: Formatting filters and form validation bounds.
- `tests/test_ml_cli_and_edge_cases.py`: Standalone `ml.train_cli` pipeline and minimal-input guards.
