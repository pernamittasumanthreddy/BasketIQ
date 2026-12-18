from recommendations.models import BusinessRecommendation
from recommendations.services import _evidence_label


def test_evidence_label_thresholds():
    assert _evidence_label(0.85) == BusinessRecommendation.EvidenceLabel.STRONG
    assert _evidence_label(0.55) == BusinessRecommendation.EvidenceLabel.MODERATE
    assert _evidence_label(0.25) == BusinessRecommendation.EvidenceLabel.DIRECTIONAL
