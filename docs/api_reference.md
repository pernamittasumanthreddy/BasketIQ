# BasketIQ REST API Reference (`/api/v1/`)

All `/api/v1/` endpoints use Django session authentication (`IsAuthenticated`) and return paginated JSON (`PAGE_SIZE = 25`).

## Endpoints
- `GET /api/v1/dashboard/` — Filtered KPIs and 7 chart payloads (`date_from`, `date_to`, `category`, `segment`, `transaction_id`, `store`).
- `GET /api/v1/transactions/` — Paginated retail baskets (`?search=`, `?ordering=`).
- `GET /api/v1/transactions/<id>/` — Single basket with line items.
- `GET /api/v1/products/` — Product SKU catalog (`?search=`).
- `GET /api/v1/products/performance/` — Aggregated SKU & category performance metrics.
- `GET /api/v1/basket-rules/` — Latest Apriori association rules (`?search=`, `?ordering=-lift`).
- `GET /api/v1/segments/` — Latest K-Means customer segments and centroid stats.
- `GET /api/v1/predictions/` — Active temporal model customer probabilities (`?search=`).
- `GET /api/v1/recommendations/` — Active ML-backed business recommendations.
- `GET /api/v1/datasets/` — Registered datasets and import validation counts.
- `GET /health/` — Service health check (`{"status": "ok", "service": "BasketIQ"}`).
