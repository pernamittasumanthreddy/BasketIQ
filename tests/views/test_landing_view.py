import pytest
from django.urls import reverse


@pytest.mark.django_db
def test_landing_page_editorial_content(client):
    resp = client.get(reverse("core:landing"))
    assert resp.status_code == 200
    assert b"Every Basket Tells a Story." in resp.content
    assert b"Understand Every Basket." in resp.content
    assert b"hero-grocery.jpg" in resp.content
