import pytest

from reports.models import GeneratedReport
from reports.services import _collect_report_payload


@pytest.mark.django_db
def test_report_payloads_handle_empty_db():
    for rtype, _ in GeneratedReport.ReportType.choices:
        payload = _collect_report_payload(rtype, {})
        assert "title" in payload
        assert "headers" in payload
        assert "rows" in payload
