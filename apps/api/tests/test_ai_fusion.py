import pytest
from app.ai.fusion.fusion_engine import EvidenceFusionEngine
from app.ai.models import EvidenceItem, EvidenceType


def test_evidence_fusion_engine_high_confidence():
    candidates = [
        {"candidate_id": "1396", "title": "Breaking Bad", "score": 0.95, "tmdb_id": 1396},
        {"candidate_id": "27205", "title": "Inception", "score": 0.30, "tmdb_id": 27205},
    ]

    evidence = [
        EvidenceItem(
            type=EvidenceType.FILENAME,
            source="filename",
            value="Breaking.Bad.S03E04",
            confidence=0.95,
        ),
        EvidenceItem(
            type=EvidenceType.SUBTITLE,
            source="srt",
            value="Walter and Jesse dialogue",
            confidence=0.92,
        ),
    ]

    scored = EvidenceFusionEngine.fuse_evidence(
        candidates=candidates,
        evidence_items=evidence,
        llm_selected_id="1396",
        llm_confidence=0.96,
    )

    assert len(scored) == 2
    assert scored[0].candidate_id == "1396"
    assert scored[0].score >= 0.90
    assert scored[1].score < 0.60
