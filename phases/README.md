# Implementation Phases — Transfer Credit AI System

6 phases across 24 weeks. Each file is self-contained: goals, tasks, build order, go/no-go gate, deliverable.

| Phase | File | Weeks | Key Output |
| :--- | :--- | :--- | :--- |
| **0 — Foundation & Data** | [phase-0-foundation-data.md](./phase-0-foundation-data.md) | 1–2 | docker-compose up + seeded DB |
| **1 — Ingestion & OCR Pipeline** | [phase-1-ingestion-ocr.md](./phase-1-ingestion-ocr.md) | 3–5 | Canonical JSON transcript from any input type |
| **2 — Matching Engine** | [phase-2-matching-engine.md](./phase-2-matching-engine.md) | 6–10 | Structured decision with confidence, routing, and explanation |
| **3 — Review Dashboard & Student Portal** | [phase-3-review-dashboard-student-portal.md](./phase-3-review-dashboard-student-portal.md) | 11–17 | Full interactive demo at localhost:3000 |
| **4 — Analytics, Equity & Polish** | [phase-4-analytics-equity-polish.md](./phase-4-analytics-equity-polish.md) | 18–22 | Admin analytics + equity audit + regulatory README |
| **5 — Demo Hardening** | [phase-5-demo-hardening.md](./phase-5-demo-hardening.md) | 23–24 | Public URL, Loom video, portfolio README |

## Critical Path

Data → Matching Engine → Review UI → Student Portal → Polish

Phases 1 and 2 are the hardest. Phases 3 and 4 are UI-heavy but straightforward once the backend produces structured decisions.

## Full context

See [`../TransferCredit_AI_Requirements_Implementation_Plan.md`](../TransferCredit_AI_Requirements_Implementation_Plan.md) for: executive summary, full requirements, tech stack, milestones, budget, risks, architecture decisions, and appendices.
