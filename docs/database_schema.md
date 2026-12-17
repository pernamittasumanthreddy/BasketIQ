# BasketIQ Database Schema

BasketIQ uses a normalized 20-entity relational schema supporting SQLite (local development) and PostgreSQL (production).

## Core & Governance (`core/`, `accounts/`)
- `accounts.User` (`AUTH_USER_MODEL`): Custom `AbstractUser` with `email` (unique) and `role` (`admin` | `analyst`).
- `accounts.UserProfile`: One-to-one organizational metadata and `preferred_store` foreign key.
- `accounts.LocalPasswordResetToken`: Local token-based password reset workflow.
- `core.Store`: Retail store/branch registry (`code` unique indexed).
- `core.AnalysisRun`: Execution tracking for Apriori, K-Means, Predictions, Recommendations, and Dataset Imports.
- `core.ActivityLog`: Indexed audit trail (`info`, `warning`, `error`).
- `core.SystemSetting`: Typed runtime configuration thresholds.

## Catalog, Datasets & Baskets (`products/`, `datasets/`, `transactions/`)
- `products.ProductCategory` & `products.Product`: Indexed SKU catalog with `DecimalField` pricing and self-referential category hierarchy.
- `datasets.Dataset` & `datasets.DatasetImport`: Raw/cleaned file paths, `is_synthetic` labeling, column mapping JSON, and line-level validation report JSON.
- `transactions.Customer`: Unique `customer_code` with first/last purchase tracking.
- `transactions.Transaction`: Indexed by `(dataset, transaction_date)`, `(customer, transaction_date)`, and `(store, transaction_date)`.
- `transactions.TransactionItem`: Enforces `UniqueConstraint(fields=["transaction", "product"], name="uq_transaction_product")`.

## ML Outputs, Insights & Exports
- `basket_analysis.FrequentItemset` & `basket_analysis.AssociationRule`
- `customer_segmentation.CustomerSegment` & `customer_segmentation.CustomerCluster` (`UniqueConstraint(fields=["analysis_run", "customer"])`)
- `predictions.MLModelVersion` & `predictions.Prediction`
- `recommendations.BusinessRecommendation`
- `reports.GeneratedReport`
