# ADR-004: Append-Only Audit Log with Merkle Roots

**Date:** 2026-05-02
**Status:** Accepted

## Context

Transfer credit decisions affect student academic records. Regulators (FERPA, Colorado AI Act, SACSCOC Standard 10.8) require accurate, tamper-evident records of all system actions and human overrides.

## Decision

Every system action — AI decision, human override, appeal submission, status change, evaluator login — inserts a row into `audit_log`. No UPDATE or DELETE is permitted; enforced by a PostgreSQL trigger (`enforce_audit_log_immutability`) that raises an exception on any attempt.

In production: daily Merkle-tree roots are computed over the day's audit rows and written to a WORM storage target (MinIO Object Lock in demo; S3 Object Lock with Glacier in production). This makes tampering detectable without external notarization.

## Consequences

- `audit_log` grows indefinitely; in production, partition by month and archive old partitions to cold storage.
- Merkle root computation is a nightly batch job (not yet implemented — Phase 4).
- Forensic reconstruction of any decision's full provenance is possible from the audit log alone.
- In demo: Merkle root computation is documented as an architecture decision; the trigger is implemented.
