"""Views for authentication, registration, profile, and local password reset."""

from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from accounts.forms import (
    LocalPasswordResetConfirmForm,
    LocalPasswordResetRequestForm,
    LoginForm,
    RegistrationForm,
    UserAccountForm,
    UserProfileForm,
)
from accounts.models import LocalPasswordResetToken, User
from core.models import ActivityLog
from core.services import log_activity


def register_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard:overview")
    form = RegistrationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.save()
        login(request, user)
        log_activity("New user registered", module="accounts", user=user, request=request)
        messages.success(request, f"Welcome to BasketIQ, {user.first_name or user.username}.")
        return redirect("dashboard:overview")
    return render(request, "accounts/register.html", {"form": form})


def login_view(request):
    if request.user.is_authenticated:
        return redirect("dashboard:overview")
    form = LoginForm(request=request, data=request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = form.get_user()
        login(request, user)
        log_activity("User signed in", module="accounts", user=user, request=request)
        next_url = request.GET.get("next") or request.POST.get("next")
        if next_url and next_url.startswith("/"):
            return redirect(next_url)
        return redirect("dashboard:overview")
    return render(request, "accounts/login.html", {"form": form, "next": request.GET.get("next", "")})


def logout_view(request):
    if request.user.is_authenticated:
        log_activity("User signed out", module="accounts", user=request.user, request=request)
        logout(request)
        messages.info(request, "You have been signed out of BasketIQ.")
    return redirect("core:landing")


@login_required
def profile_view(request):
    account_form = UserAccountForm(request.POST or None, instance=request.user, prefix="acct")
    profile_form = UserProfileForm(request.POST or None, instance=request.user.profile, prefix="prof")
    if request.method == "POST":
        if account_form.is_valid() and profile_form.is_valid():
            account_form.save()
            profile_form.save()
            log_activity("Updated user profile", module="accounts", user=request.user, request=request)
            messages.success(request, "Your profile has been updated.")
            return redirect("accounts:profile")
    recent_logs = ActivityLog.objects.filter(user=request.user)[:12]
    return render(
        request,
        "accounts/profile.html",
        {
            "account_form": account_form,
            "profile_form": profile_form,
            "recent_logs": recent_logs,
        },
    )


def password_reset_request_view(request):
    form = LocalPasswordResetRequestForm(request.POST or None)
    local_reset_url = None
    submitted = False
    if request.method == "POST" and form.is_valid():
        submitted = True
        email = form.cleaned_data["email"].strip().lower()
        user = User.objects.filter(email__iexact=email, is_active=True).first()
        if user:
            token_obj = LocalPasswordResetToken.issue_for_user(user)
            reset_path = reverse("accounts:password_reset_confirm", kwargs={"token": token_obj.token})
            log_activity("Local password reset token issued", module="accounts", user=user, request=request)
            if settings.DEBUG:
                local_reset_url = request.build_absolute_uri(reset_path)
            messages.info(
                request,
                "If an account exists for that email, a local password reset link has been generated.",
            )
    return render(
        request,
        "accounts/password_reset_request.html",
        {
            "form": form,
            "submitted": submitted,
            "local_reset_url": local_reset_url,
        },
    )


def password_reset_confirm_view(request, token: str):
    token_obj = get_object_or_404(LocalPasswordResetToken, token=token)
    if not token_obj.is_valid:
        messages.error(request, "This password reset token has expired or already been used.")
        return redirect("accounts:password_reset")
    form = LocalPasswordResetConfirmForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        user = token_obj.user
        user.set_password(form.cleaned_data["new_password"])
        user.save(update_fields=["password", "updated_at"])
        token_obj.is_used = True
        token_obj.save(update_fields=["is_used"])
        log_activity("Password updated via local reset token", module="accounts", user=user, request=request)
        messages.success(request, "Your password has been updated. Please sign in.")
        return redirect("accounts:login")
    return render(
        request,
        "accounts/password_reset_confirm.html",
        {"form": form, "token_obj": token_obj},
    )
