"""Mlxtend Apriori frequent itemset and association rule mining engine."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

import pandas as pd
from mlxtend.frequent_patterns import apriori, association_rules
from mlxtend.preprocessing import TransactionEncoder


@dataclass
class AprioriConfig:
    min_support: float = 0.02
    min_confidence: float = 0.25
    min_lift: float = 1.10
    max_len: int = 4


def run_apriori_pipeline(
    baskets: list[list[str]],
    product_name_lookup: dict[str, str],
    config: AprioriConfig | None = None,
) -> dict[str, Any]:
    """Execute Mlxtend Apriori on grouped basket transactions and rank association rules."""
    cfg = config or AprioriConfig()
    clean_baskets = [sorted(set(b)) for b in baskets if len(set(b)) >= 1]
    total_baskets = len(clean_baskets)
    if total_baskets < 2:
        return {
            "total_baskets": total_baskets,
            "unique_items": 0,
            "frequent_itemsets": [],
            "association_rules": [],
            "message": "At least 2 transactions are required to mine association rules.",
        }

    encoder = TransactionEncoder()
    encoded_ary = encoder.fit(clean_baskets).transform(clean_baskets)
    one_hot_df = pd.DataFrame(encoded_ary, columns=encoder.columns_)

    freq_df = apriori(
        one_hot_df,
        min_support=max(0.001, min(0.99, float(cfg.min_support))),
        use_colnames=True,
        max_len=max(2, min(6, int(cfg.max_len))),
    )

    if freq_df.empty:
        return {
            "total_baskets": total_baskets,
            "unique_items": len(encoder.columns_),
            "frequent_itemsets": [],
            "association_rules": [],
            "message": "No frequent itemsets met the configured minimum support threshold. Try lowering minimum support.",
        }

    freq_df["length"] = freq_df["itemsets"].apply(len)
    freq_df = freq_df.sort_values(by=["support", "length"], ascending=[False, True])

    itemsets_out = []
    for _, row in freq_df.iterrows():
        codes = sorted(list(row["itemsets"]))
        names = [product_name_lookup.get(c, c) for c in codes]
        sup = float(row["support"])
        itemsets_out.append(
            {
                "items": codes,
                "item_names": names,
                "length": int(row["length"]),
                "support": round(sup, 6),
                "transaction_count": int(round(sup * total_baskets)),
            }
        )

    # Association rules require at least 2-itemsets
    rules_out = []
    if (freq_df["length"] >= 2).any():
        rules_df = association_rules(
            freq_df.drop(columns=["length"]),
            metric="confidence",
            min_threshold=max(0.01, min(1.0, float(cfg.min_confidence))),
        )
        if not rules_df.empty:
            rules_df = rules_df[rules_df["lift"] >= float(cfg.min_lift)]
            rules_df = rules_df.sort_values(by=["lift", "confidence", "support"], ascending=False)

            for _, r in rules_df.iterrows():
                ant_codes = sorted(list(r["antecedents"]))
                con_codes = sorted(list(r["consequents"]))
                ant_names = [product_name_lookup.get(c, c) for c in ant_codes]
                con_names = [product_name_lookup.get(c, c) for c in con_codes]
                sup = float(r["support"])
                ant_sup = float(r["antecedent support"])
                con_sup = float(r["consequent support"])
                conf = float(r["confidence"])
                lift = float(r["lift"])
                leverage = float(r["leverage"])
                conv_raw = float(r["conviction"])
                conviction = None if (math.isnan(conv_raw) or math.isinf(conv_raw)) else round(conv_raw, 4)
                denom = ant_sup + con_sup - sup
                jaccard = round(sup / denom, 4) if denom > 0 else None

                ant_label = " + ".join(ant_names)
                con_label = " + ".join(con_names)
                rule_text = (
                    f"Customers who purchase {ant_label} frequently purchase {con_label} "
                    f"({conf * 100:.1f}% confidence, {lift:.2f}x lift)."
                )
                rules_out.append(
                    {
                        "antecedents": ant_codes,
                        "consequents": con_codes,
                        "antecedent_names": ant_names,
                        "consequent_names": con_names,
                        "antecedent_support": round(ant_sup, 6),
                        "consequent_support": round(con_sup, 6),
                        "support": round(sup, 6),
                        "confidence": round(conf, 6),
                        "lift": round(lift, 4),
                        "leverage": round(leverage, 6),
                        "conviction": conviction,
                        "jaccard": jaccard,
                        "rule_text": rule_text[:500],
                    }
                )

    return {
        "total_baskets": total_baskets,
        "unique_items": len(encoder.columns_),
        "frequent_itemsets": itemsets_out,
        "association_rules": rules_out,
        "message": "Apriori mining completed successfully.",
    }
