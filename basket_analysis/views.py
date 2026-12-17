"""Views for Market Basket Analysis (Apriori) and Product Relationships Explorer."""

import csv
import json

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Q
from django.http import HttpResponse, JsonResponse
from django.shortcuts import get_object_or_404, redirect, render

from basket_analysis.forms import AprioriConfigForm
from basket_analysis.models import AssociationRule, FrequentItemset
from basket_analysis.services import build_product_relationship_graph, execute_apriori_analysis
from core.models import AnalysisRun
from core.services import get_setting_value
from products.models import Product


@login_required
def basket_intelligence_view(request):
    initial = {
        "min_support": get_setting_value("apriori_default_min_support", 0.02),
        "min_confidence": get_setting_value("apriori_default_min_confidence", 0.25),
        "min_lift": get_setting_value("apriori_default_min_lift", 1.10),
        "max_len": 4,
    }
    form = AprioriConfigForm(request.POST or None, initial=initial)

    if request.method == "POST" and form.is_valid():
        ds = form.cleaned_data["dataset"]
        st = form.cleaned_data["store"]
        run, res = execute_apriori_analysis(
            user=request.user,
            min_support=form.cleaned_data["min_support"],
            min_confidence=form.cleaned_data["min_confidence"],
            min_lift=form.cleaned_data["min_lift"],
            max_len=form.cleaned_data["max_len"],
            dataset_id=ds.pk if ds else None,
            store_id=st.pk if st else None,
            request=request,
        )
        if res["association_rules"]:
            messages.success(
                request,
                f"Apriori run #{run.pk} discovered {len(res['frequent_itemsets'])} frequent itemsets "
                f"and {len(res['association_rules'])} association rules.",
            )
        else:
            messages.warning(request, res["message"])
        return redirect(f"{request.path}?run={run.pk}")

    runs = list(
        AnalysisRun.objects.filter(
            run_type=AnalysisRun.RunType.APRIORI,
            status=AnalysisRun.Status.COMPLETED,
        )[:15]
    )
    selected_run_id = request.GET.get("run")
    active_run = None
    if selected_run_id:
        active_run = AnalysisRun.objects.filter(pk=selected_run_id, run_type=AnalysisRun.RunType.APRIORI).first()
    if not active_run and runs:
        active_run = runs[0]

    rules_qs = AssociationRule.objects.none()
    itemsets_qs = FrequentItemset.objects.none()
    if active_run:
        rules_qs = AssociationRule.objects.filter(analysis_run=active_run)
        itemsets_qs = FrequentItemset.objects.filter(analysis_run=active_run)

    q = (request.GET.get("q") or "").strip()
    min_conf_filter = request.GET.get("min_conf") or ""
    min_lift_filter = request.GET.get("min_lift_filter") or ""
    sort = request.GET.get("sort") or "-lift"
    compare_ids_raw = request.GET.getlist("compare")

    if q:
        rules_qs = rules_qs.filter(Q(rule_text__icontains=q))
        itemsets_qs = itemsets_qs.filter(item_names__icontains=q)
    if min_conf_filter:
        try:
            rules_qs = rules_qs.filter(confidence__gte=float(min_conf_filter))
        except ValueError:
            pass
    if min_lift_filter:
        try:
            rules_qs = rules_qs.filter(lift__gte=float(min_lift_filter))
        except ValueError:
            pass

    allowed_sorts = {"-lift", "-confidence", "-support", "lift", "confidence", "-leverage"}
    if sort in allowed_sorts:
        rules_qs = rules_qs.order_by(sort)

    compare_rules = []
    if compare_ids_raw and active_run:
        clean_ids = [int(x) for x in compare_ids_raw if x.isdigit()][:4]
        compare_rules = list(AssociationRule.objects.filter(analysis_run=active_run, pk__in=clean_ids))

    paginator = Paginator(rules_qs, 20)
    rules_page = paginator.get_page(request.GET.get("page"))

    itemset_len_filter = request.GET.get("itemset_len") or ""
    if itemset_len_filter.isdigit():
        itemsets_qs = itemsets_qs.filter(length=int(itemset_len_filter))

    return render(
        request,
        "basket_analysis/index.html",
        {
            "form": form,
            "runs": runs,
            "active_run": active_run,
            "rules_page": rules_page,
            "itemsets": itemsets_qs[:30],
            "compare_rules": compare_rules,
            "filters": {
                "q": q,
                "min_conf": min_conf_filter,
                "min_lift_filter": min_lift_filter,
                "sort": sort,
                "itemset_len": itemset_len_filter,
            },
        },
    )


@login_required
def rule_detail_view(request, pk: int):
    rule = get_object_or_404(AssociationRule.objects.select_related("analysis_run"), pk=pk)
    return render(request, "basket_analysis/rule_detail.html", {"rule": rule})


@login_required
def export_rules_csv_view(request):
    run_id = request.GET.get("run")
    run = (
        AnalysisRun.objects.filter(pk=run_id, run_type=AnalysisRun.RunType.APRIORI).first()
        if run_id
        else AnalysisRun.objects.filter(run_type=AnalysisRun.RunType.APRIORI, status=AnalysisRun.Status.COMPLETED).first()
    )
    response = HttpResponse(content_type="text/csv")
    response["Content-Disposition"] = 'attachment; filename="basketiq_association_rules.csv"'
    writer = csv.writer(response)
    writer.writerow(["antecedents", "consequents", "support", "confidence", "lift", "leverage", "conviction", "jaccard", "rule_text"])
    if run:
        for r in AssociationRule.objects.filter(analysis_run=run).order_by("-lift"):
            writer.writerow([
                " + ".join(r.antecedent_names),
                " + ".join(r.consequent_names),
                f"{r.support:.6f}",
                f"{r.confidence:.6f}",
                f"{r.lift:.4f}",
                f"{r.leverage:.6f}",
                "" if r.conviction is None else f"{r.conviction:.4f}",
                "" if r.jaccard is None else f"{r.jaccard:.4f}",
                r.rule_text,
            ])
    return response


@login_required
def product_relationships_view(request):
    run_id = request.GET.get("run")
    active_run = (
        AnalysisRun.objects.filter(pk=run_id, run_type=AnalysisRun.RunType.APRIORI, status=AnalysisRun.Status.COMPLETED).first()
        if run_id
        else AnalysisRun.objects.filter(run_type=AnalysisRun.RunType.APRIORI, status=AnalysisRun.Status.COMPLETED).first()
    )
    selected_code = (request.GET.get("product") or "").strip().upper()
    products = Product.objects.select_related("category").filter(is_active=True).order_by("name")
    if not selected_code and products.exists():
        # Default to the first antecedent in the strongest rule if available
        top_rule = AssociationRule.objects.filter(analysis_run=active_run).first() if active_run else None
        if top_rule and top_rule.antecedents:
            selected_code = top_rule.antecedents[0]

    selected_product = Product.objects.select_related("category").filter(product_code=selected_code).first()
    graph = build_product_relationship_graph(active_run, selected_product_code=selected_code or None)

    if request.headers.get("Accept") == "application/json" or request.GET.get("format") == "json":
        return JsonResponse(graph)

    return render(
        request,
        "basket_analysis/relationships.html",
        {
            "active_run": active_run,
            "products": products,
            "selected_product": selected_product,
            "selected_code": selected_code,
            "graph": graph,
            "graph_json": json.dumps(graph),
        },
    )
