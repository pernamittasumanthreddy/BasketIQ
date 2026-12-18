import pytest

from core.models import ActivityLog
from core.services import log_activity


@pytest.mark.django_db
def test_log_activity_records_entry():
    entry = log_activity("Verified audit log", module="core", severity=ActivityLog.Severity.WARNING, details={"k": 1})
    assert entry.pk is not None
    assert entry.severity == ActivityLog.Severity.WARNING
    assert entry.details["k"] == 1
