# Phase 6: Human-in-the-Loop Review & Decision System

## Overview

The **Review & Decision Subsystem** embodies the foundational tenet of Nexo: **AI recommends. The human decides.**

Before any potentially destructive filesystem operations (renaming, folder reorganization, moving files) are executed in subsequent phases, every media item identified by the deterministic parser or multi-modal AI pipeline passes through a rigorous state machine and human review workflow.

```
                    ┌─────────────────────────┐
                    │ Deterministic Parser /  │
                    │ Multi-Modal AI Pipeline │
                    └───────────┬─────────────┘
                                │
                                ▼
                    ┌─────────────────────────┐
                    │  Review Item Created /  │
                    │   Snapshot Generated    │
                    └───────────┬─────────────┘
                                │
                 ┌──────────────┴──────────────┐
                 ▼                             ▼
       [Confidence >= 0.85 &         [Confidence < 0.85 OR
        No Contradictions]           Contradictions Detected]
                 │                             │
                 ▼                             ▼
          Priority: LOW                 Priority: HIGH/MEDIUM
                 │                             │
                 └──────────────┬──────────────┘
                                │
                                ▼
                 ┌─────────────────────────────┐
                 │  Human Review Queue & UI    │
                 │  - Keyboard shortcuts       │
                 │  - Candidate selection      │
                 │  - Manual metadata search   │
                 │  - Explainable evidence     │
                 └──────────────┬──────────────┘
                                │
         ┌──────────────┬───────┴───────┬──────────────┐
         ▼              ▼               ▼              ▼
     [Accept]      [Override]        [Reject]       [Defer]
         │              │               │              │
         ▼              ▼               ▼              ▼
     APPROVED       APPROVED        REJECTED       DEFERRED
         │              │               │              │
         └──────────────┴───────┬───────┴──────────────┘
                                │
                                ▼
                 ┌─────────────────────────────┐
                 │ Immutable Decision Audit    │
                 │ Record (ReviewDecision)     │
                 └─────────────────────────────┘
```

---

## 1. Review State Machine & Lifecycle

The lifecycle of each discovered media item is governed by `ReviewStateMachine`:

| Status | Meaning |
| :--- | :--- |
| `NEEDS_REVIEW` | Default state for files requiring human confirmation or low-confidence/conflicting items. |
| `APPROVED` | Accepted by human reviewer (either suggested candidate or chosen alternative). Eligible for organization. |
| `REJECTED` | Explicitly rejected by human. Marked as unknown/home-video. Excluded from organization. |
| `DEFERRED` | Postponed decision. Remains in queue with incremented `defer_count`. |

### Legal Transitions
- `NEEDS_REVIEW` $\rightarrow$ `APPROVED`, `REJECTED`, `DEFERRED`, `NEEDS_REVIEW`
- `DEFERRED` $\rightarrow$ `APPROVED`, `REJECTED`, `NEEDS_REVIEW`
- `APPROVED` $\rightarrow$ `NEEDS_REVIEW`, `REJECTED`
- `REJECTED` $\rightarrow$ `NEEDS_REVIEW`, `APPROVED`

Any illegal or undefined state transition is strictly blocked and returns a controlled HTTP 400 error.

---

## 2. Priority Scoring & Contradiction Detection

Priority is automatically computed:
- **HIGH Priority**: Files with `confidence < 0.60` or active **contradictions**.
- **MEDIUM Priority**: Files with `0.60 <= confidence < 0.85`.
- **LOW Priority**: Files with `confidence >= 0.85` and clean, non-conflicting evidence.

### Contradiction Engine
Detects conflicting multi-modal signals:
1. **Runtime Mismatch**: File duration deviates by $> 40\%$ from candidate runtime (e.g. 45-minute episode matched to a 2.5-hour film).
2. **Competing Top Matches**: Two top candidates score within 0.05 of each other, signaling high ambiguity.

---

## 3. Concurrency Protection (Optimistic Locking)

To prevent race conditions where multiple tabs or users overwrite each other:
- Each `ReviewItem` contains an integer `version` field starting at `1`.
- Review actions (`/accept`, `/override`, `/reject`, `/defer`) accept `expected_version`.
- If `expected_version != item.version`, the API rejects the request with **HTTP 409 Conflict**.

---

## 4. Bulk Review Safety Guard

To prevent accidental bulk approvals of ambiguous or incorrect matches:
- `POST /api/reviews/bulk/accept` validates that **every** selected item has `confidence >= 0.85` and `has_conflicts == False`.
- If any item in the batch fails this safety threshold, the entire bulk operation is rejected with HTTP 400, directing the user to review low-confidence items individually.

---

## 5. Append-Only Immutable Audit Trail

Every human decision writes an immutable `ReviewDecision` record capturing:
- `decision` (`ACCEPT`, `OVERRIDE`, `REJECT`, `DEFER`)
- `previous_status` and `new_status`
- `previous_candidate` snapshot and `selected_candidate` snapshot
- `reason`, `notes`, `reviewed_by`
- `pipeline_version` and timestamp

This audit trail is append-only, and powers active learning and model performance metrics (AI agreement rate % vs human correction rate %).

---

## 6. Frontend Review Experience

1. **Review Dashboard (`/reviews`)**:
   - KPI metrics: Needs Review, High Risk, Approved, Rejected, AI Agreement Rate %.
   - Multi-filter toolbar (Status tabs, Priority filter, Sort by priority/confidence/date/name).
   - Multi-select batch operations with safety confirmation dialog.
2. **Review Detail Page (`/reviews/[id]`)**:
   - High-resolution artwork & movie/show overview hero.
   - Physical file technical specifications (resolution, codecs, container, duration).
   - Explainable multi-modal evidence breakdown.
   - Ranked candidate switcher modal.
   - Manual TMDB/Mock catalog search modal.
   - Decision audit timeline.
   - Keyboard shortcuts: `A` (Accept), `O` (Override), `R` (Reject), `D` (Defer).
