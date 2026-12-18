import pytest

from accounts.models import LocalPasswordResetToken, User


@pytest.mark.django_db
def test_issuing_new_token_invalidates_previous():
    u = User.objects.create_user(username="tok_u", email="tok@basketiq.local", password="StrongPassword!2026")
    t1 = LocalPasswordResetToken.issue_for_user(u)
    t2 = LocalPasswordResetToken.issue_for_user(u)
    t1.refresh_from_db()
    assert t1.is_used is True
    assert t1.is_valid is False
    assert t2.is_valid is True
