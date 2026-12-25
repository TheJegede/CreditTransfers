# Phase 3 — Review Dashboard & Student Portal
**Weeks 11–17**

---

## Goals

Build the two user-facing interfaces that make the system legible to real humans. The review dashboard is what sells this to a university registrar; the student portal is what differentiates it from incumbent tools.

---

## Sub-phases

| Sub-phase | Focus | Weeks |
| :--- | :--- | :--- |
| 3A | Shared Frontend Foundation | 11 |
| 3B | Evaluator Review Dashboard | 12–14 |
| 3C | Student Portal | 15–16 |
| 3D | Integration & Polish | 17 |

---

## 3A — Shared Frontend Foundation (Week 11)

40. Next.js 15 app with App Router; Tailwind CSS + shadcn/ui component library; TypeScript throughout.

41. Authentication mock: simple JWT-based auth with two roles (`evaluator`, `student`); seeded demo accounts.

42. Shared API client: typed fetch wrapper auto-generated from FastAPI OpenAPI schema using `openapi-typescript`.

43. Shared component library:
    - `StatusBadge` (5 states with color)
    - `ConfidencePill` (Very Likely / Needs Review / Final)
    - `CourseCard`
    - `DecisionModal`

---

## 3B — Evaluator Review Dashboard (Weeks 12–14)

44. Priority queue page: table of pending course evaluations sorted by composite priority score; columns: student, sending course, top AI match, confidence tier, SLA countdown, flags.

45. Decision detail panel (slide-over or split view):
    - Left: sending course with OCR overlay and original PDF viewer
    - Center: AI rationale with highlighted evidence spans (use mark.js or CSS highlight)
    - Right: receiving catalog candidates with scores

46. Prior decisions panel: top-3 similar past decisions with date, evaluator, outcome; one-click "set same as prior".

47. Decision controls:
    - Keyboard shortcuts: `A` (approve direct), `E` (elective), `D` (deny), `R` (request syllabus), `F` (route to faculty)
    - Structured override form with reason code dropdown (required) + free-text
    - Undo stack (last 5 actions)

48. Bulk action: checkbox + "Approve all ≥0.90" with count confirmation modal; disallows if any flagged items in selection.

49. Faculty ping: one-click email compose prefilled with course context; tracks status (Sent / Responded / Overdue).

50. Evaluator metrics sidebar: today's throughput, 7-day average, agreement rate with AI, override rate; green/amber/red vs. team average.

51. OCR correction: click any extracted field to edit inline; save triggers re-match with corrected data; changes logged.

---

## 3C — Student Portal (Weeks 15–16)

52. Dashboard: list of submitted transcripts with overall status; upload new transcript button (drag-and-drop).

53. Evaluation tracker: per-course status timeline (5 stages as progress dots); estimated decision date countdown; confidence tier badge in plain language.

54. Course detail drawer:
    - Sending course description + matched receiving course
    - Faculty rationale (shown only on Final decisions)
    - Confidence explanation: *"Your course is a very strong match to MATH 2113 Calculus II based on topic coverage and credit hours"*

55. Degree audit impact panel: side-by-side "without transfers" vs. "with transfers" showing:
    - Total credits
    - Semesters remaining
    - Estimated tuition savings at $X/credit (configurable per-credit cost from settings)

56. What-if estimator: text input for course list (course name + description); returns tentative matches labeled **"Unofficial — for planning only"**; no account required.

57. Appeal flow:
    - Reason taxonomy dropdown + free-text statement + document upload (syllabus, letter)
    - SLA displayed
    - Status tracker after submission

58. Notification preferences: email toggle + event checkboxes; demo sends to console/log.

59. Mobile-first layout; PWA manifest; WCAG 2.2 AA audit using axe-core in CI.

---

## 3D — Integration & Polish (Week 17)

60. End-to-end integration test: submit synthetic transcript → evaluator reviews → student sees final decision → student appeals → evaluator resolves appeal.

61. Server-Sent Events for real-time status updates in student portal (no polling).

62. Error states: every API failure shows actionable UI message; no blank screens or raw JSON errors.

63. Loading skeletons and optimistic UI for all decision interactions.

---

## Build Order

Auth + routing → shared components → evaluator queue view → decision detail panel → controls + override form → student dashboard → evaluation tracker → degree audit impact → appeal flow → SSE updates → mobile polish

---

## Functional Requirements Covered

**Module 3 — Review Dashboard**

| FR | Requirement |
| :--- | :--- |
| FR-3.1 | Priority queue sorted by composite score: SLA pressure + credit volume + major-required flag + wait-time decay |
| FR-3.2 | Side-by-side course comparison panel |
| FR-3.3 | Keyboard shortcuts: A/E/D/R/F/⌘Z |
| FR-3.4 | Bulk approve all confidence ≥0.90 with confirmation modal |
| FR-3.5 | Override capture: structured reason code (required) + free-text + document link |
| FR-3.6 | Faculty ping with pre-populated context and response tracking |
| FR-3.7 | Evaluator metrics panel |
| FR-3.8 | Audit trail viewer |

**Module 4 — Student Portal**

| FR | Requirement |
| :--- | :--- |
| FR-4.1 | Status timeline per course: Received → Parsing → Matching → Faculty Review → Final |
| FR-4.2 | Estimated decision date with countdown; plain-language confidence framing |
| FR-4.3 | Per-course explanation with matched course, catalog snippet, and confidence tier |
| FR-4.4 | Side-by-side degree audit impact with semester and cost savings estimate |
| FR-4.5 | Pre-admission "what-if" estimator labeled unofficial |
| FR-4.6 | Appeal submission with reason taxonomy, free-text, and document upload |
| FR-4.7 | Notification preferences: email and/or in-portal |
| FR-4.8 | Mobile-first responsive layout; WCAG 2.2 AA; Spanish language toggle (UI strings only) |

---

## Go/No-Go Gate (Week 17)

End-to-end demo flow works: upload → evaluate → student views decision → appeal submitted and resolved; no JS console errors; axe-core CI passes.

**Contingency:** Drop appeal flow to basic form if time-pressed; student portal is non-negotiable.

---

## Deliverable

Fully interactive demo accessible at `localhost:3000`. Two demo accounts: `evaluator@demo.edu` and `student@demo.edu`. Pre-seeded with 3 synthetic transcripts at different pipeline stages. Every module is click-through demonstrable with realistic data.
