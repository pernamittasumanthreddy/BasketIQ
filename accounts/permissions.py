"""Role-based access control decorators, mixins, and DRF permissions."""

from functools import wraps

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.exceptions import PermissionDenied
from django.shortcuts import redirect
from rest_framework.permissions import BasePermission


def admin_required(view_func):
    """Restrict a Django view to users with the Admin role."""

    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not getattr(request.user, "is_admin_role", False):
            messages.error(request, "Administrator privileges are required to access this section.")
            raise PermissionDenied("Administrator role required.")
        return view_func(request, *args, **kwargs)

    return _wrapped


def analyst_or_admin_required(view_func):
    """Ensure user is authenticated with Analyst or Admin role."""

    @login_required
    @wraps(view_func)
    def _wrapped(request, *args, **kwargs):
        if not (getattr(request.user, "is_admin_role", False) or getattr(request.user, "is_analyst_role", False)):
            return redirect("accounts:login")
        return view_func(request, *args, **kwargs)

    return _wrapped


class IsAdminRole(BasePermission):
    """DRF permission requiring Admin role."""

    message = "Administrator privileges are required for this API endpoint."

    def has_permission(self, request, view):
        return bool(
            request.user
            and request.user.is_authenticated
            and getattr(request.user, "is_admin_role", False)
        )
