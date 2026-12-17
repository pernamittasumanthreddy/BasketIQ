"""Administration console and application settings views with strict Admin RBAC."""

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db.models import Count, ProtectedError, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.utils.text import slugify
from django.views.decorators.http import require_POST

from accounts.models import User
from accounts.permissions import admin_required
from core.models import ActivityLog, AnalysisRun, Store, SystemSetting
from core.services import ensure_default_settings, log_activity
from datasets.models import DatasetImport
from predictions.models import MLModelVersion
from products.models import ProductCategory


@login_required
def settings_console_view(request):
    """Settings & Administration console; full governance restricted to Admin role."""
    ensure_default_settings()
    tab = request.GET.get("tab") or ("users" if request.user.is_admin_role else "workspace")
    q = (request.GET.get("q") or "").strip()
    severity_filter = request.GET.get("severity") or ""

    if not request.user.is_admin_role:
        return render(
            request,
            "administration/index.html",
            {
                "is_admin": False,
                "tab": "workspace",
                "stores": Store.objects.filter(is_active=True),
            },
        )

    users_qs = User.objects.all().order_by("-date_joined")
    if q and tab == "users":
        users_qs = users_qs.filter(Q(username__icontains=q) | Q(email__icontains=q) | Q(first_name__icontains=q))
    users_page = Paginator(users_qs, 15).get_page(request.GET.get("page") if tab == "users" else 1)

    imports_page = Paginator(
        DatasetImport.objects.select_related("dataset", "imported_by").all(), 15
    ).get_page(request.GET.get("page") if tab == "imports" else 1)

    jobs_qs = AnalysisRun.objects.select_related("triggered_by", "dataset").all()
    if q and tab == "jobs":
        jobs_qs = jobs_qs.filter(Q(run_type__icontains=q) | Q(status__icontains=q))
    jobs_page = Paginator(jobs_qs, 15).get_page(request.GET.get("page") if tab == "jobs" else 1)

    models_list = MLModelVersion.objects.select_related("analysis_run").all()[:30]
    categories_list = ProductCategory.objects.annotate(product_count=Count("products")).order_by("name")

    logs_qs = ActivityLog.objects.select_related("user").all()
    if severity_filter:
        logs_qs = logs_qs.filter(severity=severity_filter)
    if q and tab in {"logs", "errors"}:
        logs_qs = logs_qs.filter(Q(action__icontains=q) | Q(module__icontains=q))
    if tab == "errors":
        logs_qs = logs_qs.filter(severity__in=[ActivityLog.Severity.ERROR, ActivityLog.Severity.WARNING])
    logs_page = Paginator(logs_qs, 25).get_page(request.GET.get("page") if tab in {"logs", "errors"} else 1)

    sys_settings = SystemSetting.objects.all()

    return render(
        request,
        "administration/index.html",
        {
            "is_admin": True,
            "tab": tab,
            "q": q,
            "severity_filter": severity_filter,
            "users_page": users_page,
            "imports_page": imports_page,
            "jobs_page": jobs_page,
            "models_list": models_list,
            "categories_list": categories_list,
            "logs_page": logs_page,
            "sys_settings": sys_settings,
            "stores": Store.objects.all(),
        },
    )


@admin_required
@require_POST
def update_user_role_view(request, pk: int):
    target = get_object_or_404(User, pk=pk)
    new_role = request.POST.get("role")
    if new_role not in {User.Role.ADMIN, User.Role.ANALYST}:
        messages.error(request, "Invalid role selection.")
        return redirect("/settings/?tab=users")
    if target.pk == request.user.pk and new_role != User.Role.ADMIN:
        messages.error(request, "You cannot demote your own active administrator account.")
        return redirect("/settings/?tab=users")
    target.role = new_role
    target.save(update_fields=["role", "updated_at"])
    log_activity(
        f"Changed role for {target.username} to {new_role}",
        module="administration",
        user=request.user,
        request=request,
    )
    messages.success(request, f"Updated {target.username} role to {target.get_role_display()}.")
    return redirect("/settings/?tab=users")


@admin_required
@require_POST
def toggle_user_active_view(request, pk: int):
    target = get_object_or_404(User, pk=pk)
    if target.pk == request.user.pk:
        messages.error(request, "You cannot deactivate your own account.")
        return redirect("/settings/?tab=users")
    target.is_active = not target.is_active
    target.save(update_fields=["is_active", "updated_at"])
    state = "activated" if target.is_active else "deactivated"
    log_activity(f"Account {target.username} {state}", module="administration", user=request.user, request=request)
    messages.info(request, f"User {target.username} has been {state}.")
    return redirect("/settings/?tab=users")


@admin_required
@require_POST
def create_category_view(request):
    name = (request.POST.get("name") or "").strip()
    color = (request.POST.get("display_color") or "#1b4332").strip()
    desc = (request.POST.get("description") or "").strip()
    if not name:
        messages.error(request, "Category name is required.")
        return redirect("/settings/?tab=categories")
    if ProductCategory.objects.filter(name__iexact=name).exists():
        messages.warning(request, f"Category '{name}' already exists.")
        return redirect("/settings/?tab=categories")
    ProductCategory.objects.create(name=name, slug=slugify(name), display_color=color, description=desc)
    log_activity(f"Created product category '{name}'", module="administration", user=request.user, request=request)
    messages.success(request, f"Category '{name}' created.")
    return redirect("/settings/?tab=categories")


@admin_required
@require_POST
def delete_category_view(request, pk: int):
    cat = get_object_or_404(ProductCategory, pk=pk)
    name = cat.name
    try:
        cat.delete()
        log_activity(f"Deleted product category '{name}'", module="administration", user=request.user, request=request)
        messages.success(request, f"Category '{name}' deleted.")
    except ProtectedError:
        messages.error(request, f"Cannot delete '{name}' because products are currently assigned to it.")
    return redirect("/settings/?tab=categories")


@admin_required
@require_POST
def update_settings_view(request):
    for setting in SystemSetting.objects.all():
        new_val = request.POST.get(f"setting_{setting.key}")
        if new_val is not None:
            setting.value = new_val.strip()
            setting.updated_by = request.user
            setting.save(update_fields=["value", "updated_by", "updated_at"])
    log_activity("Updated application settings", module="administration", user=request.user, request=request)
    messages.success(request, "Application settings saved.")
    return redirect("/settings/?tab=config")
