import pytest
from django.urls import reverse


@pytest.mark.django_db
def test_auth_templates_contain_expected_headings(client):
    assert b"Sign in to Workspace" in client.get(reverse("accounts:login")).content
    assert b"Create Analyst Account" in client.get(reverse("accounts:register")).content
    assert b"Local Password Reset" in client.get(reverse("accounts:password_reset")).content
