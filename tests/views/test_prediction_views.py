import pytest
from django.urls import reverse

from accounts.models import User


@pytest.mark.django_db
def test_prediction_template_content(client):
    u = User.objects.create_user(username="v_pr", email="v_pr@basketiq.local", password="StrongPassword!2026")
    client.force_login(u)
    assert b"Purchase Pattern Prediction" in client.get(reverse("predictions:index")).content
