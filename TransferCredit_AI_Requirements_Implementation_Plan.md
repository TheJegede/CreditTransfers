**TRANSFER CREDIT AI SYSTEM**

Requirements & Implementation Plan

*Portfolio Edition — Zero-Budget, Near-Production Quality*

| Context | Portfolio / Demo Project — showcasing AI capability, no real institution |
| :---- | :---- |
| **Budget** | $0 — fully open-source stack \+ free-tier API credits |
| **Timeline** | 3–6 months to near-production quality demo |
| **Target Audience** | 4-year universities receiving community college / lateral transfers |
| **Scope** | Full end-to-end pipeline: OCR/ingestion → NLP matching → HITL review UI → student portal — SIS integration excluded |
| **Version** | 1.0 — May 2026 |

*Prepared as part of the Higher Education AI Portfolio*

# **1\. Executive Summary**

Transfer credit evaluation is among the most consequential and least-automated administrative processes in higher education. The GAO documents a 43% average credit loss at transfer. Students lose time, money, and motivation; institutions lose enrollment conversions. The fix is well-understood technically — hybrid NLP retrieval, LLM-assisted reasoning, and a human-in-the-loop review workflow — but institutional adoption lags because no vendor has delivered all three pillars in a coherent, explainable, equity-aware package.

This system demonstrates exactly that. Built entirely on open-source models and free-tier APIs, it delivers:

* A transcript ingestion pipeline handling PDF, PESC XML, and typed input

* A semantic course-matching engine using hybrid retrieval (BM25 \+ dense embeddings \+ cross-encoder rerank) with calibrated confidence scoring

* An LLM-powered explanation layer that cites specific course description spans and prior decisions

* A registrar/faculty review dashboard with priority queue, one-click decisions, and override capture

* A student-facing portal showing real-time status, visual degree audit impact, and an appeal flow

* An equity analytics dashboard surfacing decision parity by sending institution type

The demo targets a realistic scenario: a mid-size public university receiving 1,500–3,000 transfer applications per year from 50–75 sending institutions, with a registrar team of 3–5 evaluators and a 4–8 week time-to-decision baseline.

By the end of Month 6 the demo should show: auto-decision rate ≥55% on clean articulation-table matches, median time-to-decision ≤24h in-demo, and a working student appeal flow — all without spending a dollar.

# **2\. The Problem We Are Solving**

## **2.1 The Scale of Credit Loss**

The numbers are stark and well-documented:

| Statistic | Source / Figure |
| :---- | :---- |
| Average credits lost at transfer | 43% — GAO-17-574 (BPS 2004–09 cohort) |
| Transfers losing all credits | 39.4% — NCES BPS (Simone 2014\) |
| Mean credit loss when partial | 12.9 credits (\~1 semester) — NCES BPS |
| Graduation rate effect | 2.5x more likely to earn bachelor's when ≥90% credits transfer — CUNY/Gates |
| Typical time-to-decision | 4–12 weeks at most R1 universities |
| Summer melt rise since 2021 | \+50% — Encoura/Eduventures 2024 |

## **2.2 Root Causes the AI System Addresses**

* No automated matching for courses outside existing articulation tables (the "cold path")

* Faculty review bottleneck — evaluations arrive after registration windows close

* No student-facing transparency — students have no idea what stage their evaluation is at

* No consistency — same course from same institution evaluated differently by different staff on different days

* No equity monitoring — credit loss is disproportionate for HBCU/HSI transfers and online-only senders

* No feedback loop — overrides and appeal outcomes are not fed back to improve decisions

# **3\. System Overview**

## **3.1 Modules at a Glance**

The system comprises five loosely coupled modules, each independently demo-able:

| \# | Module | What It Does |
| :---- | :---- | :---- |
| **1** | **Ingestion & OCR** | Accepts PDF transcripts, PESC XML, or typed course data. Extracts structured course rows with bounding-box confidence. Routes clean born-digital XML directly, scanned PDFs through OCR cascade. |
| **2** | **Matching Engine** | Three-stage cascade: (a) exact articulation-table lookup → (b) hybrid BM25 \+ bi-encoder vector retrieval → (c) cross-encoder rerank \+ LLM judge. Emits decision with calibrated confidence, explanation, and cited evidence spans. |
| **3** | **Review Dashboard** | Registrar and faculty UI. Priority queue sorted by student impact and SLA pressure. Side-by-side course comparison, AI rationale with clickable evidence, one-keystroke decisions, override capture, faculty ping workflow. |
| **4** | **Student Portal** | Real-time evaluation status, visual degree audit impact ("you save 1 semester"), appeal submission, email/SMS notifications, mobile-first PWA. |
| **5** | **Analytics & Equity** | Auto-decision rate, TAT, override rate, appeal outcomes — all disaggregated by sending institution type, state, credit level, and simulated demographic segment. Calibration drift monitoring. |

## **3.2 Data Flow Diagram (Narrative)**

A transfer student submits transcripts via the student portal. The ingestion module classifies the document type, routes to OCR if needed, and emits a canonical JSON transcript object. The matching engine runs the three-stage cascade per course row and produces a decision batch. Each decision is confidence-routed: high-confidence matches auto-post with a QA sample flag; medium-confidence items enter the registrar queue; low-confidence and novel-institution items route to a faculty SME queue. Finalized decisions write to the demo SIS mock and trigger student portal updates and notification events. All decisions, explanations, model versions, and overrides write to an append-only audit log. Overrides and appeal outcomes feed a nightly label collection job that surfaces new training candidates.

# **4\. Requirements**

## **4.1 Functional Requirements**

### **Module 1 — Ingestion & OCR**

* FR-1.1: Accept PDF transcript uploads (≤50 MB) and PESC XML v1.8 files

* FR-1.2: Detect born-digital PDFs and parse without OCR using pdfplumber

* FR-1.3: Run PaddleOCR PP-StructureV3 on scanned pages; fall back to Tesseract 5 on failure

* FR-1.4: Apply vision-LLM (Claude API free tier) as third-stage fallback for low-confidence cells

* FR-1.5: Emit canonical JSON schema per course row: {course\_code, title, description, credits, grade, term, sending\_institution\_id, ocr\_confidence, bbox}

* FR-1.6: Flag per-field confidence against thresholds: ≥0.95 pass, 0.85–0.95 soft flag, \<0.85 human review required

* FR-1.7: Resolve sending institution to IPEDS UnitID via fuzzy name match \+ state filter

* FR-1.8: Allow evaluator to correct OCR fields inline; corrections re-trigger matching

### **Module 2 — Matching Engine**

* FR-2.1: Maintain an articulation table (CSV/SQLite) of known equivalencies; exact-match lookup is Stage 1

* FR-2.2: Stage 2 hybrid retrieval: BM25 (rank\_bm25 library) \+ BAAI/bge-m3 bi-encoder over receiving catalog; RRF fusion; return top-20 candidates

* FR-2.3: Stage 3 cross-encoder rerank using bge-reranker-v2-m3; return top-5 with scores

* FR-2.4: LLM judge (Claude API) evaluates top-5 against structured rubric: topic overlap, learning outcomes, credit hours, level, rigor; emits structured JSON decision

* FR-2.5: Calibrated confidence output; threshold routing: ≥0.90 → auto-approve direct; 0.75–0.90 → evaluator queue; 0.55–0.75 → faculty queue; \<0.55 → manual with low-confidence flag; auto-deny never without explicit reason code

* FR-2.6: Every decision includes: matched receiving courses with scores, highlighted evidence spans from both descriptions, top-3 similar prior decisions with outcomes, calibrated probability, anomaly flags

* FR-2.7: Quarter-to-semester credit conversion (×2/3) applied automatically; ECTS conversion (÷2) flagged for review

* FR-2.8: Age-limit policy enforcement (configurable; default: flag courses \>7 years old in STEM)

### **Module 3 — Review Dashboard**

* FR-3.1: Priority queue sorted by composite score: SLA pressure \+ credit volume \+ major-required flag \+ wait-time decay

* FR-3.2: Side-by-side course comparison panel: sending description left, receiving catalog right, AI rationale center

* FR-3.3: Keyboard shortcuts: A (approve direct), E (elective), D (deny), R (request syllabus), F (route to faculty), ⌘Z (undo)

* FR-3.4: One-click "approve all confidence ≥0.90 in this batch" bulk action with confirmation modal

* FR-3.5: Override capture: structured reason code (required) \+ free-text rationale \+ supporting document link; no save without reason

* FR-3.6: Faculty ping: one-click email with pre-populated course context, subject, and receiving department; tracks response status

* FR-3.7: Evaluator metrics panel: daily throughput, agreement rate with AI, average TAT, override rate

* FR-3.8: Audit trail viewer: per-decision provenance, model versions, all human actions, appeal links

### **Module 4 — Student Portal**

* FR-4.1: Status timeline per course: Received → Parsing → Matching → Faculty Review → Final

* FR-4.2: Estimated decision date with countdown; plain-language confidence framing (not raw numbers)

* FR-4.3: Per-course explanation: matched receiving course, catalog snippet, confidence tier (Very Likely / Needs Review / Final), faculty rationale on finalization

* FR-4.4: Side-by-side degree audit impact: credits with vs. without pending transfers; semester and cost savings estimate

* FR-4.5: Pre-admission "what-if" estimator: student enters course list, system returns tentative matches clearly labeled unofficial

* FR-4.6: Appeal submission: reason taxonomy \+ free-text \+ document upload; SLA timer displayed

* FR-4.7: Notification preferences: email and/or in-portal; event triggers: status change, decision final, appeal update

* FR-4.8: Mobile-first responsive layout; WCAG 2.2 AA; Spanish language toggle (demo-scope: UI strings only)

### **Module 5 — Analytics**

* FR-5.1: Auto-decision rate, evaluator throughput, median TAT, override rate — all real-time

* FR-5.2: Disaggregated acceptance rates by sending institution type (CC, 4-year public, 4-year private, online, military, foreign)

* FR-5.3: Coverage gap map: courses with no articulation-table entry and low AI confidence by discipline

* FR-5.4: Calibration chart: predicted confidence vs. actual agreement rate (ECE visualization)

* FR-5.5: Appeal funnel: initiated → resolved, success rate by decision class and initiator type

* FR-5.6: Model version changelog with per-version accuracy delta

## **4.2 Non-Functional Requirements**

| Area | Requirement |
| :---- | :---- |
| **Performance** | Matching engine ≤3s per course row on CPU; OCR ≤10s per page; UI interactions ≤300ms |
| **Accuracy (demo target)** | ≥85% precision on auto-approved decisions vs. synthetic ground truth; ECE \<0.08 |
| **Reliability** | Graceful degradation: if LLM API unavailable, fall back to cross-encoder-only decision; if OCR fails, prompt manual entry |
| **Privacy (demo)** | All demo data is synthetic; no real student PII used; LLM API calls strip names/IDs before dispatch |
| **Explainability** | Every auto-decision exposes evidence spans, prior-decision citations, and calibrated confidence tier; LLM rationale must cite document IDs |
| **Portability** | Runs fully on a consumer laptop (8 GB RAM, no GPU required); Docker Compose single-command startup |
| **Observability** | Structured JSON logs; Prometheus metrics endpoint; demo Grafana dashboard included |

## **4.3 Out of Scope (Portfolio Edition)**

* Live SIS/ERP integration (Banner, Workday, Colleague) — mocked via static JSON

* Real student PII — all data is synthetic or publicly available catalog text

* Production FERPA compliance infrastructure (DPAs, SOC 2, encryption at rest) — documented as design decisions only

* Multi-tenant SaaS architecture — single-institution demo only

* Full Colorado SB 24-205 / EU AI Act compliance implementation — addressed in architecture decisions and README

* Native mobile app — mobile-responsive PWA only

# **5\. Technology Stack (Zero-Budget)**

Every tool below is open-source, free-tier, or carries free API credits sufficient for a demo workload.

| Layer | Tool / Library | Rationale |
| :---- | :---- | :---- |
| **OCR (primary)** | PaddleOCR 3.0 \+ PP-StructureV3 (Apache 2.0) | Best open-source table OCR; GPU optional; 70K+ GitHub stars |
| OCR (fallback) | Tesseract 5.x \+ pytesseract | Universal fallback; well-maintained; Apache 2.0 |
| PDF parsing | pdfplumber \+ pypdfium2 | Born-digital PDF extraction with layout awareness |
| OCR (LLM fallback) | Claude API (Anthropic free tier / $5 credit) | Vision-capable; handles non-standard layouts; third-stage only |
| **Embeddings** | BAAI/bge-m3 (MIT) | Dense \+ sparse \+ multi-vector from one model; multilingual; free via HF |
| Lexical retrieval | rank\_bm25 (Python) | Lightweight BM25; catches exact codes/acronyms dense models miss |
| Vector store | pgvector (HNSW index) | Postgres extension; transactional consistency; no extra infra |
| Reranker | BAAI/bge-reranker-v2-m3 (MIT) | Cross-encoder; same model family as bi-encoder; runs on CPU |
| LLM judge | Claude 3.5 Haiku via API (free/cheap tier) | Structured JSON output; citation reliability; $0.25/M tokens |
| **Primary DB** | PostgreSQL 16 \+ pgvector | Relational \+ vector in one engine; zero extra infra |
| Queue / cache | Redis 7 (free Docker) | Priority queue, session cache, rate-limit; free via Docker |
| Object store | MinIO (Apache 2.0) | S3-compatible local object storage for transcript PDFs |
| Syllabus corpus | Open Syllabus Project (API \+ sample dataset) | 20.9M+ syllabi; free API; CIP-classified; learning outcomes |
| **API / Backend** | FastAPI (Python 3.12) | Async; auto OpenAPI docs; lightweight; standard for ML serving |
| ML framework | PyTorch \+ sentence-transformers \+ Hugging Face Hub | Model loading; inference; fine-tuning pipeline |
| Task queue | Celery \+ Redis broker | Async OCR and embedding jobs; retry logic |
| **Frontend** | Next.js 15 \+ Tailwind CSS \+ shadcn/ui | React Server Components; PWA support; accessible component library |
| Charts | Recharts \+ D3.js | Analytics dashboards; calibration plots; coverage gap heatmaps |
| **Infra / DevOps** | Docker Compose | Single-command startup of all services; no cloud required |
| Observability | Prometheus \+ Grafana (free Docker images) | Real-time metrics; model drift alerts; TAT dashboards |
| Hosting (demo) | Fly.io free tier OR Railway free tier | Public demo URL; no credit card for basic tier |

*Note on LLM API costs: At demo workload (500–1,000 course rows total), Claude 3.5 Haiku at $0.25/M input tokens costs well under $2. Anthropic's free-tier API credits cover this comfortably. No paid tier required.*

# **6\. Implementation Plan**

The plan runs across 6 months in 5 phases. Each phase ships something demonstrable. The critical path is: data → matching engine → review UI → student portal → polish. Modules 1 and 2 are the hardest; Modules 3 and 4 are UI-heavy but straightforward once the backend produces structured decisions.

| Phase | Name | Key Deliverables | Weeks |
| :---- | :---- | :---- | :---- |
| **0** | Foundation & Data | Repo, Docker Compose, synthetic dataset, catalog ingestion, DB schema | 1–2 |
| **1** | Ingestion & OCR Pipeline | PDF/PESC parsing, OCR cascade, canonical JSON output, confidence flagging | 3–5 |
| **2** | Matching Engine | Catalog indexing, BM25+embeddings, reranker, LLM judge, confidence routing, articulation table | 6–10 |
| **3** | Review Dashboard & Student Portal | Next.js frontend: evaluator UI, student portal, appeal flow, notifications | 11–17 |
| **4** | Analytics, Equity & Polish | Analytics dashboards, calibration monitoring, equity metrics, demo script, README | 18–22 |
| **5** | Demo Hardening | Seeded demo data, Fly.io deployment, video walkthrough, portfolio write-up | 23–24 |

## **Phase 0 — Foundation & Data (Weeks 1–2)**

### **Goals**

Stand up the development environment and create a realistic synthetic dataset. Nothing ships to users in this phase, but every subsequent phase depends on it.

### **Tasks**

1. Create GitHub monorepo with structure: /backend (FastAPI), /frontend (Next.js), /ml (models/scripts), /infra (Docker Compose), /data (fixtures), /docs

2. Write docker-compose.yml spinning up: PostgreSQL 16 \+ pgvector, Redis 7, MinIO, FastAPI backend (dev mode), Next.js frontend (dev mode), Celery worker

3. Define and migrate PostgreSQL schema: institutions, courses\_receiving (catalog), courses\_sending (transcript rows), decisions, match\_candidates, articulation\_table, evaluators, students, appeals, audit\_log, model\_versions

4. Build synthetic dataset generator: 5 realistic sending institutions (community college, regional 4-year, HBCU, online, military), 200 transcript rows per institution, 10–15% ambiguous/novel courses, 5% OCR-dirty variants

5. Scrape or download open catalog data: 3 representative receiving-institution catalogs from public university websites (course title \+ description \+ code \+ credits). Use wget \+ BeautifulSoup. Target: 800–1,200 courses.

6. Pull Open Syllabus Project sample data (API or published dataset download); align to catalog course IDs

7. Populate articulation\_table with 150–200 pre-known equivalencies covering the synthetic sending institutions; this is Stage 1 lookup data

8. Configure pre-commit hooks (black, ruff, eslint), GitHub Actions CI (lint \+ pytest smoke test)

### **Deliverable**

docker-compose up brings everything live. python seed.py \--demo populates the database with synthetic data. The system is ready for pipeline development.

## **Phase 1 — Ingestion & OCR Pipeline (Weeks 3–5)**

### **Goals**

Accept a PDF transcript and produce a structured canonical JSON transcript object with per-field confidence. This is the "mouth" of the system.

### **Tasks**

9. Build document classifier: detect born-digital PDF (check for text layer with pdfplumber) vs. scanned vs. PESC XML

10. PESC XML parser: XSD-validate against PESC College Transcript v1.8 schema; extract CourseWork elements to canonical schema; mark as confidence=1.0

11. Born-digital PDF parser: pdfplumber table extraction → pandas DataFrame → map to canonical schema; confidence derived from cell completeness

12. Scanned PDF OCR pipeline: pdf2image → PaddleOCR PP-StructureV3 table mode → cell extraction → canonical schema mapping; per-cell confidence from PaddleOCR score

13. Tesseract fallback: triggered when PaddleOCR confidence \<0.70 for \>30% of cells; pytesseract \+ layout parsing

14. Vision-LLM fallback: triggered on Tesseract confidence \<0.75; send page image to Claude API with structured prompt requesting JSON extraction; strip all PII from prompt before dispatch

15. Institution resolver: fuzzy match institution name \+ state against IPEDS public dataset (CSV download, \~6,900 institutions); return UnitID \+ accreditation status from DAPIP CSV

16. Canonical JSON schema validation with Pydantic v2; invalid rows create HumanReviewRequired events

17. Upload endpoint: POST /api/v1/transcripts accepts multipart PDF or XML; returns transcript\_id; triggers Celery async processing job; SSE endpoint for progress updates

18. Evaluator correction API: PATCH /api/v1/transcripts/{id}/courses/{course\_id} accepts field corrections; marks field as human-corrected; triggers re-match

### **Key Decisions**

* PaddleOCR over Tesseract as primary because table detection is superior; Tesseract retained as fallback because it handles edge cases PaddleOCR misses on degraded scans

* Vision-LLM is third-stage only — it is slow (\~8–16s/page) and costs API credits; reserved for truly ambiguous inputs

* PESC XML is the highest-confidence path; always prefer it when available; Parchment delivers PESC for 40–60% of US institutional traffic

### **Deliverable**

curl \-F "file=@transcript.pdf" http://localhost:8000/api/v1/transcripts returns a JSON transcript with structured course rows and per-field confidence scores. A test suite covers: PESC XML, born-digital PDF, scanned PDF, and a synthetic dirty scan.

## **Phase 2 — Matching Engine (Weeks 6–10)**

### **Goals**

This is the heart of the system and the most technically dense phase. It produces a structured decision with confidence, routing, and human-readable explanation for every course row in an ingested transcript.

### **2A — Catalog Indexing (Week 6\)**

19. Generate embeddings for all receiving catalog courses using BAAI/bge-m3 (dense vector, 1024-dim); store in pgvector with HNSW index (ef\_construction=128, m=16)

20. Build BM25 index over catalog descriptions \+ titles using rank\_bm25; serialize to disk for fast reload

21. Load cross-encoder bge-reranker-v2-m3 with sentence-transformers; confirm CPU inference \<500ms per pair

22. Build a simple catalog search API endpoint for evaluator UI typeahead: GET /api/v1/catalog/search?q=calculus\&dept=MATH

### **2B — Retrieval \+ Rerank (Week 7\)**

23. Implement Stage 1: exact articulation\_table lookup on (sending\_institution\_id, sending\_course\_code); if match found with confidence=1.0, skip to decision emit

24. Implement Stage 2 hybrid retrieval: run BM25 \+ bge-m3 bi-encoder in parallel on course title \+ description; fuse with RRF (k=60); return top-20 candidates filtered by credit-hour band (±1 credit) and course level (100/200/300/400)

25. Implement Stage 3 cross-encoder: score all top-20 candidates against sending course; rerank; return top-5 with scores

26. Unit test retrieval pipeline: for 50 known equivalencies, confirm correct match appears in top-5 ≥85% of the time

### **2C — LLM Judge (Week 8\)**

27. Design structured prompt for Claude API (Haiku model): input \= sending course metadata \+ top-5 candidates \+ rubric (topic overlap, learning outcomes, contact hours, prerequisite assumptions, level); output \= JSON {decision\_class, primary\_match\_id, confidence, evidence\_spans, rationale, rubric\_scores}

28. Implement citation validation: extract evidence\_spans from LLM output; string-match each span back to source documents; reject and retry if any span is ungrounded (hallucinated)

29. Add prior-decision retrieval: for each sending course, vector-search the decisions table for top-3 similar prior cases; inject as few-shot examples in the LLM prompt

30. Implement LLM fallback: if API unavailable or returns invalid JSON after 2 retries, emit cross-encoder-only decision with confidence capped at 0.72 and fallback\_mode=true flag

### **2D — Confidence Calibration & Routing (Week 9\)**

31. Implement temperature scaling on the cross-encoder score distribution using the synthetic ground truth labels; compute optimal temperature T by minimizing ECE on held-out 20% split

32. Implement routing logic: decision\_class \+ calibrated\_confidence → route to {auto\_approve, evaluator\_queue, faculty\_queue, manual\_low\_confidence}; write routing rules as a configurable policy YAML

33. Implement conformal prediction set: for evaluator-queue items, emit a prediction set (e.g., \[MATH 101, MATH 150\]) at α=0.10 coverage; display set in review UI

34. Implement anomaly detection flags: credit-hour mismatch \>2, course age \>7 years (STEM), sending institution first-encounter, quarter-to-semester conversion required, foreign institution, military/JST

35. Write decision serialization: every output writes a DecisionRecord to Postgres with all input hashes, model versions, prompt template hash, top-K candidates, routing reason, and timestamp

### **2E — Integration & Batch Processing (Week 10\)**

36. Wire full pipeline into Celery task chain: ingest → per-course match → batch decision routing → notification events

37. Build batch status API: GET /api/v1/transcripts/{id}/status returns per-course decision status with routing

38. Performance test: process 100 synthetic transcript rows end-to-end; confirm ≤3s per course on CPU

39. Build matching engine evaluation script: compare auto-decisions against synthetic ground truth; report precision, recall, F1 by decision class; run as CI step

### **Deliverable**

python demo.py \--transcript data/demo\_transcript.pdf processes a 15-course transcript and prints a formatted decision report with routing, confidence tiers, evidence spans, and prior-decision citations. A Jupyter notebook shows the evaluation metrics against synthetic ground truth.

## **Phase 3 — Review Dashboard & Student Portal (Weeks 11–17)**

### **Goals**

Build the two user-facing interfaces that make the system legible to real humans. The review dashboard is what sells this to a university registrar; the student portal is what differentiates it from incumbent tools.

### **3A — Shared Frontend Foundation (Week 11\)**

40. Next.js 15 app with App Router; Tailwind CSS \+ shadcn/ui component library; TypeScript throughout

41. Authentication mock: simple JWT-based auth with two roles (evaluator, student); seeded demo accounts

42. Shared API client: typed fetch wrapper auto-generated from FastAPI OpenAPI schema using openapi-typescript

43. Shared component library: StatusBadge (5 states with color), ConfidencePill (Very Likely / Needs Review / Final), CourseCard, DecisionModal

### **3B — Evaluator Review Dashboard (Weeks 12–14)**

44. Priority queue page: table of pending course evaluations sorted by composite priority score; columns: student, sending course, top AI match, confidence tier, SLA countdown, flags

45. Decision detail panel (slide-over or split view): left \= sending course with OCR overlay and original PDF viewer; center \= AI rationale with highlighted evidence spans (use mark.js or CSS highlight); right \= receiving catalog candidates with scores

46. Prior decisions panel: top-3 similar past decisions with date, evaluator, outcome; one-click "set same as prior"

47. Decision controls: keyboard shortcuts A/E/D/R/F; structured override form with reason code dropdown (required) \+ free-text; undo stack (last 5 actions)

48. Bulk action: checkbox \+ "Approve all ≥0.90" with count confirmation modal; disallows if any flagged items in selection

49. Faculty ping: one-click email compose prefilled with course context; tracks status (Sent / Responded / Overdue)

50. Evaluator metrics sidebar: today's throughput, 7-day average, agreement rate with AI, override rate; green/amber/red vs. team average

51. OCR correction: click any extracted field to edit inline; save triggers re-match with corrected data; changes logged

### **3C — Student Portal (Weeks 15–16)**

52. Dashboard: list of submitted transcripts with overall status; upload new transcript button (drag-and-drop)

53. Evaluation tracker: per-course status timeline (5 stages as progress dots); estimated decision date countdown; confidence tier badge in plain language

54. Course detail drawer: sending course description \+ matched receiving course \+ faculty rationale (shown only on Final decisions) \+ confidence explanation ("Your course is a very strong match to MATH 2113 Calculus II based on topic coverage and credit hours")

55. Degree audit impact panel: side-by-side "without transfers" vs. "with transfers" showing: total credits, semesters remaining, estimated tuition savings at $X/credit — use configurable per-credit cost from settings

56. What-if estimator: text input for course list (course name \+ description); returns tentative matches labeled "Unofficial — for planning only"; no account required

57. Appeal flow: reason taxonomy dropdown \+ free-text statement \+ document upload (syllabus, letter); SLA displayed; status tracker after submission

58. Notification preferences: email toggle \+ event checkboxes; demo sends to console/log; production would use SendGrid/Twilio free tier

59. Mobile-first layout; PWA manifest; WCAG 2.2 AA audit using axe-core in CI

### **3D — Integration & Polish (Week 17\)**

60. End-to-end integration test: submit synthetic transcript → evaluator reviews → student sees final decision → student appeals → evaluator resolves appeal

61. Server-Sent Events for real-time status updates in student portal (no polling)

62. Error states: every API failure shows actionable UI message; no blank screens or raw JSON errors

63. Loading skeletons and optimistic UI for all decision interactions

### **Deliverable**

A fully interactive demo accessible at localhost:3000. Two demo accounts: evaluator@demo.edu and student@demo.edu. Pre-seeded with 3 synthetic transcripts at different pipeline stages. Every module is click-through demonstrable with realistic data.

## **Phase 4 — Analytics, Equity & Polish (Weeks 18–22)**

### **Goals**

Build the analytics surfaces that demonstrate institutional value and regulatory readiness. These are what a university's provost, registrar director, and general counsel look at.

### **Tasks**

64. Admin analytics dashboard (/admin/analytics): real-time stats cards (auto-decision rate, median TAT, override rate, active appeals); time-series charts for all KPIs using Recharts

65. Disaggregated acceptance rate chart: bar chart of acceptance rates by sending institution type (CC, 4-year public, 4-year private, online, military); equity gap alert if any type is \>10pp below average

66. Coverage gap heatmap: D3.js heatmap of disciplines × confidence tiers showing where the system has low coverage or low confidence; actionable "expand articulation table" recommendations

67. Calibration plot: scatter of predicted confidence vs. actual agreement rate with ECE metric displayed; updated nightly

68. Appeal funnel chart: Sankey or funnel showing appeal initiation → resolution by decision class and outcome

69. Model version log table: each model version, deployment date, accuracy delta vs. previous, human agreement rate, override rate

70. Export: all analytics to CSV; all audit logs to JSON; structured for accreditor site-visit report format

71. Equity audit script: CLI tool python audit.py \--disaggregate that computes all equity metrics and flags gaps; designed to simulate Colorado SB 24-205 impact assessment output

72. README section: "Regulatory Architecture Decisions" covering how the system would implement FERPA DPAs, Colorado AI Act consumer notice, EU AI Act human-oversight requirements, and SACSCOC Standard 10.8 compliance in a production context

### **Deliverable**

Admin dashboard fully populated from seeded demo data. Equity audit script runs in CI and prints a structured report. Regulatory architecture README section is portfolio-quality prose.

## **Phase 5 — Demo Hardening (Weeks 23–24)**

### **Goals**

Turn a working system into a compelling portfolio artifact. The system must be demonstrable by someone who has never seen it before, within 5 minutes, without any setup beyond a URL.

### **Tasks**

73. Fly.io deployment: single docker-compose → Fly.io via flyctl launch; configure persistent volumes for Postgres \+ MinIO; set API keys as secrets; confirm cold-start \<30s

74. Demo seed script: python seed.py \--demo creates 5 sending institutions, 3 students with transcripts at different pipeline stages, 1 pending appeal, 1 completed appeal, 1 novel-institution case — all reproducible with \--reset flag

75. Guided tour: in-app tooltip overlay (using Driver.js, open-source) walks through: upload → matching → review → student view → analytics; skippable; restartable

76. 5-minute demo script document: step-by-step walkthrough with expected screenshots; what to say at each step; which metrics to highlight for which audience (registrar vs. CIO vs. provost vs. student)

77. Loom video walkthrough: 8–12 minute demo recorded against the live Fly.io instance; uploaded to YouTube; linked from README

78. Portfolio README: problem framing, architecture diagram (Mermaid), tech stack table, live demo link, screenshot gallery, key metrics achieved, what would change in production

79. Architecture diagram: Mermaid diagram in README showing all modules, data flows, and decision routing paths

80. Performance baseline document: recorded metrics from demo run — auto-decision rate, median TAT, precision on synthetic GT, ECE, override rate on demo data

### **Deliverable**

Public URL at https://transfer-credit-demo.fly.dev (or equivalent). GitHub repo with green CI badge. Loom video linked in README. One-click demo reset button in admin panel.

# **7\. Milestones & Go/No-Go Gates**

| Week | Phase End | Go/No-Go Criterion | Contingency |
| :---- | :---- | :---- | :---- |
| 2 | Phase 0 | docker-compose up is green; seed.py runs without errors; all 5 synthetic sending institutions and receiving catalog are in DB | Simplify catalog to static JSON if DB setup blocks |
| 5 | Phase 1 | PDF ingestion endpoint returns valid canonical JSON for all 3 test transcript types (PESC, born-digital, scanned); institution resolver hits \>90% on synthetic names | Drop scanned PDF support to Phase 4 if OCR blocks timeline; use typed input fallback |
| 10 | Phase 2 | Matching engine recall@5 ≥75% on held-out synthetic GT; auto-decision route fires correctly for all confidence tiers; LLM rationale cites valid spans ≥90% of time | Drop LLM judge to Phase 4 if API issues; use cross-encoder-only with lower auto-approve threshold |
| 17 | Phase 3 | End-to-end demo flow works: upload → evaluate → student views decision → appeal submitted and resolved; no JS console errors; axe-core CI passes | Drop appeal flow to basic form if time-pressed; student portal is non-negotiable |
| 22 | Phase 4 | Analytics dashboard renders with real seeded data; equity audit script runs without errors; regulatory README section is written | Drop calibration plot; keep acceptance-rate disaggregation as minimum viable equity surface |
| 24 | Phase 5 | Public URL live; seed \--reset works; Loom video recorded; README complete with architecture diagram | Use ngrok tunnel if Fly.io deployment blocks; video is non-negotiable for portfolio |

# **8\. Budget & Cost Analysis**

## **8.1 Zero-Dollar Stack**

This system is designed to run entirely within free tiers and open-source licenses. The only potential spend is LLM API usage, which is explicitly bounded below.

| Component | Tool | Cost | Notes |
| :---- | :---- | :---- | :---- |
| Embedding model (bge-m3) | Hugging Face Hub | $0 — free download | Run locally on CPU |
| Reranker (bge-reranker-v2-m3) | Hugging Face Hub | $0 — free download | Run locally on CPU |
| OCR — PaddleOCR | PaddlePaddle (Apache 2.0) | $0 | Open-source |
| OCR — Tesseract 5 | Apache 2.0 | $0 | Open-source |
| PostgreSQL 16 \+ pgvector | PostgreSQL License | $0 | Docker image |
| Redis 7 | BSD 3-Clause | $0 | Docker image |
| MinIO | GNU AGPL v3 | $0 | Self-hosted |
| FastAPI \+ Celery | MIT | $0 | Open-source |
| Next.js \+ Tailwind \+ shadcn/ui | MIT | $0 | Open-source |
| Prometheus \+ Grafana | Apache 2.0 | $0 | Docker images |
| Fly.io hosting | Fly.io free tier | $0 | 2 shared CPUs, 256 MB RAM, 3 GB disk |
| Open Syllabus Project data | OSP API | $0 | Free API tier available |
| LLM API — Claude 3.5 Haiku (judge) | Anthropic API | \~$0–$2 total for demo workload | 500 course rows × \~2K tokens \= \~$0.25 |
| LLM API — Claude vision (OCR fallback) | Anthropic API | \~$0–$1 for demo workload | Used only for \<5% of pages; $5 free credit covers this |
| **TOTAL** |  | **$0–$3** | Within free API credits |

If Anthropic API credits run out: replace Claude Haiku with a locally-run Llama 3.1 8B via Ollama (free, runs on consumer hardware at \~3–5 tokens/sec). The cross-encoder reranker without LLM judge is already a credible demo-quality output.

## **8.2 Production Cost Estimate (For the Portfolio "What Would This Cost" Section)**

This is documentation only — the portfolio build spends $0. But the plan should be able to answer "what would this cost to run for a real university?"

| Item | Monthly Cost | Basis |
| :---- | :---- | :---- |
| AWS RDS PostgreSQL (db.t4g.medium \+ pgvector) | \~$50/mo | 2 vCPU, 4 GB RAM; 100 GB storage |
| EC2 t3.xlarge for API \+ Celery workers | \~$120/mo | 4 vCPU, 16 GB; model inference CPU-only |
| S3 storage (transcript PDFs, \~100 GB/year) | \~$3/mo | Standard storage \+ GET requests |
| LLM API — Claude Haiku (production scale) | \~$50–$200/mo | 3,000 transcripts/yr ÷ 12 × 15 courses × 2K tokens |
| CloudFront CDN \+ ALB | \~$20/mo | Low traffic; mostly internal university users |
| Monitoring (Grafana Cloud free tier) | $0 | Free tier covers \<10K metrics series |
| **TOTAL (production, small university)** | **\~$250–$400/mo** | vs. 1 FTE evaluator at \~$55K/yr \= $4,583/mo |

ROI framing: at $350/month and a conservative 40% reduction in evaluator time ($22K/year saved), the system pays for itself 5× over — before accounting for melt reduction and tuition revenue from improved transfer yields.

# **9\. Risks & Mitigations**

| \# | Risk | Severity | Mitigation |
| :---- | :---- | :---- | :---- |
| 1 | bge-m3 embedding quality insufficient for ambiguous course descriptions in the demo dataset | Medium | Pre-evaluate on 50 manually labeled pairs before Phase 2C. If recall@5 \<70%, supplement with SciBERT fine-tuned on Open Syllabus data, or switch bi-encoder to multilingual-e5-large. |
| 2 | PaddleOCR fails on synthetic dirty scans; OCR pipeline blocks Phase 1 milestone | Medium | Build typed-input fallback from day 1 — evaluator can paste course data manually. Scanned OCR is a "nice to have" for demo; born-digital and PESC are sufficient to show the pipeline. |
| 3 | Anthropic API free credits exhausted mid-development; LLM judge unavailable | Low | Install Ollama with Llama 3.1 8B or Mistral 7B as a local LLM fallback. FastAPI service abstraction makes the swap a one-line config change. Demo still works; latency increases. |
| 4 | Fly.io free tier memory limits cause OOM on model loading | Medium | Load models lazily; use int8 quantization for bge-m3 (sentence-transformers supports this). Alternatively host on Railway free tier (512 MB RAM) for the frontend only; run ML backend on ngrok-exposed localhost during live demos. |
| 5 | Synthetic dataset is not realistic enough; matching quality looks artificially high | High | Use real public catalog data from 3+ universities (all publicly available). Include known-hard cases: same course name different content, overlapping prefixes (CS/CSCI), international course naming conventions. Document dataset construction methodology. |
| 6 | Scope creep — 6 months consumed by feature additions; no deployable demo | High | Enforce phase gates strictly. If Phase 2 takes Week 12 instead of 10, cut the vision-LLM OCR fallback (FR-1.4) and student what-if estimator (FR-4.5) — both are non-critical for the core demo story. |
| 7 | LLM hallucination in rationale creates ungrounded citations | Medium | Citation validation (FR-2.6 task 2\) is non-optional. Set temperature=0.1 for the judge. Use structured output mode. Include in CI: run 100 judge calls against synthetic cases; fail if \>5% ungrounded span rate. |

# **10\. Success Metrics for the Portfolio**

These are the numbers the demo should be able to show a prospective employer or client. They are achievable on synthetic data with a well-built system.

| Metric | Target | Why It Matters |
| :---- | :---- | :---- |
| Auto-decision rate (articulation table \+ high-confidence) | ≥55% | Demonstrates meaningful automation; realistic for a mature articulation table |
| Precision on auto-decisions vs. synthetic GT | ≥85% | Shows the system does not make egregious errors when autonomous |
| Recall@5 (correct match in top-5 candidates) | ≥80% | Validates that retrievers surface the right answer for human confirmation |
| Expected Calibration Error (ECE) | \<0.08 | Shows confidence scores are trustworthy for routing decisions |
| LLM rationale grounding rate | ≥95% | Every cited span must exist in source documents; no hallucinated evidence |
| Median simulated time-to-decision (auto path) | \<24 hours | vs. 4–12 week baseline; demonstrates the business case |
| Equity gap (acceptance rate by institution type) | \<10pp gap | Shows the system does not systematically disadvantage CC or military transfers |
| UI interaction latency (p95) | \<500ms | Demo-grade responsiveness; no loading spinners on decision interactions |
| Docker Compose cold-start time | \<120s | Runnable by any recruiter or reviewer on their laptop |

# **11\. Key Architecture Decisions**

These decisions have permanent consequences and should be documented as ADRs (Architecture Decision Records) in the repo.

## **ADR-001: Modular monolith over microservices**

Decision: The matching engine, decision policy, and review API are a single FastAPI application, not separate services. Microservice boundaries exist only at natural I/O seams (Ingestion, Notification, Audit Log, Celery workers).

Rationale: Feedback loops between matching and decision policy need zero-latency in-process calls. A microservices split would require serialization overhead and distributed transactions for every decision, with no benefit at portfolio scale.

Consequence: In a production multi-tenant SaaS context, the matching engine would be extracted to a separate service behind an API gateway when throughput demands horizontal scaling.

## **ADR-002: pgvector over dedicated vector DB**

Decision: Embeddings stored in PostgreSQL with the pgvector extension and HNSW index, not in Qdrant, Pinecone, or Weaviate.

Rationale: Eliminates a separate infrastructure component. pgvector HNSW achieves \<10ms query latency at 1M vectors — sufficient for a catalog of 100K–500K courses. Transactional consistency between decision records and their embedding references is trivially maintained.

Consequence: Migrate to Qdrant if the catalog exceeds 2M vectors or if filter-heavy queries (by department, level, credit-hour band) degrade performance below 50ms.

## **ADR-003: LLM as judge, never as classifier**

Decision: The LLM (Claude Haiku) generates explanation and rationale; it does not produce the primary equivalency classification. The cross-encoder reranker score, calibrated with temperature scaling against ground truth, produces the classification. The LLM validates and explains the top-1 candidate.

Rationale: LLMs are poorly calibrated classifiers for this task — they will confidently assert equivalency for non-equivalent courses. Cross-encoders trained on contrastive pairs have well-understood and calibratable confidence distributions. Grounding the LLM rationale in the reranker output prevents hallucinated justifications.

Consequence: If the reranker is wrong, the LLM cannot save it. This means reranker quality is the critical success factor, not LLM quality.

## **ADR-004: Append-only audit log with Merkle roots**

Decision: Every system action writes an immutable record to the audit\_log table (INSERT only, no UPDATE/DELETE). Daily Merkle-tree roots are computed and written to a WORM file (MinIO Object Lock in demo; S3 Object Lock in production).

Rationale: Required by FERPA record accuracy requirements, Colorado AI Act audit requirements, and institutional policy. Merkle roots make tampering detectable without external notarization.

## **ADR-005: Conformal prediction for uncertainty over raw probabilities**

Decision: Student-facing confidence is expressed as a three-tier ordinal (Very Likely / Needs Review / Final) derived from conformal prediction sets, not raw model probabilities.

Rationale: Raw model probabilities are unreliable post-distribution-shift. Conformal prediction provides finite-sample coverage guarantees. Medical AI UX research shows ordinal linguistic uncertainty framings reduce patient anxiety vs. numeric probabilities — the same principle applies to transfer students.

# **12\. What This Portfolio Demonstrates**

This system is designed to show a very specific cluster of capabilities to a technical recruiter, engineering hiring manager, or university CIO reviewing a portfolio.

| Capability | Where It Shows Up |
| :---- | :---- |
| **Applied NLP / RAG architecture** | Three-stage retrieval cascade: BM25 \+ bi-encoder \+ cross-encoder \+ LLM judge with citation validation. Not a tutorial RAG demo — a production-architecture decision with rationale. |
| **ML systems thinking** | Calibration, conformal prediction, active learning pipeline, feedback loop from overrides to training candidates, model version logging with accuracy delta. |
| **Document AI / OCR** | Multi-stage OCR cascade with confidence routing; PESC XML parsing; PII stripping before LLM dispatch; per-field confidence thresholds. |
| **Full-stack engineering** | FastAPI backend with Celery async processing; Next.js 15 SSR frontend; real-time SSE updates; priority queue; PostgreSQL schema design; Docker Compose orchestration. |
| **Responsible AI / governance** | Equity analytics with disaggregation by institution type; conformal uncertainty; explainability with grounded citations; audit trail; regulatory architecture documented for FERPA, CO SB 24-205, EU AI Act, SACSCOC. |
| **Domain depth** | Articulation agreements, PESC XML, IPEDS resolution, credit-hour conversion, age-limit policy, quarter-to-semester, ECTS, military/JST, prior-decision retrieval — shows genuine research into the domain, not a generic document-matching demo. |
| **Product thinking** | Student portal with degree audit impact ("you save 1 semester"); evaluator priority queue with SLA pressure; plain-language uncertainty communication; equity gap alerts; analytics designed for accreditor site visits. |

## **What to Say in an Interview**

"I built a full-stack AI system that reduces transfer credit evaluation time from 4–12 weeks to under 24 hours for routine decisions, using a three-stage retrieval architecture — BM25 plus bi-encoder plus a cross-encoder reranker — with a Claude-based LLM judge that generates explainable rationales with grounded evidence citations. The system routes decisions by calibrated confidence using conformal prediction, surfaces an equity analytics dashboard disaggregated by sending institution type, and includes a student portal with real-time status tracking and a visual degree audit impact estimator. The entire stack runs on open-source tools for $0. In production, I'd add FERPA-compliant DPAs, Colorado AI Act consumer notices, and SIS integration."

# **Appendix A: Canonical Course Row Schema**

Every module produces and consumes this schema. Deviations require a version bump.

| Field | Type | Description |
| :---- | :---- | :---- |
| id | UUID | Unique identifier for this course row |
| transcript\_id | UUID | Parent transcript |
| sending\_institution\_id | VARCHAR(8) | IPEDS UnitID; null if unresolved |
| course\_code | VARCHAR(20) | Normalized prefix \+ number (e.g. "CS 101") |
| title | VARCHAR(200) | Course title as printed |
| description | TEXT | Full course description; null if unavailable |
| credits\_raw | NUMERIC(4,1) | Credits as printed on transcript |
| credits\_normalized | NUMERIC(4,1) | After quarter/ECTS conversion |
| credit\_system | ENUM | semester | quarter | ects | cats | unknown |
| grade | VARCHAR(10) | Grade as printed |
| grade\_normalized | NUMERIC(3,1) | Converted to 4.0 scale; null if pass/fail |
| term | VARCHAR(50) | Term as printed |
| term\_year | INTEGER | Extracted year; null if unparseable |
| course\_level | ENUM | 100 | 200 | 300 | 400 | graduate | unknown |
| field\_confidences | JSONB | {field\_name: 0.0–1.0} per extracted field |
| source | ENUM | pesc\_xml | born\_digital\_pdf | ocr\_paddle | ocr\_tesseract | llm\_vision | manual |
| bbox | JSONB | Bounding box coordinates per field for PDF overlay display |
| human\_corrected\_fields | TEXT\[\] | Array of field names corrected by evaluator |
| anomaly\_flags | TEXT\[\] | credit\_mismatch | age\_limit | foreign\_institution | first\_encounter | etc. |
| created\_at | TIMESTAMPTZ | Ingestion timestamp |

# **Appendix B: Decision Record Schema**

| Field | Type | Description |
| :---- | :---- | :---- |
| id | UUID | Decision identifier |
| course\_row\_id | UUID | Source course row |
| decision\_class | ENUM | direct\_equivalent | subject\_elective | gen\_ed | generic\_elective | denied | pending |
| receiving\_course\_id | UUID? | Matched receiving catalog course; null for generic/denied |
| confidence\_raw | NUMERIC(4,3) | Raw cross-encoder score 0.0–1.0 |
| confidence\_calibrated | NUMERIC(4,3) | After temperature scaling |
| confidence\_tier | ENUM | auto\_approve | evaluator\_queue | faculty\_queue | manual |
| prediction\_set | UUID\[\] | Conformal prediction set of candidate course IDs at alpha=0.10 |
| top\_candidates | JSONB | Top-5 candidates with scores from all retrieval stages |
| evidence\_spans | JSONB | \[{source: sending|receiving, text: "...", start: N, end: N}\] |
| prior\_decisions\_cited | UUID\[\] | Top-3 similar prior decision IDs used as few-shot examples |
| llm\_rationale | TEXT | Full LLM-generated rationale text |
| llm\_rationale\_grounded | BOOLEAN | All evidence\_spans validated against source documents |
| rubric\_scores | JSONB | {topic\_overlap, learning\_outcomes, credit\_hours, level, rigor}: 0–5 |
| stage\_matched | ENUM | articulation\_table | vector\_retrieval | cross\_encoder | llm\_judge |
| embedding\_model\_version | VARCHAR(100) | HuggingFace model ID \+ commit hash |
| reranker\_model\_version | VARCHAR(100) | HuggingFace model ID \+ commit hash |
| llm\_model\_version | VARCHAR(100) | Anthropic model ID \+ prompt template hash |
| input\_hash | VARCHAR(64) | SHA-256 of canonical course row JSON |
| anomaly\_flags | TEXT\[\] | Inherited from course row \+ any matching-stage flags |
| reviewer\_id | UUID? | If human-reviewed; null for auto-approved |
| override\_reason\_code | ENUM? | Structured reason code if human changed AI recommendation |
| override\_rationale | TEXT? | Free-text rationale for override |
| finalized\_at | TIMESTAMPTZ? | When decision became final |
| created\_at | TIMESTAMPTZ | When AI decision was generated |

# **Appendix C: Recommended Build Order Within Each Phase**

For a solo developer, this order minimizes rework by ensuring each component is tested against its consumer before the consumer is built.

* Phase 0: DB schema → seed script → Docker Compose → CI pipeline

* Phase 1: PESC parser → born-digital PDF parser → OCR cascade → institution resolver → upload API → correction API

* Phase 2: Catalog indexer → BM25 index → pgvector index → articulation table lookup → Stage 2 hybrid retrieval → Stage 3 reranker → temperature calibration → LLM judge → routing logic → batch pipeline → evaluation script

* Phase 3: Auth \+ routing → shared components → evaluator queue view → decision detail panel → controls \+ override form → student dashboard → evaluation tracker → degree audit impact → appeal flow → SSE updates → mobile polish

* Phase 4: Analytics API endpoints → stats cards → time-series charts → disaggregated acceptance chart → coverage gap heatmap → calibration plot → equity audit CLI script → regulatory README section

* Phase 5: Demo seed script → guided tour → Fly.io deploy → Loom recording → portfolio README → performance baseline doc

*Transfer Credit AI System — Requirements & Implementation Plan v1.0 — May 2026*