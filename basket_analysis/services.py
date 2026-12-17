"""Service layer connecting Django transaction records with Mlxtend Apriori and relationship graphs."""

from __future__ import annotations

from collections import defaultdict
from typing import Any

from django.db import transaction
from django.utils import timezone

from basket_analysis.models import AssociationRule, FrequentItemset
from core.models import ActivityLog, AnalysisRun
from core.services import log_activity
from ml.apriori_engine import AprioriConfig, run_apriori_pipeline
from products.models import Product
from transactions.models import Transaction, TransactionItem


def execute_apriori_analysis(
    user,
    min_support: float = 0.02,
    min_confidence: float = 0.25,
    min_lift: float = 1.10,
    max_len: int = 4,
    dataset_id: int | None = None,
    store_id: int | None = None,
    request=None,
) -> tuple[AnalysisRun, dict[str, Any]]:
    """Load transactions from DB, run Mlxtend Apriori, and persist itemsets and rules."""
    started = timezone.now()
    run = AnalysisRun.objects.create(
        run_type=AnalysisRun.RunType.APRIORI,
        status=AnalysisRun.Status.RUNNING,
        triggered_by=user,
        dataset_id=dataset_id,
        parameters={
            "min_support": min_support,
            "min_confidence": min_confidence,
            "min_lift": min_lift,
            "max_len": max_len,
            "store_id": store_id,
        },
    )

    try:
        txn_qs = Transaction.objects.all()
        if dataset_id:
            txn_qs = txn_qs.filter(dataset_id=dataset_id)
        if store_id:
            txn_qs = txn_qs.filter(store_id=store_id)

        txn_ids = list(txn_qs.values_list("id", flat=True))
        items_qs = (
            TransactionItem.objects.filter(transaction_id__in=txn_ids)
            .select_related("product")
            .values_list("transaction_id", "product__product_code", "product__name")
        )

        baskets_map: dict[int, list[str]] = defaultdict(list)
        name_lookup: dict[str, str] = {}
        for tid, pcode, pname in items_qs:
            baskets_map[tid].append(pcode)
            name_lookup[pcode] = pname

        cfg = AprioriConfig(
            min_support=min_support,
            min_confidence=min_confidence,
            min_lift=min_lift,
            max_len=max_len,
        )
        result = run_apriori_pipeline(list(baskets_map.values()), name_lookup, cfg)

        with transaction.atomic():
            FrequentItemset.objects.bulk_create(
                [
                    FrequentItemset(
                        analysis_run=run,
                        items=fi["items"],
                        item_names=fi["item_names"],
                        length=fi["length"],
                        support=fi["support"],
                        transaction_count=fi["transaction_count"],
                    )
                    for fi in result["frequent_itemsets"]
                ],
                batch_size=500,
            )
            AssociationRule.objects.bulk_create(
                [
                    AssociationRule(
                        analysis_run=run,
                        antecedents=ar["antecedents"],
                        consequents=ar["consequents"],
                        antecedent_names=ar["antecedent_names"],
                        consequent_names=ar["consequent_names"],
                        antecedent_support=ar["antecedent_support"],
                        consequent_support=ar["consequent_support"],
                        support=ar["support"],
                        confidence=ar["confidence"],
                        lift=ar["lift"],
                        leverage=ar["leverage"],
                        conviction=ar["conviction"],
                        jaccard=ar["jaccard"],
                        rule_text=ar["rule_text"],
                    )
                    for ar in result["association_rules"]
                ],
                batch_size=500,
            )

        run.status = AnalysisRun.Status.COMPLETED
        run.completed_at = timezone.now()
        run.duration_ms = int((run.completed_at - started).total_seconds() * 1000)
        run.result_summary = {
            "total_baskets": result["total_baskets"],
            "unique_items": result["unique_items"],
            "itemsets_count": len(result["frequent_itemsets"]),
            "rules_count": len(result["association_rules"]),
            "message": result["message"],
        }
        run.save()

        log_activity(
            f"Apriori mined {len(result['frequent_itemsets'])} itemsets and {len(result['association_rules'])} rules",
            module="basket_analysis",
            user=user,
            details=run.result_summary,
            request=request,
        )
        return run, result
    except Exception as exc:
        run.status = AnalysisRun.Status.FAILED
        run.error_message = str(exc)
        run.completed_at = timezone.now()
        run.save()
        log_activity(
            f"Apriori execution failed: {exc}",
            module="basket_analysis",
            user=user,
            severity=ActivityLog.Severity.ERROR,
            request=request,
        )
        raise


def build_product_relationship_graph(
    run: AnalysisRun | None,
    selected_product_code: str | None = None,
    max_edges: int = 36,
) -> dict[str, Any]:
    """Construct network graph nodes/edges and category co-associations from real rules."""
    if not run:
        return {"nodes": [], "edges": [], "related_products": [], "category_pairs": []}

    rules = list(AssociationRule.objects.filter(analysis_run=run).order_by("-lift", "-confidence"))
    product_meta = {
        p.product_code: {"name": p.name, "category": p.category.name, "color": p.category.display_color}
        for p in Product.objects.select_related("category").all()
    }

    # Filter rules for focused product if selected
    focused_rules = rules
    if selected_product_code:
        focused_rules = [
            r for r in rules
            if selected_product_code in r.antecedents or selected_product_code in r.consequents
        ]

    edge_list = []
    node_scores: dict[str, float] = defaultdict(float)
    seen_pairs: set[tuple[str, str]] = set()

    for r in focused_rules:
        for a in r.antecedents:
            for c in r.consequents:
                pair = tuple(sorted([a, c]))
                if pair in seen_pairs:
                    continue
                seen_pairs.add(pair)
                node_scores[a] += r.lift
                node_scores[c] += r.lift
                edge_list.append(
                    {
                        "source": a,
                        "target": c,
                        "source_name": product_meta.get(a, {}).get("name", a),
                        "target_name": product_meta.get(c, {}).get("name", c),
                        "support": round(r.support * 100, 2),
                        "confidence": round(r.confidence * 100, 2),
                        "lift": round(r.lift, 2),
                    }
                )
                if len(edge_list) >= max_edges:
                    break
            if len(edge_list) >= max_edges:
                break
        if len(edge_list) >= max_edges:
            break

    nodes = [
        {
            "id": code,
            "label": product_meta.get(code, {}).get("name", code),
            "category": product_meta.get(code, {}).get("category", "General"),
            "color": product_meta.get(code, {}).get("color", "#1b4332"),
            "weight": round(score, 2),
            "is_selected": code == selected_product_code,
        }
        for code, score in node_scores.items()
    ]

    # Related products list for selected SKU
    related_products = []
    if selected_product_code:
        for r in focused_rules:
            if selected_product_code in r.antecedents:
                for idx, c_code in enumerate(r.consequents):
                    related_products.append(
                        {
                            "product_code": c_code,
                            "product_name": r.consequent_names[idx] if idx < len(r.consequent_names) else c_code,
                            "category": product_meta.get(c_code, {}).get("category", "General"),
                            "direction": "Purchased With (Consequent)",
                            "confidence_pct": round(r.confidence * 100, 1),
                            "support_pct": round(r.support * 100, 2),
                            "lift": round(r.lift, 2),
                            "rule_id": r.pk,
                        }
                    )
            elif selected_product_code in r.consequents:
                for idx, a_code in enumerate(r.antecedents):
                    related_products.append(
                        {
                            "product_code": a_code,
                            "product_name": r.antecedent_names[idx] if idx < len(r.antecedent_names) else a_code,
                            "category": product_meta.get(a_code, {}).get("category", "General"),
                            "direction": "Drives Purchase Of (Antecedent)",
                            "confidence_pct": round(r.confidence * 100, 1),
                            "support_pct": round(r.support * 100, 2),
                            "lift": round(r.lift, 2),
                            "rule_id": r.pk,
                        }
                    )

    # Category-to-category association summary
    cat_agg: dict[tuple[str, str], dict[str, Any]] = {}
    for r in rules:
        ant_cats = {product_meta.get(c, {}).get("category", "Other") for c in r.antecedents}
        con_cats = {product_meta.get(c, {}).get("category", "Other") for c in r.consequents}
        for ac in ant_cats:
            for cc in con_cats:
                key = (ac, cc)
                bucket = cat_agg.setdefault(key, {"source_cat": ac, "target_cat": cc, "rule_count": 0, "max_lift": 0.0, "avg_conf": 0.0})
                bucket["rule_count"] += 1
                bucket["max_lift"] = max(bucket["max_lift"], round(r.lift, 2))
                bucket["avg_conf"] += r.confidence

    category_pairs = []
    for entry in cat_agg.values():
        entry["avg_conf"] = round((entry["avg_conf"] / entry["rule_count"]) * 100, 1)
        category_pairs.append(entry)
    category_pairs.sort(key=lambda x: (-x["max_lift"], -x["rule_count"]))

    return {
        "nodes": nodes,
        "edges": edge_list,
        "related_products": related_products[:20],
        "category_pairs": category_pairs[:12],
    }
