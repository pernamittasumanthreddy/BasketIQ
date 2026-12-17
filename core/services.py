"""Shared services for logging, settings, and client metadata."""

from __future__ import annotations

import json
import logging
from typing import Any

from core.models import ActivityLog, SystemSetting

logger = logging.getLogger("basketiq")


def get_client_ip(request) -> str | None:
    if request is None:
        return None
    x_forwarded_for = request.META.get("HTTP_X_FORWARDED_FOR")
    if x_forwarded_for:
        return x_forwarded_for.split(",")[0].strip()
    return request.META.get("REMOTE_ADDR")


def log_activity(
    action: str,
    module: str,
    user=None,
    severity: str = ActivityLog.Severity.INFO,
    details: dict[str, Any] | None = None,
    request=None,
) -> ActivityLog:
    """Persist a structured audit log entry and mirror to application logger."""
    resolved_user = user if (user is not None and getattr(user, "is_authenticated", False)) else None
    entry = ActivityLog.objects.create(
        user=resolved_user,
        action=action[:160],
        module=module[:64],
        severity=severity,
        details=details or {},
        ip_address=get_client_ip(request),
    )
    log_fn = getattr(logger, severity if severity in {"info", "warning", "error"} else "info")
    log_fn("%s | module=%s | user=%s", action, module, getattr(resolved_user, "username", "system"))
    return entry


DEFAULT_SYSTEM_SETTINGS = {
    "apriori_default_min_support": ("0.02", SystemSetting.ValueType.FLOAT, "Default minimum support threshold for Apriori"),
    "apriori_default_min_confidence": ("0.25", SystemSetting.ValueType.FLOAT, "Default minimum confidence threshold for association rules"),
    "apriori_default_min_lift": ("1.10", SystemSetting.ValueType.FLOAT, "Default minimum lift threshold for association rules"),
    "kmeans_default_clusters": ("4", SystemSetting.ValueType.INT, "Default cluster count for K-Means segmentation"),
    "max_csv_upload_mb": ("25", SystemSetting.ValueType.INT, "Maximum CSV dataset upload size in MB"),
    "allow_analyst_dataset_delete": ("false", SystemSetting.ValueType.BOOL, "Whether analyst users may delete datasets"),
}


def ensure_default_settings() -> None:
    """Populate baseline system settings if absent."""
    for key, (val, vtype, desc) in DEFAULT_SYSTEM_SETTINGS.items():
        SystemSetting.objects.get_or_create(
            key=key,
            defaults={"value": val, "value_type": vtype, "description": desc},
        )


def get_setting_value(key: str, fallback: Any = None) -> Any:
    """Read and cast a SystemSetting value."""
    try:
        setting = SystemSetting.objects.get(key=key)
    except SystemSetting.DoesNotExist:
        return fallback
    raw = setting.value
    if setting.value_type == SystemSetting.ValueType.INT:
        return int(raw)
    if setting.value_type == SystemSetting.ValueType.FLOAT:
        return float(raw)
    if setting.value_type == SystemSetting.ValueType.BOOL:
        return raw.strip().lower() in {"1", "true", "yes"}
    if setting.value_type == SystemSetting.ValueType.JSON:
        return json.loads(raw)
    return raw
