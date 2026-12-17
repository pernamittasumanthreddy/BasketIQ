# Local Setup & Deployment Guide

## Prerequisites
- Python 3.12+
- Git
- Optional: PostgreSQL 15+ (SQLite works out-of-the-box for local development)

## 1. Install Dependencies
```bash
python -m venv .venv
# Windows:
.venv\Scripts\activate
# macOS/Linux:
source .venv/bin/activate

pip install -r requirements.txt
```

## 2. Configure Environment (Optional for PostgreSQL)
Copy `.env.example` to `.env`. By default `DATABASE_ENGINE=sqlite` is active. To use PostgreSQL, set `DATABASE_ENGINE=postgresql` and populate `POSTGRES_DB`, `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_HOST`, and `POSTGRES_PORT`.

## 3. Apply Database Migrations
```bash
python manage.py migrate
```

## 4. Seed Development Data & ML Models
```bash
python manage.py seed_demo
```
This creates clearly labeled **synthetic** retail transactions (`seed=42`, 160 customers), runs Apriori, K-Means, temporal prediction models, and generates business recommendations, plus local development users:
- **Admin**: `admin` / `BasketIQ!Admin2026`
- **Analyst**: `analyst` / `BasketIQ!Analyst2026`

*(Development credentials only — change or remove before any non-local deployment.)*

## 5. Run the Local Server
```bash
python manage.py runserver
```
Open `http://127.0.0.1:8000/`.

## 6. Run Automated Tests & Linting
```bash
pytest
ruff check .
```

## 7. Run Standalone Offline ML CLI
```bash
python -m ml.train_cli sample_datasets/synthetic_retail_transactions_seed42.csv
```

## 8. Re-run ML Pipelines via Management Command
```bash
python manage.py run_analytics --min-support 0.025 --min-confidence 0.25 --clusters 4
```
