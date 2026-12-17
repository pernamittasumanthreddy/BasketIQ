"""Management command to bootstrap development users, synthetic data, and ML outputs."""

from django.core.management.base import BaseCommand

from accounts.models import User
from basket_analysis.services import execute_apriori_analysis
from core.services import ensure_default_settings
from customer_segmentation.services import execute_kmeans_segmentation
from datasets.models import Dataset
from datasets.services import generate_and_ingest_synthetic_dataset
from predictions.services import execute_prediction_pipeline
from recommendations.services import generate_business_recommendations


class Command(BaseCommand):
    help = "Seed local development users, synthetic retail transactions, and ML analysis runs."

    def add_arguments(self, parser):
        parser.add_argument("--customers", type=int, default=160)
        parser.add_argument("--seed", type=int, default=42)

    def handle(self, *args, **options):
        ensure_default_settings()

        admin_user, created = User.objects.get_or_create(
            username="admin",
            defaults={
                "email": "admin@basketiq.local",
                "first_name": "Elena",
                "last_name": "Mercer",
                "role": User.Role.ADMIN,
                "is_staff": True,
                "is_superuser": True,
            },
        )
        if created:
            admin_user.set_password("BasketIQ!Admin2026")
            admin_user.save()
            self.stdout.write(self.style.SUCCESS("Created dev admin user: admin / BasketIQ!Admin2026"))

        analyst_user, created_a = User.objects.get_or_create(
            username="analyst",
            defaults={
                "email": "analyst@basketiq.local",
                "first_name": "Marcus",
                "last_name": "Hale",
                "role": User.Role.ANALYST,
            },
        )
        if created_a:
            analyst_user.set_password("BasketIQ!Analyst2026")
            analyst_user.save()
            self.stdout.write(self.style.SUCCESS("Created dev analyst user: analyst / BasketIQ!Analyst2026"))

        if not Dataset.objects.filter(status=Dataset.Status.PROCESSED).exists():
            ds, imp = generate_and_ingest_synthetic_dataset(
                user=admin_user,
                num_customers=options["customers"],
                seed=options["seed"],
            )
            self.stdout.write(
                self.style.SUCCESS(
                    f"Ingested synthetic dataset '{ds.name}': {imp.inserted_transactions} baskets, {imp.inserted_items} items."
                )
            )
        else:
            self.stdout.write("Processed dataset already exists; skipping synthetic ingestion.")

        ap_run, ap_res = execute_apriori_analysis(user=admin_user, min_support=0.02, min_confidence=0.25, min_lift=1.10)
        self.stdout.write(
            self.style.SUCCESS(
                f"Apriori Run #{ap_run.pk}: {len(ap_res['frequent_itemsets'])} itemsets, {len(ap_res['association_rules'])} rules."
            )
        )

        km_run, km_res = execute_kmeans_segmentation(user=admin_user, n_clusters=4)
        self.stdout.write(
            self.style.SUCCESS(
                f"K-Means Run #{km_run.pk}: {km_res.get('total_customers', 0)} customers segmented (silhouette={km_res.get('silhouette_score')})."
            )
        )

        pr_run, pr_res = execute_prediction_pipeline(user=admin_user, algorithm="RandomForestClassifier")
        self.stdout.write(self.style.SUCCESS(f"Predictions Run #{pr_run.pk}: {pr_res.get('message')}"))

        rec_run, recs = generate_business_recommendations(user=admin_user)
        self.stdout.write(self.style.SUCCESS(f"Recommendations Run #{rec_run.pk}: {len(recs)} insights generated."))
