"""Management command to execute Apriori, K-Means, Predictions, and Recommendations on demand."""

from django.core.management.base import BaseCommand

from accounts.models import User
from basket_analysis.services import execute_apriori_analysis
from customer_segmentation.services import execute_kmeans_segmentation
from predictions.services import execute_prediction_pipeline
from recommendations.services import generate_business_recommendations


class Command(BaseCommand):
    help = "Run full ML analytics pipeline (Apriori, K-Means, Predictions, Recommendations) against DB."

    def add_arguments(self, parser):
        parser.add_argument("--min-support", type=float, default=0.025)
        parser.add_argument("--min-confidence", type=float, default=0.25)
        parser.add_argument("--min-lift", type=float, default=1.10)
        parser.add_argument("--clusters", type=int, default=4)
        parser.add_argument("--algorithm", default="RandomForestClassifier")

    def handle(self, *args, **options):
        actor = User.objects.filter(role=User.Role.ADMIN).first() or User.objects.first()

        ap_run, ap_res = execute_apriori_analysis(
            user=actor,
            min_support=options["min_support"],
            min_confidence=options["min_confidence"],
            min_lift=options["min_lift"],
        )
        self.stdout.write(f"Apriori #{ap_run.pk}: {len(ap_res['association_rules'])} rules")

        km_run, km_res = execute_kmeans_segmentation(user=actor, n_clusters=options["clusters"])
        self.stdout.write(f"K-Means #{km_run.pk}: {km_res.get('n_clusters', 0)} clusters")

        pr_run, pr_res = execute_prediction_pipeline(user=actor, algorithm=options["algorithm"])
        self.stdout.write(f"Predictions #{pr_run.pk}: {pr_res.get('message')}")

        rec_run, recs = generate_business_recommendations(user=actor)
        self.stdout.write(f"Recommendations #{rec_run.pk}: {len(recs)} recommendations")
