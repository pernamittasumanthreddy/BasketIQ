import pytest
from django.urls import reverse

from accounts.models import User


@pytest.mark.django_db
def test_product_performance_template_content(client):
    u = User.objects.create_user(username="v_prod", email="v_prod@basketiq.local", password="StrongPassword!2026")
    client.force_login(u)
    assert b"Product Performance Analytics" in client.get(reverse("products:performance")).content
