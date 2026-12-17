# Machine Learning Methodology

## 1. Market Basket Analysis (Mlxtend Apriori)
- Transactions are grouped into unique SKU sets per basket and transformed via `TransactionEncoder` into a boolean one-hot matrix.
- `apriori(..., use_colnames=True)` mines frequent itemsets up to `max_len` meeting `min_support`.
- `association_rules(..., metric="confidence", min_threshold=min_confidence)` extracts rules filtered by `min_lift`, computing support, confidence, lift, leverage, conviction, and Jaccard similarity.
- Plain-English rule summaries are constructed dynamically from product names in the database.

## 2. Customer Segmentation (K-Means RFM)
- Customer features: `recency_days`, `frequency`, `monetary`, `avg_basket_size`, `purchase_frequency_per_month`, and `category_diversity`.
- Features are standardized using `StandardScaler` prior to fitting `KMeans(n_clusters=k, n_init=20, random_state=42)`.
- Quality is measured via `silhouette_score`.
- Segment names and descriptions are derived dynamically by comparing each cluster's centroid averages against population medians and 75th percentiles.

## 3. Temporal Purchase Pattern Prediction (Anti-Leakage)
- Transaction history must span at least 30 days with at least 20 customers prior to the temporal cutoff (`min_date + 67% * span`).
- Input features (`X`) use strictly transactions `<= cutoff_date`.
- Targets (`y`) use strictly transactions `> cutoff_date` (repeat purchase, 30-day frequency rate, next top category, and >=50% activity decline).
- Evaluation reports Accuracy, Precision, Recall, F1, ROC-AUC, Confusion Matrix, MAE/RMSE/R2, and feature importance on a held-out 25% split.
- All outputs carry explicit probabilistic disclaimers.
