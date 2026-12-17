"""Report builder supporting CSV, styled Excel (.xlsx), and ReportLab PDF with embedded charts."""

from __future__ import annotations

import csv
import io
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import openpyxl
from django.conf import settings
from django.utils import timezone
from openpyxl.styles import Font, PatternFill
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Image as RLImage
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from basket_analysis.models import AssociationRule, FrequentItemset
from core.models import AnalysisRun
from core.services import log_activity
from customer_segmentation.models import CustomerCluster, CustomerSegment
from dashboard.services import compute_dashboard_metrics
from predictions.models import MLModelVersion, Prediction
from products.services import compute_product_performance
from recommendations.models import BusinessRecommendation
from reports.models import GeneratedReport


def _collect_report_payload(report_type: str, filters: dict[str, Any]) -> dict[str, Any]:
    """Assemble title, summary metrics, headers, rows, and optional chart spec from DB."""
    date_from = filters.get("date_from") or None
    date_to = filters.get("date_to") or None
    category_id = filters.get("category") or None
    store_id = filters.get("store") or None

    if report_type == GeneratedReport.ReportType.ASSOCIATION_RULES:
        run = AnalysisRun.objects.filter(run_type=AnalysisRun.RunType.APRIORI, status=AnalysisRun.Status.COMPLETED).first()
        rules = list(AssociationRule.objects.filter(analysis_run=run).order_by("-lift")[:100]) if run else []
        headers = ["Antecedents", "Consequents", "Support %", "Confidence %", "Lift", "Leverage"]
        rows = [
            [
                " + ".join(r.antecedent_names),
                " + ".join(r.consequent_names),
                f"{r.support * 100:.2f}%",
                f"{r.confidence * 100:.1f}%",
                f"{r.lift:.2f}",
                f"{r.leverage:.4f}",
            ]
            for r in rules
        ]
        summary = {"Total Rules": len(rules), "Run ID": run.pk if run else "None"}
        chart_data = {
            "title": "Top Association Rules by Lift",
            "labels": [f"{r.antecedent_names[0][:12]}->{r.consequent_names[0][:12]}" for r in rules[:7]],
            "values": [round(r.lift, 2) for r in rules[:7]],
        }
        return {"title": "BasketIQ Association Rules Report", "summary": summary, "headers": headers, "rows": rows, "chart": chart_data}

    if report_type == GeneratedReport.ReportType.FREQUENT_ITEMSETS:
        run = AnalysisRun.objects.filter(run_type=AnalysisRun.RunType.APRIORI, status=AnalysisRun.Status.COMPLETED).first()
        itemsets = list(FrequentItemset.objects.filter(analysis_run=run).order_by("-support")[:100]) if run else []
        headers = ["Itemset", "Length", "Support %", "Baskets"]
        rows = [
            [", ".join(fi.item_names), fi.length, f"{fi.support * 100:.2f}%", fi.transaction_count]
            for fi in itemsets
        ]
        summary = {"Frequent Itemsets": len(itemsets), "Run ID": run.pk if run else "None"}
        chart_data = {
            "title": "Top Frequent Itemsets by Support (%)",
            "labels": [", ".join(fi.item_names)[:18] for fi in itemsets[:7]],
            "values": [round(fi.support * 100, 2) for fi in itemsets[:7]],
        }
        return {"title": "BasketIQ Frequent Itemsets Report", "summary": summary, "headers": headers, "rows": rows, "chart": chart_data}

    if report_type == GeneratedReport.ReportType.CUSTOMER_SEGMENTATION:
        run = AnalysisRun.objects.filter(run_type=AnalysisRun.RunType.KMEANS, status=AnalysisRun.Status.COMPLETED).first()
        segs = list(CustomerSegment.objects.filter(analysis_run=run)) if run else []
        clusters = list(CustomerCluster.objects.filter(analysis_run=run).select_related("customer", "segment")[:200]) if run else []
        headers = ["Customer ID", "Segment", "Recency (days)", "Frequency", "Monetary ($)", "Avg Basket Size", "Top Category"]
        rows = [
            [c.customer.customer_code, c.segment.name, c.recency_days, c.frequency, f"{c.monetary:.2f}", c.avg_basket_size, c.preferred_category]
            for c in clusters
        ]
        summary = {"Segments": len(segs), "Clustered Customers": len(clusters)}
        chart_data = {
            "title": "Customer Count by Segment",
            "labels": [s.name[:20] for s in segs],
            "values": [s.customer_count for s in segs],
        }
        return {"title": "BasketIQ Customer Segmentation Report", "summary": summary, "headers": headers, "rows": rows, "chart": chart_data}

    if report_type == GeneratedReport.ReportType.PRODUCT_PERFORMANCE:
        perf = compute_product_performance(
            category_id=category_id,
            store_id=store_id,
            date_from=date_from,
            date_to=date_to,
        )
        headers = ["SKU", "Product Name", "Category", "Avg Price ($)", "Units Sold", "Orders", "Freq %", "Revenue ($)"]
        rows = [
            [
                p["product_code"],
                p["name"],
                p["category"],
                f"{p['avg_selling_price']:.2f}",
                p["units_sold"],
                p["order_count"],
                f"{p['purchase_frequency_pct']}%",
                f"{p['total_revenue']:.2f}",
            ]
            for p in perf["products"][:100]
        ]
        summary = {"Total Baskets": perf["total_baskets"], "Products Evaluated": len(perf["products"])}
        chart_data = {
            "title": "Top Products by Revenue ($)",
            "labels": [p["name"][:18] for p in perf["high_revenue"][:7]],
            "values": [p["total_revenue"] for p in perf["high_revenue"][:7]],
        }
        return {"title": "BasketIQ Product Performance Report", "summary": summary, "headers": headers, "rows": rows, "chart": chart_data}

    if report_type == GeneratedReport.ReportType.PURCHASE_PREDICTION:
        mv = MLModelVersion.objects.filter(is_active=True, model_name="repeat_purchase").first()
        preds = list(Prediction.objects.filter(model_version=mv).select_related("customer")[:200]) if mv else []
        headers = ["Customer ID", "Repeat Prob", "Est 30d Freq", "Likely Next Category", "Decline Prob", "Trend"]
        rows = [
            [
                p.customer.customer_code,
                f"{(p.repeat_purchase_probability or 0) * 100:.1f}%",
                p.predicted_frequency_30d,
                p.predicted_top_category,
                f"{(p.declining_activity_probability or 0) * 100:.1f}%",
                p.get_activity_trend_display(),
            ]
            for p in preds
        ]
        summary = {
            "Algorithm": mv.algorithm if mv else "None",
            "Temporal Cutoff": mv.cutoff_date.isoformat() if mv else "N/A",
            "Test ROC-AUC": mv.metrics.get("roc_auc", "N/A") if mv else "N/A",
            "Scored Customers": len(preds),
        }
        return {"title": "BasketIQ Purchase Prediction Report", "summary": summary, "headers": headers, "rows": rows, "chart": None}

    if report_type == GeneratedReport.ReportType.BUSINESS_RECOMMENDATIONS:
        recs = list(BusinessRecommendation.objects.filter(is_dismissed=False)[:100])
        headers = ["Category", "Title", "Evidence", "Score", "Reason", "Expected Benefit"]
        rows = [
            [r.get_category_type_display(), r.title, r.evidence_label, r.evidence_score, r.reason[:120], r.expected_benefit[:120]]
            for r in recs
        ]
        summary = {"Active Recommendations": len(recs)}
        return {"title": "BasketIQ Business Recommendations Report", "summary": summary, "headers": headers, "rows": rows, "chart": None}

    # Default: complete_analytics
    dash = compute_dashboard_metrics(
        date_from=date_from,
        date_to=date_to,
        category_id=category_id,
        store_id=store_id,
    )
    kpis = dash["kpis"]
    headers = ["Metric", "Value"]
    rows = [
        ["Total Transactions", kpis["total_transactions"]],
        ["Total Customers", kpis["total_customers"]],
        ["Total Distinct Products", kpis["total_products"]],
        ["Total Revenue ($)", f"{kpis['total_revenue']:,.2f}"],
        ["Average Basket Value ($)", f"{kpis['avg_basket_value']:,.2f}"],
        ["Average Items per Basket", kpis["avg_items_per_basket"]],
        ["Customer Repeat Retention (%)", f"{kpis['retention_rate_pct']}%"],
        ["Most Purchased Product", f"{kpis['most_purchased_product']} ({kpis['most_purchased_units']} units)"],
        ["Top Basket Combination", kpis["top_combination"]],
    ]
    chart_data = {
        "title": "Monthly Revenue Trend ($)",
        "labels": [m["month"] for m in dash["charts"]["monthly_sales"]],
        "values": [m["revenue"] for m in dash["charts"]["monthly_sales"]],
    }
    return {"title": "BasketIQ Complete Analytics Report", "summary": kpis, "headers": headers, "rows": rows, "chart": chart_data}


def _render_chart_png(chart_data: dict[str, Any]) -> bytes | None:
    if not chart_data or not chart_data.get("labels"):
        return None
    fig, ax = plt.subplots(figsize=(6.4, 2.8), dpi=150)
    fig.patch.set_facecolor("#fbf8f1")
    ax.set_facecolor("#fbf8f1")
    labels = chart_data["labels"]
    values = chart_data["values"]
    bars = ax.bar(range(len(labels)), values, color="#1b4332", width=0.58)
    if bars:
        bars[0].set_color("#bc6c25")
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels(labels, rotation=20, ha="right", fontsize=8, color="#242926")
    ax.tick_params(axis="y", labelsize=8, colors="#242926")
    ax.set_title(chart_data["title"], fontsize=10, fontweight="bold", color="#1b4332", pad=10)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_color("#d9d2c3")
    ax.spines["bottom"].set_color("#d9d2c3")
    plt.tight_layout()
    buf = io.BytesIO()
    fig.savefig(buf, format="png")
    plt.close(fig)
    buf.seek(0)
    return buf.read()


def generate_report_file(
    user,
    report_type: str,
    export_format: str,
    filters: dict[str, Any] | None = None,
    custom_title: str = "",
    request=None,
) -> GeneratedReport:
    """Create a downloadable CSV, XLSX, or PDF report locally and record GeneratedReport."""
    filters = filters or {}
    payload = _collect_report_payload(report_type, filters)
    title = custom_title.strip() or payload["title"]
    stamp = timezone.now().strftime("%Y%m%d_%H%M%S")

    reports_dir = Path(settings.MEDIA_ROOT) / "reports"
    reports_dir.mkdir(parents=True, exist_ok=True)
    filename = f"basketiq_{report_type}_{stamp}.{export_format}"
    out_path = reports_dir / filename

    if export_format == GeneratedReport.ExportFormat.CSV:
        with out_path.open("w", newline="", encoding="utf-8") as fh:
            writer = csv.writer(fh)
            writer.writerow([title])
            writer.writerow(["Generated At", timezone.now().strftime("%Y-%m-%d %H:%M UTC")])
            writer.writerow([])
            writer.writerow(payload["headers"])
            writer.writerows(payload["rows"])

    elif export_format == GeneratedReport.ExportFormat.XLSX:
        wb = openpyxl.Workbook()
        ws = wb.active
        ws.title = "Report"
        header_fill = PatternFill(start_color="1B4332", end_color="1B4332", fill_type="solid")
        header_font = Font(color="FBF8F1", bold=True)

        ws.append([title])
        ws["A1"].font = Font(size=14, bold=True, color="1B4332")
        ws.append(["Generated At", timezone.now().strftime("%Y-%m-%d %H:%M UTC")])
        ws.append(["Filters", str(filters or "None")])
        ws.append([])
        ws.append(["Summary Metrics"])
        for k, v in payload["summary"].items():
            ws.append([str(k), str(v)])
        ws.append([])
        ws.append(payload["headers"])
        header_row_idx = ws.max_row
        for col_idx in range(1, len(payload["headers"]) + 1):
            cell = ws.cell(row=header_row_idx, column=col_idx)
            cell.fill = header_fill
            cell.font = header_font
        for row in payload["rows"]:
            ws.append(row)
        wb.save(out_path)

    else:
        # PDF with ReportLab + optional Matplotlib chart
        doc = SimpleDocTemplate(str(out_path), pagesize=letter, topMargin=0.6 * inch, bottomMargin=0.6 * inch)
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle("BasketTitle", parent=styles["Heading1"], textColor=colors.HexColor("#1b4332"), fontSize=17)
        meta_style = ParagraphStyle("BasketMeta", parent=styles["Normal"], textColor=colors.HexColor("#5c645e"), fontSize=9)
        story = [
            Paragraph(title, title_style),
            Spacer(1, 6),
            Paragraph(
                f"Generated: {timezone.now().strftime('%Y-%m-%d %H:%M UTC')} | Filters: {filters or 'All Records'}",
                meta_style,
            ),
            Spacer(1, 12),
        ]

        summary_rows = [["Metric", "Value"]] + [[str(k), str(v)] for k, v in list(payload["summary"].items())[:8]]
        sum_tbl = Table(summary_rows, colWidths=[2.6 * inch, 4.2 * inch])
        sum_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1b4332")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#d9d2c3")),
                    ("BACKGROUND", (0, 1), (-1, -1), colors.HexColor("#fbf8f1")),
                ]
            )
        )
        story.extend([sum_tbl, Spacer(1, 14)])

        chart_png = _render_chart_png(payload.get("chart"))
        if chart_png:
            story.extend([RLImage(io.BytesIO(chart_png), width=6.2 * inch, height=2.7 * inch), Spacer(1, 14)])

        table_data = [payload["headers"]] + [[str(c)[:45] for c in r] for r in payload["rows"][:45]]
        col_w = (6.8 * inch) / max(1, len(payload["headers"]))
        data_tbl = Table(table_data, colWidths=[col_w] * len(payload["headers"]), repeatRows=1)
        data_tbl.setStyle(
            TableStyle(
                [
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#2d6a4f")),
                    ("TEXTCOLOR", (0, 0), (-1, 0), colors.whitesmoke),
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTSIZE", (0, 0), (-1, -1), 7.5),
                    ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#d9d2c3")),
                    ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#f7f3e9")]),
                ]
            )
        )
        story.append(data_tbl)
        doc.build(story)

    rel_path = f"reports/{filename}"
    report = GeneratedReport.objects.create(
        title=title,
        report_type=report_type,
        export_format=export_format,
        filters_applied=filters,
        summary_metrics=payload["summary"],
        file_path=rel_path,
        file_size_bytes=out_path.stat().st_size,
        generated_by=user,
    )
    log_activity(
        f"Generated {export_format.upper()} report: {title}",
        module="reports",
        user=user,
        details={"report_id": report.pk, "type": report_type},
        request=request,
    )
    return report
