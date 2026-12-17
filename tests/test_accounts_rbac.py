"""Automated tests for authentication, local password reset, and Admin/Analyst RBAC."""

import pytest
from django.urls import reverse

from accounts.models import LocalPasswordResetToken, User


@pytest.mark.django_db
def test_registration_login_logout_and_password_hashing(client):
    resp = client.post(
        reverse("accounts:register"),
        {
            "username": "new_analyst",
            "email": "new_analyst@basketiq.local",
            "first_name": "Nora",
            "last_name": "Vance",
            "password": "StrongPassword!2026",
            "confirm_password": "StrongPassword!2026",
        },
    )
    assert resp.status_code == 302
    user = User.objects.get(username="new_analyst")
    assert user.role == User.Role.ANALYST
    assert user.password != "StrongPassword!2026"
    assert user.check_password("StrongPassword!2026")

    # Protected route works while logged in
    dash_resp = client.get(reverse("dashboard:overview"))
    assert dash_resp.status_code == 200

    # Logout redirects to landing and blocks protected dashboard
    client.get(reverse("accounts:logout"))
    anon_dash = client.get(reverse("dashboard:overview"))
    assert anon_dash.status_code == 302
    assert "/accounts/login/" in anon_dash.url


@pytest.mark.django_db
def test_local_password_reset_flow(client):
    user = User.objects.create_user(
        username="reset_user",
        email="reset@basketiq.local",
        password="OldPassword!123",
    )
    resp = client.post(reverse("accounts:password_reset"), {"email": "reset@basketiq.local"})
    assert resp.status_code == 200
    token_obj = LocalPasswordResetToken.objects.get(user=user, is_used=False)

    confirm_url = reverse("accounts:password_reset_confirm", kwargs={"token": token_obj.token})
    resp2 = client.post(
        confirm_url,
        {"new_password": "NewPassword!987", "confirm_password": "NewPassword!987"},
    )
    assert resp2.status_code == 302
    user.refresh_from_db()
    assert user.check_password("NewPassword!987")
    token_obj.refresh_from_db()
    assert token_obj.is_used is True


@pytest.mark.django_db
def test_rbac_blocks_analyst_from_admin_mutations(client):
    analyst = User.objects.create_user(
        username="analyst_rbac",
        email="analyst_rbac@basketiq.local",
        password="StrongPassword!2026",
        role=User.Role.ANALYST,
    )
    admin = User.objects.create_user(
        username="admin_rbac",
        email="admin_rbac@basketiq.local",
        password="StrongPassword!2026",
        role=User.Role.ADMIN,
    )

    client.force_login(analyst)
    r_cat = client.post(reverse("administration:create_category"), {"name": "Blocked Cat"})
    assert r_cat.status_code == 403
    r_role = client.post(reverse("administration:update_user_role", kwargs={"pk": admin.pk}), {"role": "analyst"})
    assert r_role.status_code == 403

    client.force_login(admin)
    r_cat_ok = client.post(reverse("administration:create_category"), {"name": "Gourmet Cheese", "display_color": "#163a2c"})
    assert r_cat_ok.status_code == 302
