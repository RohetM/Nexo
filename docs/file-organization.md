# Nexo Safe File Organization Subsystem

Nexo's file organization subsystem is built on a **zero-data-loss architecture**. Unlike naive media renamers that directly mutate user files, Nexo strictly enforces four immutable safety invariants:

---

## The Four Core Safety Invariants

```text
1. NO APPROVAL → NO ORGANIZATION
   Files in SCANNED or NEEDS_REVIEW status are never touched.
   Only explicitly APPROVED files can enter the organization pipeline.

2. NO VALID PLAN → NO EXECUTION
   Organization is always planned upfront into a read-only OrganizationPlan.
   Users can preview every destination path before any action is executed.

3. NO VERIFIED DESTINATION → NO SOURCE DELETION
   On cross-filesystem operations, the source file is NEVER deleted until
   the destination exists on disk and its SHA-256 fingerprint matches the source.

4. CHANGED DESTINATION → NO AUTOMATIC ROLLBACK
   Rollback verifies that the destination file has not been modified or replaced
   after the initial move. If destination content changed, rollback safely aborts.
```

---

## Organization Lifecycle

```text
[ Approved Media Files ]
          ↓
[ Organization Planner ] ──> Validates templates, checks collision policies, verifies path safety
          ↓
[ Organization Plan ]    ──> Read-only plan with detailed item previews
          ↓
[ Dry Run Validation ]   ──> Simulates all filesystem checks without touching disk
          ↓
[ Explicit Confirmation ]──> User confirms execution (confirmed=True)
          ↓
[ Atomic CAS Lock ]      ──> Concurrency protection: UPDATE ... WHERE status = 'AWAITING_CONFIRMATION'
          ↓
[ Organization Executor ]
   ├─ Same-Filesystem: Safe os.replace() with fingerprint verification
   └─ Cross-Filesystem: copy2() ──> verify destination fingerprint ──> only then unlink source
          ↓
[ Complete Audit Trail ] ──> OrgOperation record with rollback readiness
```

---

## Security & Path Sanitization

The `OrganizationSecurity` module enforces strict boundary checks:
* **Path Traversal Protection**: Rejects `../`, `..\`, and normalized directory escapes.
* **Null Byte Injection Defense**: Strict validation rejecting `\x00`.
* **UNC Path Rejection**: Blocks Windows network share escapes (`\\server\share`).
* **Root Confinement**: Every destination path must resolve strictly inside `organization_root`.

---

## Crash Recovery & Concurrency Protection

* **Atomic CAS Plan Lock**: Prevents race conditions from multiple workers attempting to execute the same plan simultaneously.
* **Crash Recovery Service (`OrganizationRecoveryService`)**:
  - Detects operations left in `RUNNING` status due to sudden server shutdown or power failure.
  - Safely transitions interrupted operations to `FAILED` with audit message `"Process crash detected"`.
  - **Never guesses filesystem intent or moves files automatically during recovery**.
