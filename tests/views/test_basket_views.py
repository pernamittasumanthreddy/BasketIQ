import pytest
from django.urls import reverse

from accounts.models import User


@pytest.mark.django_db
def test_basket_templates_content(client):
    u = User.objects.create_user(username="v_ba", email="v_ba@basketiq.local", password="StrongPassword!2026")
    client.force_login(u)
    assert b"Market Basket Intelligence" in client.get(reverse("basket_analysis:index")).content
    assert b"Product Relationship Explorer" in client.get(reverse("basket_analysis:relationships")).content
