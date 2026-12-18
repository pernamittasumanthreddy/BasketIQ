import pytest
from django.urls import reverse

from accounts.models import User


@pytest.mark.django_db
def test_admin_console_tabs_render_for_admin(client):
    admin = User.objects.create_user(username="v_adm", email="v_adm@basketiq.local", password="StrongPassword!2026", role=User.Role.ADMIN)
    client.force_login(admin)
    content = client.get(reverse("administration:index")).content
    assert b"App Settings" in content
    assert b"Activity Logs" in content
