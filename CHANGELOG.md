# Changelog

## v1.0.0 — Initial Commercial-Grade Release
- **Core & Auth**: Custom `User`, `UserProfile`, `LocalPasswordResetToken`, Admin/Analyst RBAC, `Store`, `AnalysisRun`, `ActivityLog`, and `SystemSetting`.
- **Dataset Studio**: CSV upload, column mapping, strict row-level validation without silent drops, duplicate basket line merging, cleaned CSV export, and fixed-seed synthetic retail generator.
- **Market Basket Intelligence**: Mlxtend `TransactionEncoder`, `apriori`, and `association_rules`, side-by-side rule comparator, rule details, and Product Relationships SVG network explorer.
- **Customer Segmentation**: `StandardScaler` + `KMeans` on RFM, basket size, purchase cadence, and category diversity with centroid-derived statistical segment naming.
- **Purchase Pattern Prediction**: Leakage-free temporal cutoff pipeline with Random Forest, Gradient Boosting, Logistic Regression, ROC-AUC, confusion matrices, and feature importance.
- **Business Insights & Reports**: ML-backed recommendation engine plus CSV, Excel (`.xlsx`), and ReportLab PDF reports with embedded charts.
- **Editorial UI & REST API**: Warm ivory, deep forest green, and terracotta editorial theme, 10-section GSAP landing page, collapsible 11-module sidebar, and `/api/v1/` DRF endpoints.
