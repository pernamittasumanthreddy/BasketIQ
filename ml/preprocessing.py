"""Pandas-powered transaction CSV validation, cleaning, and column mapping."""

from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import pandas as pd

REQUIRED_CANONICAL_COLUMNS = [
    "transaction_id",
    "customer_id",
    "transaction_date",
    "product_id",
    "product_name",
    "category",
    "quantity",
    "unit_price",
]

OPTIONAL_CANONICAL_COLUMNS = [
    "total_price",
    "store_code",
    "store_name",
    "payment_method",
]

ALL_CANONICAL_COLUMNS = REQUIRED_CANONICAL_COLUMNS + OPTIONAL_CANONICAL_COLUMNS

COLUMN_SYNONYMS: dict[str, list[str]] = {
    "transaction_id": ["transaction_id", "txn_id", "invoice_no", "invoice_id", "basket_id", "order_id", "receipt_id"],
    "customer_id": ["customer_id", "cust_id", "client_id", "member_id", "shopper_id", "account_id"],
    "transaction_date": ["transaction_date", "txn_date", "date", "invoice_date", "order_date", "purchased_at", "timestamp"],
    "product_id": ["product_id", "sku", "sku_code", "item_code", "stock_code", "item_id"],
    "product_name": ["product_name", "item_name", "description", "product", "item_title"],
    "category": ["category", "product_category", "department", "aisle", "group"],
    "quantity": ["quantity", "qty", "units", "count", "item_qty"],
    "unit_price": ["unit_price", "price", "item_price", "unit_cost", "rate"],
    "total_price": ["total_price", "line_total", "amount", "extended_price", "total"],
    "store_code": ["store_code", "branch_code", "store_id", "branch_id"],
    "store_name": ["store_name", "branch_name", "store", "branch", "location"],
    "payment_method": ["payment_method", "payment_type", "tender_type"],
}

PRODUCT_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_\-\.]{1,63}$")


@dataclass
class ValidationResult:
    cleaned_df: pd.DataFrame
    total_rows: int = 0
    valid_rows: int = 0
    invalid_rows: int = 0
    duplicate_rows: int = 0
    missing_value_counts: dict[str, int] = field(default_factory=dict)
    issues: list[dict[str, Any]] = field(default_factory=list)
    missing_required_columns: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)

    @property
    def is_valid(self) -> bool:
        return len(self.missing_required_columns) == 0 and self.valid_rows > 0

    def to_report_dict(self) -> dict[str, Any]:
        return {
            "total_rows": self.total_rows,
            "valid_rows": self.valid_rows,
            "invalid_rows": self.invalid_rows,
            "duplicate_rows": self.duplicate_rows,
            "missing_required_columns": self.missing_required_columns,
            "missing_value_counts": self.missing_value_counts,
            "warnings": self.warnings,
            "issues": self.issues[:150],
            "truncated_issues": max(0, len(self.issues) - 150),
        }


def read_csv_safely(file_source: str | Path | bytes | io.BytesIO) -> pd.DataFrame:
    """Read CSV with utf-8-sig/utf-8/latin-1 fallback and raw string preservation."""
    encodings = ["utf-8-sig", "utf-8", "latin-1"]
    last_err = None
    for enc in encodings:
        try:
            if isinstance(file_source, (str, Path)):
                return pd.read_csv(file_source, dtype=str, keep_default_na=False, encoding=enc)
            if isinstance(file_source, bytes):
                return pd.read_csv(io.BytesIO(file_source), dtype=str, keep_default_na=False, encoding=enc)
            file_source.seek(0)
            return pd.read_csv(file_source, dtype=str, keep_default_na=False, encoding=enc)
        except Exception as exc:
            last_err = exc
    raise ValueError(f"Unable to parse CSV file safely: {last_err}")


def infer_column_mapping(columns: list[str]) -> dict[str, str]:
    """Suggest canonical -> source column mapping using normalized column synonyms."""
    normalized = {re.sub(r"[^a-z0-9]+", "_", col.strip().lower()).strip("_"): col for col in columns}
    mapping: dict[str, str] = {}
    for canonical, candidates in COLUMN_SYNONYMS.items():
        for cand in candidates:
            if cand in normalized:
                mapping[canonical] = normalized[cand]
                break
    return mapping


def _clean_currency(val: str) -> str:
    return re.sub(r"[,$\s€£₹]", "", (val or "").strip())


def validate_and_clean_transactions(
    raw_df: pd.DataFrame,
    column_mapping: dict[str, str] | None = None,
) -> ValidationResult:
    """Validate columns, detect missing/invalid/duplicate rows, and return cleaned records."""
    result = ValidationResult(cleaned_df=pd.DataFrame(), total_rows=len(raw_df))
    if raw_df.empty:
        result.warnings.append("Uploaded CSV contains 0 data rows.")
        return result

    effective_map = column_mapping or infer_column_mapping(list(raw_df.columns))

    # Check required canonical columns exist in mapping and source DF
    missing_cols = [
        col for col in REQUIRED_CANONICAL_COLUMNS if not effective_map.get(col) or effective_map[col] not in raw_df.columns
    ]
    if missing_cols:
        result.missing_required_columns = missing_cols
        result.warnings.append(f"Missing required column mappings: {', '.join(missing_cols)}")
        return result

    # Build canonical dataframe preserving 1-based CSV row numbers (+1 header => row 2 is first data row)
    work = pd.DataFrame(index=raw_df.index)
    for canonical in ALL_CANONICAL_COLUMNS:
        src_col = effective_map.get(canonical)
        if src_col and src_col in raw_df.columns:
            work[canonical] = raw_df[src_col].astype(str).str.strip()
        else:
            work[canonical] = ""

    work["_csv_row"] = [i + 2 for i in range(len(work))]

    # Count missing values on required fields before filtering
    for col in REQUIRED_CANONICAL_COLUMNS:
        empty_count = int((work[col] == "").sum())
        if empty_count:
            result.missing_value_counts[col] = empty_count

    valid_records: list[dict[str, Any]] = []
    seen_pairs: dict[tuple[str, str], int] = {}

    for _, row in work.iterrows():
        csv_row = int(row["_csv_row"])
        row_errors: list[str] = []

        txn_id = row["transaction_id"].strip().upper()
        cust_id = row["customer_id"].strip().upper()
        prod_id = row["product_id"].strip().upper()
        prod_name = re.sub(r"\s+", " ", row["product_name"].strip())
        category = re.sub(r"\s+", " ", row["category"].strip()).title()
        raw_date = row["transaction_date"].strip()
        raw_qty = _clean_currency(row["quantity"])
        raw_price = _clean_currency(row["unit_price"])
        raw_total = _clean_currency(row["total_price"])

        if not txn_id:
            row_errors.append("Missing transaction_id")
        if not cust_id:
            row_errors.append("Missing customer_id")
        if not prod_id or not PRODUCT_ID_PATTERN.match(prod_id):
            row_errors.append(f"Invalid or missing product_id '{row['product_id']}'")
        if not prod_name:
            row_errors.append("Missing product_name")
        if not category:
            row_errors.append("Missing category")

        parsed_date = pd.to_datetime(raw_date, errors="coerce")
        if pd.isna(parsed_date):
            row_errors.append(f"Unparseable transaction_date '{raw_date}'")

        try:
            qty = float(raw_qty)
            if qty <= 0:
                row_errors.append(f"Quantity must be positive (got {qty})")
        except ValueError:
            qty = 0.0
            row_errors.append(f"Invalid numeric quantity '{row['quantity']}'")

        try:
            unit_price = float(raw_price)
            if unit_price <= 0:
                row_errors.append(f"unit_price must be positive (got {unit_price})")
        except ValueError:
            unit_price = 0.0
            row_errors.append(f"Invalid numeric unit_price '{row['unit_price']}'")

        if raw_total:
            try:
                total_price = float(raw_total)
                if total_price < 0:
                    row_errors.append(f"Negative total_price '{total_price}'")
            except ValueError:
                total_price = round(qty * unit_price, 2)
                result.issues.append(
                    {
                        "row": csv_row,
                        "severity": "warning",
                        "reason": f"Invalid total_price '{row['total_price']}'; recalculated from quantity * unit_price.",
                        "transaction_id": txn_id,
                    }
                )
        else:
            total_price = round(qty * unit_price, 2)

        if row_errors:
            result.invalid_rows += 1
            result.issues.append(
                {
                    "row": csv_row,
                    "severity": "error",
                    "reason": "; ".join(row_errors),
                    "transaction_id": txn_id or "(blank)",
                }
            )
            continue

        # Detect duplicate (transaction_id, product_id) rows
        pair = (txn_id, prod_id)
        if pair in seen_pairs:
            result.duplicate_rows += 1
            existing_idx = seen_pairs[pair]
            valid_records[existing_idx]["quantity"] = round(valid_records[existing_idx]["quantity"] + qty, 2)
            valid_records[existing_idx]["total_price"] = round(
                valid_records[existing_idx]["quantity"] * valid_records[existing_idx]["unit_price"], 2
            )
            result.issues.append(
                {
                    "row": csv_row,
                    "severity": "warning",
                    "reason": f"Duplicate (transaction_id={txn_id}, product_id={prod_id}); merged quantity into single basket line.",
                    "transaction_id": txn_id,
                }
            )
            continue

        seen_pairs[pair] = len(valid_records)
        valid_records.append(
            {
                "transaction_id": txn_id,
                "customer_id": cust_id,
                "transaction_date": parsed_date.strftime("%Y-%m-%d %H:%M:%S"),
                "product_id": prod_id,
                "product_name": prod_name,
                "category": category,
                "quantity": round(qty, 2),
                "unit_price": round(unit_price, 2),
                "total_price": round(total_price, 2),
                "store_code": (row["store_code"].strip().upper() or "STR-01"),
                "store_name": (row["store_name"].strip() or "Primary Store"),
                "payment_method": (row["payment_method"].strip().title() or "Card"),
            }
        )

    result.cleaned_df = pd.DataFrame(valid_records)
    result.valid_rows = len(valid_records)
    if result.invalid_rows > 0:
        result.warnings.append(
            f"{result.invalid_rows} row(s) failed validation and were excluded with explicit line-level error diagnostics."
        )
    if result.duplicate_rows > 0:
        result.warnings.append(
            f"{result.duplicate_rows} duplicate (transaction_id, product_id) line(s) were detected and merged."
        )
    return result
