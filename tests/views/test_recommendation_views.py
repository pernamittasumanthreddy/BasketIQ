import pytest
from django.urls import reverse

from accounts.models import User


@pytest.mark.django_db
def test_recommendations_template_content(client):
    u = User.objects.create_user(username="v_rec", email="v_rec@basketiq.local", password="StrongPassword!2026")
    client.force_login(u)
    assert b"Business Recommendations" in client.get(reverse("recommendations:index")).content
