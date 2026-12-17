"""Views for Business Insights and ML-backed Recommendation Engine."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from recommendations.models import BusinessRecommendation
from recommendations.services import generate_business_recommendations


@login_required
def recommendations_index_view(request):
    if request.method == "POST" and request.POST.get("action") == "generate":
        _, created = generate_business_recommendations(user=request.user, request=request)
        if created:
            messages.success(request, f"Synthesized {len(created)} evidence-backed recommendations from active ML outputs.")
        else:
            messages.warning(request, "Run Apriori, K-Means, or Predictions after importing data to generate recommendations.")
        return redirect("recommendations:index")

    cat_filter = request.GET.get("type") or ""
    qs = BusinessRecommendation.objects.filter(is_dismissed=False).prefetch_related("related_products").select_related("related_segment")
    if cat_filter:
        qs = qs.filter(category_type=cat_filter)

    return render(
        request,
        "recommendations/index.html",
        {
            "recommendations": qs,
            "type_choices": BusinessRecommendation.CategoryType.choices,
            "selected_type": cat_filter,
        },
    )


@login_required
@require_POST
def dismiss_recommendation_view(request, pk: int):
    rec = get_object_or_404(BusinessRecommendation, pk=pk)
    rec.is_dismissed = True
    rec.save(update_fields=["is_dismissed"])
    messages.info(request, "Recommendation archived.")
    return redirect("recommendations:index")
