# Phase 5 — Demo Hardening
**Weeks 23–24**

---

## Goals

Turn a working system into a compelling portfolio artifact. The system must be demonstrable by someone who has never seen it before, within 5 minutes, without any setup beyond a URL.

---

## Tasks

73. Fly.io deployment: single `docker-compose` → Fly.io via `flyctl launch`; configure persistent volumes for Postgres + MinIO; set API keys as secrets; confirm cold-start <30s.

74. Demo seed script: `python seed.py --demo` creates:
    - 5 sending institutions
    - 3 students with transcripts at different pipeline stages
    - 1 pending appeal
    - 1 completed appeal
    - 1 novel-institution case
    - All reproducible with `--reset` flag

75. Guided tour: in-app tooltip overlay (using Driver.js, open-source) walks through:
    - Upload → matching → review → student view → analytics
    - Skippable; restartable

76. 5-minute demo script document: step-by-step walkthrough with expected screenshots; what to say at each step; which metrics to highlight for which audience (registrar vs. CIO vs. provost vs. student).

77. Loom video walkthrough: 8–12 minute demo recorded against the live Fly.io instance; uploaded to YouTube; linked from README.

78. Portfolio README:
    - Problem framing
    - Architecture diagram (Mermaid)
    - Tech stack table
    - Live demo link
    - Screenshot gallery
    - Key metrics achieved
    - What would change in production

79. Architecture diagram: Mermaid diagram in README showing all modules, data flows, and decision routing paths.

80. Performance baseline document: recorded metrics from demo run:
    - Auto-decision rate
    - Median TAT
    - Precision on synthetic GT
    - ECE
    - Override rate on demo data

---

## Build Order

Demo seed script → guided tour → Fly.io deploy → Loom recording → portfolio README → performance baseline doc

---

## Go/No-Go Gate (Week 24)

- Public URL live
- `seed --reset` works
- Loom video recorded
- README complete with architecture diagram

**Contingency:** Use ngrok tunnel if Fly.io deployment blocks; video is non-negotiable for portfolio.

---

## Success Metrics to Hit by End of Phase 5

| Metric | Target |
| :--- | :--- |
| Auto-decision rate | ≥55% |
| Precision on auto-decisions vs. synthetic GT | ≥85% |
| Recall@5 | ≥80% |
| Expected Calibration Error (ECE) | <0.08 |
| LLM rationale grounding rate | ≥95% |
| Median simulated time-to-decision (auto path) | <24 hours |
| Equity gap (acceptance rate by institution type) | <10pp gap |
| UI interaction latency (p95) | <500ms |
| Docker Compose cold-start time | <120s |

---

## Deliverable

Public URL at `https://transfer-credit-demo.fly.dev` (or equivalent). GitHub repo with green CI badge. Loom video linked in README. One-click demo reset button in admin panel.
