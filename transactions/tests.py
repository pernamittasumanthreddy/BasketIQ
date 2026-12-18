from django.test import TestCase
from django.urls import reverse

from accounts.models import User


class TransactionsAppTests(TestCase):
    def test_transactions_list_and_export(self):
        user = User.objects.create_user(username="txn_u", email="txn@basketiq.local", password="StrongPassword!2026")
        self.client.force_login(user)
        self.assertEqual(self.client.get(reverse("transactions:list")).status_code, 200)
        self.assertEqual(self.client.get(reverse("transactions:export_csv")).status_code, 200)
