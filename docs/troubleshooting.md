# Troubleshooting Guide

- **No association rules generated**: Lower `min_support` (e.g., from `0.05` to `0.02`) or `min_confidence` in Basket Intelligence.
- **Insufficient temporal history in Predictions**: Prediction training requires at least 30 calendar days of transaction history and 20 pre-cutoff customers. Use `python manage.py seed_demo` or upload a multi-month CSV.
- **CSV validation errors**: Inspect the Validation & Anomaly Report table in Dataset Studio; invalid rows are explicitly flagged with line numbers rather than silently skipped.
