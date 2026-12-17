# BasketIQ System Architecture

BasketIQ separates **Django HTTP/REST presentation**, **domain persistence**, and **machine learning execution** into distinct layers so algorithms remain testable independent of web requests.

## Layered Design

1. **Presentation & REST Layer**
   - Server-rendered Django templates (`templates/`) styled with a custom editorial design system (`static/css/theme.css`).
   - Locally bundled `Chart.js`, `GSAP` + `ScrollTrigger`, `Bootstrap 5`, and bespoke SVG product network rendering (`static/js/network-graph.js`).
   - JSON APIs via Django REST Framework mounted under `/api/v1/` (`core/api.py`, `basketiq/api_urls.py`).

2. **Service & Orchestration Layer**
   - Each Django app delegates computation and atomic DB persistence to `<app>/services.py`.
   - Every ML and ingestion workflow creates an `AnalysisRun` record (`core.models.AnalysisRun`) capturing parameters, duration, status, and result summaries, alongside `ActivityLog` audit entries.

3. **Machine Learning & Data Processing (`ml/`)**
   - `ml/preprocessing.py`: Safe CSV ingestion, synonym-based column mapping, strict row validation without silent drops, duplicate `(transaction_id, product_id)` merging, and cleaned CSV generation.
   - `ml/synthetic_data.py`: Reproducible fixed-seed retail basket generator with realistic co-purchase bundles and customer archetypes.
   - `ml/apriori_engine.py`: `mlxtend.preprocessing.TransactionEncoder`, `apriori`, and `association_rules`.
   - `ml/segmentation_engine.py`: `StandardScaler` + `KMeans` + silhouette scoring + statistical cluster characterization.
   - `ml/prediction_engine.py`: Leakage-free temporal cutoff pipeline training `RandomForestClassifier`, `GradientBoostingClassifier`, `LogisticRegression`, and `RandomForestRegressor`.
   - `ml/train_cli.py`: Headless CLI runner for batch verification outside Django views.
