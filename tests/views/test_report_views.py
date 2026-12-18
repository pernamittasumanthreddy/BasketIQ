import pytest
from django.urls import reverse

from accounts.models import User


@pytest.mark.django_db
def test_reports_template_content(client):
    u = User.objects.create_user(username="v_rep", email="v_rep@basketiq.local", password="StrongPassword!2026")
    client.force_login(u)
    assert b"Downloadable Analytics Reports" in client.get(reverse("reports:index")).content
