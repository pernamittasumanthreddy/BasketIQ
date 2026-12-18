import pytest

from accounts.models import User


@pytest.mark.django_db
def test_user_roles_initials_and_profile_signal():
    u = User.objects.create_user(
        username="clara.v",
        email="clara@basketiq.local",
        first_name="Clara",
        last_name="Vance",
        password="StrongPassword!2026",
        role=User.Role.ADMIN,
    )
    assert u.is_admin_role is True
    assert u.is_analyst_role is False
    assert u.initials == "CV"
    assert hasattr(u, "profile")
