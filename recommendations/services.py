"""Business Recommendation Engine driven by live DB ML outputs (Apriori, K-Means, Predictions, Trends)."""

from __future__ import annotations

from typing import Any

from django.db import transaction
from django.db.models import Count, Sum
from django.db.models.functions import TruncMonth
from django.utils import timezone

from basket_analysis.models import AssociationRule
from core.models import ActivityLog, AnalysisRun
from core.services import log_activity
from customer_segmentation.models import CustomerSegment
from predictions.models import MLModelVersion, Prediction
from products.models import Product
from recommendations.models import BusinessRecommendation
from transactions.models import TransactionItem


def _evidence_label(score: float) -> str:
    if score >= 0.75:
        return BusinessRecommendation.EvidenceLabel.STRONG
    if score >= 0.45:
        return BusinessRecommendation.EvidenceLabel.MODERATE
    return BusinessRecommendation.EvidenceLabel.DIRECTIONAL


def generate_business_recommendations(user, request=None) -> tuple[AnalysisRun, list[BusinessRecommendation]]:
    """Synthesize actionable retail recommendations strictly from actual DB & ML outputs."""
    started = timezone.now()
    run = AnalysisRun.objects.create(
        run_type=AnalysisRun.RunType.RECOMMENDATIONS,
        status=AnalysisRun.Status.RUNNING,
        triggered_by=user,
    )

    try:
        candidates: list[dict[str, Any]] = []
        product_lookup = {p.product_code: p for p in Product.objects.select_related("category").all()}

        # 1. Apriori Rules -> Bundle Promotions, Shelf Co-Placement, Cross-Sell
        latest_apriori = AnalysisRun.objects.filter(
            run_type=AnalysisRun.RunType.APRIORI,
            status=AnalysisRun.Status.COMPLETED,
        ).first()
        if latest_apriori:
            top_rules = list(AssociationRule.objects.filter(analysis_run=latest_apriori).order_by("-lift", "-confidence")[:12])
            for idx, rule in enumerate(top_rules[:4]):
                ant_str = " + ".join(rule.antecedent_names)
                con_str = " + ".join(rule.consequent_names)
                score = min(0.98, round(0.45 + min(rule.lift, 4.0) * 0.1 + rule.confidence * 0.2, 3))
                codes = list(set(rule.antecedents + rule.consequents))
                cat_type = (
                    BusinessRecommendation.CategoryType.BUNDLE_PROMOTION
                    if idx < 2
                    else BusinessRecommendation.CategoryType.SHELF_PLACEMENT
                )
                title = (
                    f"Create Bundle Offer: {ant_str} + {con_str}"
                    if cat_type == BusinessRecommendation.CategoryType.BUNDLE_PROMOTION
                    else f"Co-Locate Near Checkout/Aisle: {ant_str} -> {con_str}"
                )
                candidates.append(
                    {
                        "category_type": cat_type,
                        "title": title[:220],
                        "reason": (
                            f"Observed in {rule.support * 100:.2f}% of all baskets with {rule.confidence * 100:.1f}% "
                            f"conditional confidence and {rule.lift:.2f}x lift over independent baseline."
                        ),
                        "expected_benefit": (
                            "Encourages multi-item basket attachment and reduces friction for shoppers already picking "
                            f"{ant_str} (exact revenue uplift depends on pricing and promotion elasticity)."
                        ),
                        "supporting_data": {
                            "support_pct": round(rule.support * 100, 2),
                            "confidence_pct": round(rule.confidence * 100, 1),
                            "lift": round(rule.lift, 2),
                            "leverage": round(rule.leverage, 4),
                        },
                        "product_codes": codes,
                        "segment": None,
                        "evidence_score": score,
                    }
                )

            # Cross-sell opportunity: high confidence rules across different categories
            for rule in top_rules:
                ant_cats = {product_lookup[c].category.name for c in rule.antecedents if c in product_lookup}
                con_cats = {product_lookup[c].category.name for c in rule.consequents if c in product_lookup}
                if ant_cats and con_cats and ant_cats != con_cats:
                    ant_str = " + ".join(rule.antecedent_names)
                    con_str = " + ".join(rule.consequent_names)
                    candidates.append(
                        {
                            "category_type": BusinessRecommendation.CategoryType.CROSS_SELL,
                            "title": f"Cross-Category Prompt: Recommend {con_str} with {ant_str}"[:220],
                            "reason": (
                                f"Cross-category bridge between {', '.join(sorted(ant_cats))} and "
                                f"{', '.join(sorted(con_cats))} with {rule.confidence * 100:.1f}% confidence and {rule.lift:.2f}x lift."
                            ),
                            "expected_benefit": (
                                "Expands shopper basket breadth across distinct store departments via receipt coupons or POS prompts."
                            ),
                            "supporting_data": {
                                "antecedent_categories": sorted(ant_cats),
                                "consequent_categories": sorted(con_cats),
                                "confidence_pct": round(rule.confidence * 100, 1),
                                "lift": round(rule.lift, 2),
                            },
                            "product_codes": list(set(rule.antecedents + rule.consequents)),
                            "segment": None,
                            "evidence_score": min(0.95, round(0.42 + rule.confidence * 0.4, 3)),
                        }
                    )
                    break

        # 2. K-Means Segments -> Retention & VIP Engagement
        latest_seg = AnalysisRun.objects.filter(
            run_type=AnalysisRun.RunType.KMEANS,
            status=AnalysisRun.Status.COMPLETED,
        ).first()
        if latest_seg:
            segments = list(CustomerSegment.objects.filter(analysis_run=latest_seg))
            for seg in segments:
                lower_name = seg.name.lower()
                if "at-risk" in lower_name or "inactive" in lower_name or "lapsed" in lower_name:
                    candidates.append(
                        {
                            "category_type": BusinessRecommendation.CategoryType.RETENTION_CAMPAIGN,
                            "title": f"Launch Reactivation Campaign for '{seg.name}' ({seg.customer_count} shoppers)"[:220],
                            "reason": (
                                f"Cluster averages {seg.avg_recency_days:.1f} days since last visit, "
                                f"{seg.avg_frequency:.1f} historical baskets, and ${float(seg.avg_monetary):,.2f} cumulative spend."
                            ),
                            "expected_benefit": (
                                "Targets customers showing elevated dormancy risk with personalized incentives on their "
                                f"preferred categories ({', '.join(seg.top_categories[:2]) or 'core staples'})."
                            ),
                            "supporting_data": {
                                "segment_customers": seg.customer_count,
                                "avg_recency_days": seg.avg_recency_days,
                                "avg_frequency": seg.avg_frequency,
                                "avg_monetary": float(seg.avg_monetary),
                            },
                            "product_codes": [],
                            "segment": seg,
                            "evidence_score": 0.79,
                        }
                    )

        # 3. Predictions -> High Repeat Probability Customers
        active_mv = MLModelVersion.objects.filter(is_active=True, model_name="repeat_purchase").first()
        if active_mv:
            high_repeat_count = Prediction.objects.filter(
                model_version=active_mv, repeat_purchase_probability__gte=0.70
            ).count()
            declining_count = Prediction.objects.filter(
                model_version=active_mv, activity_trend=Prediction.ActivityTrend.DECLINING
            ).count()
            if high_repeat_count > 0:
                candidates.append(
                    {
                        "category_type": BusinessRecommendation.CategoryType.REPEAT_LOYALTY,
                        "title": f"Prioritize {high_repeat_count} High Repeat-Probability Shoppers for Early-Access Perks",
                        "reason": (
                            f"Active {active_mv.algorithm} model ({active_mv.version}) scores {high_repeat_count} customers "
                            f"at >=70% repeat purchase probability (test ROC-AUC: {active_mv.metrics.get('roc_auc', 'N/A')})."
                        ),
                        "expected_benefit": (
                            "Focuses loyalty outreach on shoppers already exhibiting strong replenishment cadence."
                        ),
                        "supporting_data": {
                            "high_repeat_customers": high_repeat_count,
                            "declining_activity_customers": declining_count,
                            "model_version": active_mv.version,
                            "roc_auc": active_mv.metrics.get("roc_auc"),
                        },
                        "product_codes": [],
                        "segment": None,
                        "evidence_score": 0.74,
                    }
                )

        # 4. Category & Product Monthly Demand Shifts from TransactionItem
        monthly_cat = list(
            TransactionItem.objects.annotate(month=TruncMonth("transaction__transaction_date"))
            .values("product__category__name", "month")
            .annotate(units=Sum("quantity"), rev=Sum("line_total"))
            .order_by("product__category__name", "month")
        )
        cat_months: dict[str, list[dict]] = {}
        for row in monthly_cat:
            if row["month"]:
                cat_months.setdefault(row["product__category__name"], []).append(row)

        best_growth = None
        for cat_name, series in cat_months.items():
            if len(series) >= 2:
                prev_u = float(series[-2]["units"] or 0)
                curr_u = float(series[-1]["units"] or 0)
                if prev_u > 0:
                    pct = ((curr_u - prev_u) / prev_u) * 100.0
                    if best_growth is None or pct > best_growth[1]:
                        best_growth = (cat_name, pct, prev_u, curr_u)

        if best_growth and best_growth[1] > 0:
            cat_name, pct, prev_u, curr_u = best_growth
            candidates.append(
                {
                    "category_type": BusinessRecommendation.CategoryType.GROWING_CATEGORY,
                    "title": f"Expand Inventory Depth in Growing Category: {cat_name} (+{pct:.1f}% MoM)"[:220],
                    "reason": (
                        f"Monthly unit volume in {cat_name} rose from {prev_u:.0f} to {curr_u:.0f} units "
                        "in the latest observed calendar month."
                    ),
                    "expected_benefit": "Reduces stockout risk and supports expanding category momentum with curated displays.",
                    "supporting_data": {
                        "category": cat_name,
                        "previous_month_units": prev_u,
                        "latest_month_units": curr_u,
                        "mom_change_pct": round(pct, 1),
                    },
                    "product_codes": [],
                    "segment": None,
                    "evidence_score": min(0.90, round(0.55 + min(pct, 50) / 150.0, 3)),
                }
            )

        # Declining SKU check (latest month vs previous month)
        monthly_prod = list(
            TransactionItem.objects.annotate(month=TruncMonth("transaction__transaction_date"))
            .values("product__product_code", "product__name", "month")
            .annotate(units=Sum("quantity"))
            .order_by("product__product_code", "month")
        )
        prod_months: dict[str, list[dict]] = {}
        for row in monthly_prod:
            if row["month"]:
                prod_months.setdefault(row["product__product_code"], []).append(row)

        worst_drop = None
        for pcode, series in prod_months.items():
            if len(series) >= 2:
                prev_u = float(series[-2]["units"] or 0)
                curr_u = float(series[-1]["units"] or 0)
                if prev_u >= 5:
                    pct = ((curr_u - prev_u) / prev_u) * 100.0
                    if pct < -15.0 and (worst_drop is None or pct < worst_drop[2]):
                        worst_drop = (pcode, series[-1]["product__name"], pct, prev_u, curr_u)

        if worst_drop:
            pcode, pname, pct, prev_u, curr_u = worst_drop
            candidates.append(
                {
                    "category_type": BusinessRecommendation.CategoryType.DECLINING_PRODUCT,
                    "title": f"Review Merchandising for Declining SKU: {pname} ({pct:.1f}% MoM)"[:220],
                    "reason": (
                        f"Unit sales for {pname} ({pcode}) declined from {prev_u:.0f} to {curr_u:.0f} units "
                        "between the prior two observed months."
                    ),
                    "expected_benefit": "Prompts timely review of shelf visibility, pricing parity, or bundle pairing.",
                    "supporting_data": {
                        "product_code": pcode,
                        "previous_month_units": prev_u,
                        "latest_month_units": curr_u,
                        "mom_change_pct": round(pct, 1),
                    },
                    "product_codes": [pcode],
                    "segment": None,
                    "evidence_score": 0.68,
                }
            )

        with transaction.atomic():
            BusinessRecommendation.objects.filter(is_dismissed=False).delete()
            created: list[BusinessRecommendation] = []
            for cand in candidates:
                rec = BusinessRecommendation.objects.create(
                    analysis_run=run,
                    category_type=cand["category_type"],
                    title=cand["title"],
                    reason=cand["reason"],
                    expected_benefit=cand["expected_benefit"],
                    supporting_data=cand["supporting_data"],
                    related_segment=cand["segment"],
                    evidence_score=cand["evidence_score"],
                    evidence_label=_evidence_label(cand["evidence_score"]),
                )
                rel_prods = [product_lookup[c] for c in cand["product_codes"] if c in product_lookup]
                if rel_prods:
                    rec.related_products.add(*rel_prods)
                created.append(rec)

        run.status = AnalysisRun.Status.COMPLETED
        run.completed_at = timezone.now()
        run.duration_ms = int((run.completed_at - started).total_seconds() * 1000)
        run.result_summary = {"recommendations_generated": len(created)}
        run.save()

        log_activity(
            f"Generated {len(created)} ML-backed business recommendations",
            module="recommendations",
            user=user,
            details=run.result_summary,
            request=request,
        )
        return run, created
    except Exception as exc:
        run.status = AnalysisRun.Status.FAILED
        run.error_message = str(exc)
        run.completed_at = timezone.now()
        run.save()
        log_activity(
            f"Recommendation generation failed: {exc}",
            module="recommendations",
            user=user,
            severity=ActivityLog.Severity.ERROR,
            request=request,
        )
        raise
