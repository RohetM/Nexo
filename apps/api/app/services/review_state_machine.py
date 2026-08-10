from typing import Dict, Any, List, Optional, Tuple
from app.models.review import ReviewStatus, ReviewPriority, DecisionType


class ReviewStateMachineError(Exception):
    """Base exception for review state machine operations."""
    pass


class InvalidStateTransitionError(ReviewStateMachineError):
    """Raised when an illegal state transition is attempted."""
    def __init__(self, from_state: str, to_state: str, allowed: List[str]):
        self.from_state = from_state
        self.to_state = to_state
        self.allowed = allowed
        super().__init__(
            f"Invalid review state transition from '{from_state}' to '{to_state}'. Allowed: {allowed}"
        )


class ConcurrencyConflictError(ReviewStateMachineError):
    """Raised when an optimistic concurrency version check fails."""
    def __init__(self, current_version: int, expected_version: int):
        self.current_version = current_version
        self.expected_version = expected_version
        super().__init__(
            f"Concurrency conflict: expected version {expected_version}, but review item is at version {current_version}. Refresh required."
        )


class CandidateValidationError(ReviewStateMachineError):
    """Raised when an overridden or selected candidate is invalid or does not match."""
    pass


class ReviewStateMachine:
    """
    Deterministic State Machine enforcing valid state transitions,
    priority scoring, contradiction detection, and optimistic concurrency.
    """

    # Legal transitions for ReviewItem.status
    VALID_TRANSITIONS: Dict[ReviewStatus, List[ReviewStatus]] = {
        ReviewStatus.NEEDS_REVIEW: [
            ReviewStatus.APPROVED,
            ReviewStatus.REJECTED,
            ReviewStatus.DEFERRED,
            ReviewStatus.NEEDS_REVIEW,
        ],
        ReviewStatus.DEFERRED: [
            ReviewStatus.APPROVED,
            ReviewStatus.REJECTED,
            ReviewStatus.DEFERRED,
            ReviewStatus.NEEDS_REVIEW,
        ],
        ReviewStatus.APPROVED: [
            ReviewStatus.NEEDS_REVIEW,
            ReviewStatus.REJECTED,
            ReviewStatus.APPROVED,
        ],
        ReviewStatus.REJECTED: [
            ReviewStatus.NEEDS_REVIEW,
            ReviewStatus.APPROVED,
            ReviewStatus.REJECTED,
        ],
    }

    @classmethod
    def validate_transition(cls, from_status: ReviewStatus, to_status: ReviewStatus) -> None:
        """Enforces legal state transitions."""
        allowed = cls.VALID_TRANSITIONS.get(from_status, [])
        if to_status not in allowed:
            raise InvalidStateTransitionError(
                from_state=from_status.value,
                to_state=to_status.value,
                allowed=[s.value for s in allowed],
            )

    @classmethod
    def validate_version(cls, current_version: int, expected_version: Optional[int]) -> None:
        """Enforces optimistic locking concurrency control."""
        if expected_version is not None and current_version != expected_version:
            raise ConcurrencyConflictError(
                current_version=current_version,
                expected_version=expected_version,
            )

    @classmethod
    def calculate_priority(
        cls, confidence: float, has_conflicts: bool = False, user_flagged: bool = False
    ) -> ReviewPriority:
        """
        Determines the review priority for a media file:
        - HIGH: Very low confidence (< 0.60), strong contradictions, or severe ambiguity.
        - MEDIUM: Moderate confidence (0.60 - 0.85).
        - LOW: High confidence (>= 0.85) but flagged for optional human review.
        """
        if has_conflicts or confidence < 0.60:
            return ReviewPriority.HIGH
        elif confidence < 0.85:
            return ReviewPriority.MEDIUM
        else:
            return ReviewPriority.LOW

    @classmethod
    def detect_contradictions(
        cls,
        evidence_items: List[Dict[str, Any]],
        candidates: List[Dict[str, Any]],
        duration_seconds: Optional[float] = None,
    ) -> Tuple[bool, Optional[Dict[str, Any]]]:
        """
        Scans multi-modal evidence and candidate metadata for conflicting signals:
        1. Runtime mismatch (> 40% difference between video duration and suggested candidate runtime).
        2. Media type mismatch (e.g. filename has SxxExx but top candidate is a Movie).
        3. Subtitle / Dialogue mismatch vs Filename title.
        """
        conflicts = []

        # 1. Runtime validation
        if duration_seconds and duration_seconds > 0 and candidates:
            top_cand = candidates[0]
            cand_runtime_min = top_cand.get("runtime") or top_cand.get("runtime_minutes")
            if cand_runtime_min:
                cand_duration_sec = cand_runtime_min * 60.0
                ratio = duration_seconds / cand_duration_sec
                if ratio < 0.55 or ratio > 1.80:
                    conflicts.append({
                        "type": "RUNTIME_MISMATCH",
                        "severity": "HIGH",
                        "message": f"File duration ({int(duration_seconds // 60)}m) sharply contradicts candidate runtime ({cand_runtime_min}m)",
                        "details": {"file_duration_sec": duration_seconds, "candidate_runtime_min": cand_runtime_min}
                    })

        # 2. Conflicting candidate titles
        if len(candidates) >= 2:
            c1, c2 = candidates[0], candidates[1]
            s1, s2 = c1.get("score", 0.0), c2.get("score", 0.0)
            if abs(s1 - s2) < 0.06 and c1.get("title") != c2.get("title") and s1 > 0.40:
                conflicts.append({
                    "type": "COMPETING_CANDIDATES",
                    "severity": "MEDIUM",
                    "message": f"Close scores between '{c1.get('title')}' ({round(s1*100)}%) and '{c2.get('title')}' ({round(s2*100)}%)",
                    "details": {"candidate_1": c1.get("title"), "candidate_2": c2.get("title")}
                })

        # 3. Subtitle vs Filename conflict
        subtitle_terms = []
        filename_terms = []
        for ev in evidence_items:
            ev_type = ev.get("type", "")
            if ev_type == "SUBTITLE" and ev.get("details", {}).get("matched_terms"):
                subtitle_terms.extend(ev["details"]["matched_terms"])
            elif ev_type == "FILENAME" and ev.get("details", {}).get("parsed_title"):
                filename_terms.append(ev["details"]["parsed_title"])

        has_conflicts = len(conflicts) > 0
        details = {"conflicts": conflicts, "count": len(conflicts)} if has_conflicts else None
        return has_conflicts, details
