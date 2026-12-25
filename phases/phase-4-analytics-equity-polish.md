# Phase 4 — Analytics, Equity & Polish
**Weeks 18–22**

---

## Goals

Build the analytics surfaces that demonstrate institutional value and regulatory readiness. These are what a university's provost, registrar director, and general counsel look at.

---

## Tasks

64. Admin analytics dashboard (`/admin/analytics`): real-time stats cards (auto-decision rate, median TAT, override rate, active appeals); time-series charts for all KPIs using Recharts.

65. Disaggregated acceptance rate chart: bar chart of acceptance rates by sending institution type (CC, 4-year public, 4-year private, online, military); equity gap alert if any type is >10pp below average.

66. Coverage gap heatmap: D3.js heatmap of disciplines × confidence tiers showing where the system has low coverage or low confidence; actionable "expand articulation table" recommendations.

67. Calibration plot: scatter of predicted confidence vs. actual agreement rate with ECE metric displayed; updated nightly.

68. Appeal funnel chart: Sankey or funnel showing appeal initiation → resolution by decision class and outcome.

69. Model version log table: each model version, deployment date, accuracy delta vs. previous, human agreement rate, override rate.

70. Export: all analytics to CSV; all audit logs to JSON; structured for accreditor site-visit report format.

71. Equity audit script: CLI tool `python audit.py --disaggregate` that computes all equity metrics and flags gaps; designed to simulate Colorado SB 24-205 impact assessment output.

72. README section: "Regulatory Architecture Decisions" covering:
    - FERPA DPAs
    - Colorado AI Act consumer notice
    - EU AI Act human-oversight requirements
    - SACSCOC Standard 10.8 compliance (production context)

---

## Build Order

Analytics API endpoints → stats cards → time-series charts → disaggregated acceptance chart → coverage gap heatmap → calibration plot → equity audit CLI script → regulatory README section

---

## Functional Requirements Covered

| FR | Requirement |
| :--- | :--- |
| FR-5.1 | Auto-decision rate, evaluator throughput, median TAT, override rate — all real-time |
| FR-5.2 | Disaggregated acceptance rates by sending institution type |
| FR-5.3 | Coverage gap map: courses with no articulation-table entry and low AI confidence by discipline |
| FR-5.4 | Calibration chart: predicted confidence vs. actual agreement rate (ECE visualization) |
| FR-5.5 | Appeal funnel: initiated → resolved, success rate by decision class and initiator type |
| FR-5.6 | Model version changelog with per-version accuracy delta |

---

## Go/No-Go Gate (Week 22)

Analytics dashboard renders with real seeded data; equity audit script runs without errors; regulatory README section is written.

**Contingency:** Drop calibration plot; keep acceptance-rate disaggregation as minimum viable equity surface.

---

## Deliverable

Admin dashboard fully populated from seeded demo data. Equity audit script runs in CI and prints a structured report. Regulatory architecture README section is portfolio-quality prose.
