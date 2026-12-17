"""Django REST Framework serializers and viewsets for BasketIQ /api/v1/."""

from rest_framework import serializers, viewsets
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response

from basket_analysis.models import AssociationRule
from core.models import AnalysisRun
from customer_segmentation.models import CustomerSegment
from dashboard.services import compute_dashboard_metrics
from datasets.models import Dataset
from predictions.models import MLModelVersion, Prediction
from products.models import Product
from products.services import compute_product_performance
from recommendations.models import BusinessRecommendation
from transactions.models import Transaction, TransactionItem


class TransactionItemSerializer(serializers.ModelSerializer):
    product_code = serializers.CharField(source="product.product_code", read_only=True)
    product_name = serializers.CharField(source="product.name", read_only=True)

    class Meta:
        model = TransactionItem
        fields = ["product_code", "product_name", "quantity", "unit_price", "line_total"]


class TransactionSerializer(serializers.ModelSerializer):
    customer_code = serializers.CharField(source="customer.customer_code", read_only=True, default=None)
    store_name = serializers.CharField(source="store.name", read_only=True, default=None)
    items = TransactionItemSerializer(many=True, read_only=True)

    class Meta:
        model = Transaction
        fields = [
            "id",
            "transaction_code",
            "customer_code",
            "store_name",
            "transaction_date",
            "total_amount",
            "item_count",
            "payment_method",
            "items",
        ]


class AssociationRuleSerializer(serializers.ModelSerializer):
    class Meta:
        model = AssociationRule
        fields = [
            "id",
            "analysis_run_id",
            "antecedents",
            "consequents",
            "antecedent_names",
            "consequent_names",
            "support",
            "confidence",
            "lift",
            "leverage",
            "conviction",
            "jaccard",
            "rule_text",
        ]


class CustomerSegmentSerializer(serializers.ModelSerializer):
    class Meta:
        model = CustomerSegment
        fields = [
            "id",
            "cluster_index",
            "name",
            "description",
            "customer_count",
            "avg_recency_days",
            "avg_frequency",
            "avg_monetary",
            "avg_basket_size",
            "top_categories",
            "color_hex",
        ]


class PredictionSerializer(serializers.ModelSerializer):
    customer_code = serializers.CharField(source="customer.customer_code", read_only=True)

    class Meta:
        model = Prediction
        fields = [
            "id",
            "customer_code",
            "repeat_purchase_probability",
            "predicted_frequency_30d",
            "predicted_top_category",
            "declining_activity_probability",
            "activity_trend",
        ]


class BusinessRecommendationSerializer(serializers.ModelSerializer):
    category_label = serializers.CharField(source="get_category_type_display", read_only=True)

    class Meta:
        model = BusinessRecommendation
        fields = [
            "id",
            "category_type",
            "category_label",
            "title",
            "reason",
            "expected_benefit",
            "supporting_data",
            "evidence_score",
            "evidence_label",
        ]


class DatasetSerializer(serializers.ModelSerializer):
    class Meta:
        model = Dataset
        fields = [
            "id",
            "name",
            "source_type",
            "is_synthetic",
            "status",
            "row_count",
            "valid_row_count",
            "invalid_row_count",
            "duplicate_row_count",
            "created_at",
        ]


class ProductSerializer(serializers.ModelSerializer):
    category_name = serializers.CharField(source="category.name", read_only=True)

    class Meta:
        model = Product
        fields = ["id", "product_code", "name", "category_name", "unit_price", "sku_unit", "is_active"]


class TransactionViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Transaction.objects.select_related("customer", "store").prefetch_related("items__product").all()
    serializer_class = TransactionSerializer
    search_fields = ["transaction_code", "customer__customer_code"]
    ordering_fields = ["transaction_date", "total_amount", "item_count"]


class AssociationRuleViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = AssociationRuleSerializer
    search_fields = ["rule_text"]
    ordering_fields = ["lift", "confidence", "support", "leverage"]

    def get_queryset(self):
        run = AnalysisRun.objects.filter(
            run_type=AnalysisRun.RunType.APRIORI,
            status=AnalysisRun.Status.COMPLETED,
        ).first()
        if not run:
            return AssociationRule.objects.none()
        return AssociationRule.objects.filter(analysis_run=run)


class CustomerSegmentViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = CustomerSegmentSerializer

    def get_queryset(self):
        run = AnalysisRun.objects.filter(
            run_type=AnalysisRun.RunType.KMEANS,
            status=AnalysisRun.Status.COMPLETED,
        ).first()
        if not run:
            return CustomerSegment.objects.none()
        return CustomerSegment.objects.filter(analysis_run=run)


class PredictionViewSet(viewsets.ReadOnlyModelViewSet):
    serializer_class = PredictionSerializer
    search_fields = ["customer__customer_code", "predicted_top_category"]

    def get_queryset(self):
        mv = MLModelVersion.objects.filter(is_active=True, model_name="repeat_purchase").first()
        if not mv:
            return Prediction.objects.none()
        return Prediction.objects.filter(model_version=mv).select_related("customer")


class BusinessRecommendationViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = BusinessRecommendation.objects.filter(is_dismissed=False)
    serializer_class = BusinessRecommendationSerializer


class DatasetViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Dataset.objects.all()
    serializer_class = DatasetSerializer


class ProductViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = Product.objects.select_related("category").all()
    serializer_class = ProductSerializer
    search_fields = ["product_code", "name", "category__name"]


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def dashboard_metrics_api(request):
    metrics = compute_dashboard_metrics(
        date_from=request.GET.get("date_from") or None,
        date_to=request.GET.get("date_to") or None,
        category_id=request.GET.get("category") or None,
        segment_id=request.GET.get("segment") or None,
        transaction_code=request.GET.get("transaction_id") or None,
        store_id=request.GET.get("store") or None,
    )
    return Response(metrics)


@api_view(["GET"])
@permission_classes([IsAuthenticated])
def product_performance_api(request):
    perf = compute_product_performance(
        category_id=request.GET.get("category") or None,
        store_id=request.GET.get("store") or None,
        date_from=request.GET.get("date_from") or None,
        date_to=request.GET.get("date_to") or None,
        search=request.GET.get("q") or None,
    )
    return Response(
        {
            "total_baskets": perf["total_baskets"],
            "products": perf["products"][:100],
            "category_comparison": perf["category_comparison"],
        }
    )
