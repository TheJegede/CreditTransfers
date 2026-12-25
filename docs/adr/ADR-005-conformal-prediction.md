# ADR-005: Conformal Prediction for Student-Facing Confidence

**Date:** 2026-05-02
**Status:** Accepted

## Context

The matching engine produces a calibrated confidence score (0.0–1.0) for each decision. Two options for communicating this to students: (A) display the raw probability, or (B) convert to an ordinal linguistic tier using conformal prediction.

## Decision

Student-facing confidence is expressed as a three-tier ordinal derived from conformal prediction sets:
- **Very Likely** — prediction set contains only one candidate at α=0.10 coverage
- **Needs Review** — prediction set contains 2–3 candidates, or single candidate below threshold
- **Final** — human-finalized decision

Raw probabilities are never shown to students.

## Consequences

- Conformal prediction provides finite-sample coverage guarantees (the true label is in the set ≥90% of the time), unlike raw model probabilities which are unreliable post-distribution-shift.
- Medical AI UX research documents that ordinal linguistic framings reduce patient anxiety compared to numeric probabilities. The same applies to transfer students awaiting high-stakes decisions.
- Evaluators and administrators can see calibrated numeric confidence; students see the ordinal tier.
- Temperature scaling for calibration is computed on the held-out 20% split of synthetic ground truth.
