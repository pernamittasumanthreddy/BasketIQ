"""Reproducible synthetic retail transaction dataset generator for BasketIQ.

All records produced by this module are clearly tagged as synthetic demonstration data.
"""

from __future__ import annotations

import csv
from dataclasses import dataclass
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np


@dataclass(frozen=True)
class SyntheticSKU:
    product_id: str
    product_name: str
    category: str
    unit_price: float


SYNTHETIC_STORES = [
    ("STR-01", "Downtown Flagship", "Chicago", "Midwest"),
    ("STR-02", "Westside Market", "Seattle", "Pacific"),
    ("STR-03", "Northgate Grocers", "Austin", "South"),
    ("STR-04", "Harborview Fresh", "Boston", "Northeast"),
]

SYNTHETIC_CATALOG = [
    # Dairy & Bakery
    SyntheticSKU("SKU-101", "Artisan Sourdough Bread", "Dairy & Bakery", 5.50),
    SyntheticSKU("SKU-102", "Cultured Sea Salt Butter", "Dairy & Bakery", 4.80),
    SyntheticSKU("SKU-103", "Organic Whole Milk", "Dairy & Bakery", 4.25),
    SyntheticSKU("SKU-104", "Free-Range Eggs (12ct)", "Dairy & Bakery", 5.20),
    SyntheticSKU("SKU-105", "Greek Strained Yogurt", "Dairy & Bakery", 3.90),
    SyntheticSKU("SKU-106", "Aged Sharp Cheddar", "Dairy & Bakery", 6.40),
    # Fresh Produce
    SyntheticSKU("SKU-201", "Heirloom Tomatoes", "Fresh Produce", 4.60),
    SyntheticSKU("SKU-202", "Fresh Sweet Basil", "Fresh Produce", 2.80),
    SyntheticSKU("SKU-203", "Organic Hass Avocados", "Fresh Produce", 5.40),
    SyntheticSKU("SKU-204", "Baby Spinach Greens", "Fresh Produce", 3.75),
    SyntheticSKU("SKU-205", "Honeycrisp Apples", "Fresh Produce", 4.95),
    SyntheticSKU("SKU-206", "Meyer Lemons", "Fresh Produce", 3.40),
    # Pantry & Beverages
    SyntheticSKU("SKU-301", "Ethiopian Roast Coffee", "Pantry & Beverages", 12.90),
    SyntheticSKU("SKU-302", "Raw Cane Sugar", "Pantry & Beverages", 3.60),
    SyntheticSKU("SKU-303", "Barista Oat Milk", "Pantry & Beverages", 4.50),
    SyntheticSKU("SKU-304", "Extra Virgin Olive Oil", "Pantry & Beverages", 14.50),
    SyntheticSKU("SKU-305", "Bronze-Die Spaghetti", "Pantry & Beverages", 3.20),
    SyntheticSKU("SKU-306", "San Marzano Tomato Sauce", "Pantry & Beverages", 4.90),
    SyntheticSKU("SKU-307", "Sparkling Mineral Water", "Pantry & Beverages", 2.50),
    SyntheticSKU("SKU-308", "Matcha Green Tea", "Pantry & Beverages", 9.80),
    # Snacks & Confectionery
    SyntheticSKU("SKU-401", "Sea Salt Kettle Chips", "Snacks & Confectionery", 3.80),
    SyntheticSKU("SKU-402", "Roasted Garlic Hummus", "Snacks & Confectionery", 4.40),
    SyntheticSKU("SKU-403", "72% Dark Chocolate Bar", "Snacks & Confectionery", 4.20),
    SyntheticSKU("SKU-404", "Roasted Almonds", "Snacks & Confectionery", 7.60),
    SyntheticSKU("SKU-405", "Multigrain Seed Crackers", "Snacks & Confectionery", 4.10),
    # Household Essentials
    SyntheticSKU("SKU-501", "Botanical Laundry Detergent", "Household Essentials", 13.40),
    SyntheticSKU("SKU-502", "Lavender Fabric Softener", "Household Essentials", 7.90),
    SyntheticSKU("SKU-503", "Citrus Dish Soap", "Household Essentials", 4.30),
    SyntheticSKU("SKU-504", "Recycled Paper Towels", "Household Essentials", 6.80),
    SyntheticSKU("SKU-505", "Compostable Trash Bags", "Household Essentials", 8.50),
    # Personal Care
    SyntheticSKU("SKU-601", "Rosemary Herbal Shampoo", "Personal Care", 9.90),
    SyntheticSKU("SKU-602", "Rosemary Hydrating Conditioner", "Personal Care", 10.20),
    SyntheticSKU("SKU-603", "Shea Butter Body Wash", "Personal Care", 8.40),
    SyntheticSKU("SKU-604", "Mint Botanical Toothpaste", "Personal Care", 5.60),
    SyntheticSKU("SKU-605", "Sensitive Skin Hand Soap", "Personal Care", 4.70),
]

# Weighted basket templates representing real-world co-purchasing bundles
BASKET_BUNDLES = [
    (["SKU-101", "SKU-102", "SKU-103", "SKU-104"], 0.22),  # Breakfast staples
    (["SKU-301", "SKU-302", "SKU-303"], 0.18),             # Coffee ritual
    (["SKU-201", "SKU-202", "SKU-304", "SKU-305", "SKU-306"], 0.16),  # Italian dinner
    (["SKU-203", "SKU-204", "SKU-206", "SKU-101"], 0.12),  # Fresh salad & toast
    (["SKU-401", "SKU-402", "SKU-405", "SKU-307"], 0.12),  # Entertaining / snacks
    (["SKU-501", "SKU-502", "SKU-503", "SKU-504"], 0.10),  # Household restock
    (["SKU-601", "SKU-602", "SKU-603"], 0.06),             # Personal care restock
    (["SKU-301", "SKU-403", "SKU-404"], 0.04),             # Coffee & dark chocolate
]


def generate_synthetic_transactions_csv(
    output_path: str | Path,
    num_customers: int = 160,
    seed: int = 42,
    days_span: int = 270,
    end_date: datetime | None = None,
) -> dict:
    """Generate a reproducible synthetic retail CSV file with embedded basket affinities."""
    rng = np.random.default_rng(seed)
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    anchor_end = end_date or datetime(2026, 12, 10, 18, 0, 0)
    anchor_start = anchor_end - timedelta(days=days_span)
    sku_map = {s.product_id: s for s in SYNTHETIC_CATALOG}
    bundle_items = [b[0] for b in BASKET_BUNDLES]
    bundle_probs = np.array([b[1] for b in BASKET_BUNDLES], dtype=float)
    bundle_probs = bundle_probs / bundle_probs.sum()

    # Assign customer purchasing archetypes so K-Means & predictive models learn real structure
    # Archetypes: 0=VIP Frequent (20%), 1=Loyal Regular (30%), 2=Occasional (25%), 3=At-Risk Lapsed (15%), 4=New Recent (10%)
    archetypes = rng.choice([0, 1, 2, 3, 4], size=num_customers, p=[0.20, 0.30, 0.25, 0.15, 0.10])

    rows = []
    txn_counter = 10001

    for c_idx in range(num_customers):
        customer_id = f"CUST-{1000 + c_idx}"
        store_code, store_name, _, _ = SYNTHETIC_STORES[int(rng.integers(0, len(SYNTHETIC_STORES)))]
        arch = int(archetypes[c_idx])

        if arch == 0:
            n_txns = int(rng.integers(10, 19))
            day_low, day_high = 0, days_span
            extra_bundles = 2
        elif arch == 1:
            n_txns = int(rng.integers(6, 11))
            day_low, day_high = 0, days_span
            extra_bundles = 1
        elif arch == 2:
            n_txns = int(rng.integers(2, 6))
            day_low, day_high = 15, days_span
            extra_bundles = 1
        elif arch == 3:
            # Stopped purchasing in the recent 75 days (at-risk / lapsed)
            n_txns = int(rng.integers(3, 7))
            day_low, day_high = 0, max(30, days_span - 80)
            extra_bundles = 1
        else:
            # New shoppers in the last 45 days
            n_txns = int(rng.integers(1, 4))
            day_low, day_high = max(0, days_span - 45), days_span
            extra_bundles = 1

        offsets = sorted(rng.integers(day_low, day_high + 1, size=n_txns).tolist())
        for off in offsets:
            txn_dt = anchor_start + timedelta(
                days=int(off),
                hours=int(rng.integers(8, 21)),
                minutes=int(rng.integers(0, 60)),
            )
            txn_id = f"TXN-{txn_counter}"
            txn_counter += 1

            # Pick 1-2 bundles + 0-2 random companion SKUs
            chosen_skus: set[str] = set()
            n_bundles = 1 + (1 if rng.random() < 0.35 * extra_bundles else 0)
            picked_b = rng.choice(len(bundle_items), size=n_bundles, replace=False, p=bundle_probs)
            for bi in picked_b:
                for sku_code in bundle_items[int(bi)]:
                    if rng.random() < 0.85:
                        chosen_skus.add(sku_code)

            if not chosen_skus:
                chosen_skus.add(bundle_items[0][0])

            # Add occasional impulse item
            n_impulse = int(rng.integers(0, 3))
            for _ in range(n_impulse):
                imp = SYNTHETIC_CATALOG[int(rng.integers(0, len(SYNTHETIC_CATALOG)))]
                chosen_skus.add(imp.product_id)

            payment_method = str(rng.choice(["Card", "Mobile Pay", "Cash"], p=[0.68, 0.22, 0.10]))

            for sku_code in sorted(chosen_skus):
                sku = sku_map[sku_code]
                qty = int(rng.choice([1, 1, 1, 2, 3], p=[0.55, 0.15, 0.10, 0.15, 0.05]))
                if arch == 0 and rng.random() < 0.35:
                    qty += 1
                total_price = round(sku.unit_price * qty, 2)
                rows.append(
                    {
                        "transaction_id": txn_id,
                        "customer_id": customer_id,
                        "transaction_date": txn_dt.strftime("%Y-%m-%d %H:%M:%S"),
                        "product_id": sku.product_id,
                        "product_name": sku.product_name,
                        "category": sku.category,
                        "quantity": qty,
                        "unit_price": f"{sku.unit_price:.2f}",
                        "total_price": f"{total_price:.2f}",
                        "store_code": store_code,
                        "store_name": store_name,
                        "payment_method": payment_method,
                    }
                )

    fieldnames = [
        "transaction_id",
        "customer_id",
        "transaction_date",
        "product_id",
        "product_name",
        "category",
        "quantity",
        "unit_price",
        "total_price",
        "store_code",
        "store_name",
        "payment_method",
    ]
    with output_path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)

    return {
        "file_path": str(output_path),
        "total_rows": len(rows),
        "total_transactions": txn_counter - 10001,
        "total_customers": num_customers,
        "seed": seed,
        "is_synthetic": True,
    }
