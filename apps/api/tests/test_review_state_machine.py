import pytest
from app.models.review import ReviewStatus, ReviewPriority
from app.services.review_state_machine import (
    ReviewStateMachine,
    InvalidStateTransitionError,
    ConcurrencyConflictError,
    CandidateValidationError,
)


def test_valid_state_transitions():
    # NEEDS_REVIEW -> APPROVED / REJECTED / DEFERRED / NEEDS_REVIEW
    ReviewStateMachine.validate_transition(ReviewStatus.NEEDS_REVIEW, ReviewStatus.APPROVED)
    ReviewStateMachine.validate_transition(ReviewStatus.NEEDS_REVIEW, ReviewStatus.REJECTED)
    ReviewStateMachine.validate_transition(ReviewStatus.NEEDS_REVIEW, ReviewStatus.DEFERRED)
    ReviewStateMachine.validate_transition(ReviewStatus.NEEDS_REVIEW, ReviewStatus.NEEDS_REVIEW)

    # DEFERRED -> APPROVED / REJECTED / NEEDS_REVIEW
    ReviewStateMachine.validate_transition(ReviewStatus.DEFERRED, ReviewStatus.APPROVED)
    ReviewStateMachine.validate_transition(ReviewStatus.DEFERRED, ReviewStatus.REJECTED)
    ReviewStateMachine.validate_transition(ReviewStatus.DEFERRED, ReviewStatus.NEEDS_REVIEW)

    # APPROVED -> NEEDS_REVIEW / REJECTED / APPROVED
    ReviewStateMachine.validate_transition(ReviewStatus.APPROVED, ReviewStatus.NEEDS_REVIEW)
    ReviewStateMachine.validate_transition(ReviewStatus.APPROVED, ReviewStatus.REJECTED)

    # REJECTED -> NEEDS_REVIEW / APPROVED
    ReviewStateMachine.validate_transition(ReviewStatus.REJECTED, ReviewStatus.NEEDS_REVIEW)
    ReviewStateMachine.validate_transition(ReviewStatus.REJECTED, ReviewStatus.APPROVED)


def test_invalid_state_transitions():
    # Unknown/illegal state transition checks
    class FakeStatus:
        value = "FAKE_STATUS"

    with pytest.raises(InvalidStateTransitionError):
        ReviewStateMachine.validate_transition(ReviewStatus.NEEDS_REVIEW, FakeStatus)


def test_priority_calculation():
    # Very low confidence -> HIGH priority
    assert ReviewStateMachine.calculate_priority(confidence=0.45, has_conflicts=False) == ReviewPriority.HIGH

    # Conflict -> HIGH priority regardless of confidence
    assert ReviewStateMachine.calculate_priority(confidence=0.92, has_conflicts=True) == ReviewPriority.HIGH

    # Medium confidence -> MEDIUM priority
    assert ReviewStateMachine.calculate_priority(confidence=0.72, has_conflicts=False) == ReviewPriority.MEDIUM

    # High confidence -> LOW priority
    assert ReviewStateMachine.calculate_priority(confidence=0.95, has_conflicts=False) == ReviewPriority.LOW


def test_contradiction_detection_runtime():
    # 47-min file with candidate runtime of 120-min -> sharp conflict
    evidence = [{"type": "METADATA", "value": "Episode Match", "confidence": 0.80}]
    candidates = [{"title": "Long Movie", "runtime_minutes": 120, "score": 0.80}]
    file_duration = 45 * 60.0 # 45 minutes

    has_conflicts, details = ReviewStateMachine.detect_contradictions(
        evidence_items=evidence,
        candidates=candidates,
        duration_seconds=file_duration,
    )
    assert has_conflicts is True
    assert details is not None
    assert len(details["conflicts"]) >= 1
    assert details["conflicts"][0]["type"] == "RUNTIME_MISMATCH"


def test_concurrency_version_check():
    # Matching version passes
    ReviewStateMachine.validate_version(current_version=3, expected_version=3)
    ReviewStateMachine.validate_version(current_version=3, expected_version=None)

    # Mismatched version raises ConcurrencyConflictError
    with pytest.raises(ConcurrencyConflictError) as exc_info:
        ReviewStateMachine.validate_version(current_version=3, expected_version=2)
    assert "version 2" in str(exc_info.value)
    assert "version 3" in str(exc_info.value)
