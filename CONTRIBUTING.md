# Contributing to BasketIQ

1. Branch from `main` using descriptive prefixes (`feat/`, `fix/`, `test/`, `docs/`, `chore/`).
2. Keep ML logic under `ml/` separate from Django views.
3. Verify code quality before opening a PR:
   ```bash
   ruff check .
   python manage.py check
   pytest
   ```
