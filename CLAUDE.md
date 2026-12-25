# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

---

## Project

Transfer Credit AI System — full-stack portfolio demo that automates university transfer credit evaluation. See `TransferCredit_AI_Requirements_Implementation_Plan.md` for full requirements, budget, risk matrix, and ADRs. See `phases/` for the week-by-week task breakdown.

**Status:** Phases 0 and 1 (demo data, transcript reading) are built and tested. Phase 2 (matching engine) and everything after it is not started, so the matching, review, analytics and accuracy sections below describe the plan, not the code.

---

## Planned Monorepo Structure (`ml/` and `infra/` do not exist yet)

```
/backend      FastAPI app (matching engine, ingestion API, decision API, Celery workers)
/frontend     Next.js 15 app (evaluator dashboard + student portal)
/ml           Model scripts, embedding generation, evaluation notebooks
/infra        Docker Compose, Prometheus/Grafana configs
/data         Synthetic dataset fixtures, articulation table CSV, catalog data
/docs         ADRs, regulatory architecture write-ups
```

---

## Commands

```bash
# Start all services
cp .env.example .env     # first time only
docker compose up

# Seed demo data (reproducible)
python seed.py --demo
python seed.py --reset   # wipe everything, uploads included, + re-seed

# Database schema (from /backend). The app does not create tables itself.
alembic upgrade head
alembic check            # models and migration agree

# Backend dev server (from /backend)
uvicorn app.main:app --reload

# Frontend dev server (from /frontend)
npm run dev

# Run backend tests
pytest

# Run single test
pytest tests/path/to/test_file.py::test_function_name -v

# Demo data as files, with the right answers in ground_truth.csv (never feed that to the matcher)
python data/scripts/generate_synthetic.py

# Lint (Python)
ruff check . && black --check .

# Lint (JS/TS)
npm run lint
```

---

## Tech Stack

| Layer | Choice | Why |
| :--- | :--- | :--- |
| Backend API | FastAPI (Python 3.12) | Async; auto OpenAPI docs; ML-friendly |
| Task queue | Celery + Redis | Async OCR + embedding jobs |
| Primary DB | PostgreSQL 16 + pgvector | Relational + vector in one engine |
| Object store | MinIO | S3-compatible; local Docker |
| Embeddings | BAAI/bge-m3 (HuggingFace) | Dense + sparse + multi-vector; CPU-ok |
| Reranker | BAAI/bge-reranker-v2-m3 | Cross-encoder; same model family |
| LLM judge | Claude 3.5 Haiku (Anthropic API) | Structured JSON output; cheap |
| OCR primary | PaddleOCR 3.0 PP-StructureV3 | Best open-source table OCR |
| OCR fallback | Tesseract 5 → Claude Vision | Progressive degradation |
| Frontend | Next.js 15 + Tailwind + shadcn/ui | RSC; PWA; accessible components |
| Charts | Recharts + D3.js | KPI dashboards + calibration plots |
| Observability | Prometheus + Grafana | Metrics; model drift alerts |

---

## Architecture Decisions

**ADR-001 — Modular monolith:** Single FastAPI app, not microservices. Matching engine and decision policy need zero-latency in-process calls.

**ADR-002 — pgvector over dedicated vector DB:** Eliminates extra infra. HNSW achieves <10ms at catalog scale. Migrate if >2M vectors.

**ADR-003 — LLM as judge, never as classifier:** Cross-encoder (calibrated via temperature scaling) produces the classification. Claude Haiku validates and explains the top-1 candidate. The reranker quality is the critical success factor, not LLM quality.

**ADR-004 — Append-only audit log:** `audit_log` table is INSERT-only. Daily Merkle roots written to MinIO Object Lock. Required for FERPA and Colorado AI Act.

**ADR-005 — Conformal prediction for student-facing confidence:** Raw probabilities are unreliable post-distribution-shift. Conformal prediction gives finite-sample coverage guarantees. Student UI shows Very Likely / Needs Review / Final, not raw numbers.

---

## Matching Engine — Three-Stage Cascade

1. **Stage 1:** Exact `articulation_table` lookup on `(sending_institution_id, sending_course_code)` → `confidence=1.0`
2. **Stage 2:** Hybrid BM25 + bge-m3 bi-encoder; RRF fusion (`k=60`); top-20 filtered by credit-hour band (±1) and course level
3. **Stage 3:** Cross-encoder rerank → top-5 with scores → LLM judge evaluates against rubric → structured JSON decision

**Routing by calibrated confidence:**
- ≥0.90 → auto-approve
- 0.75–0.90 → evaluator queue
- 0.55–0.75 → faculty queue
- <0.55 → manual (low-confidence flag)

---

## Canonical Schemas

All modules produce and consume these. Changes require a version bump.

**Course Row** (from ingestion): `id`, `transcript_id`, `sending_institution_id` (IPEDS UnitID), `course_code`, `title`, `description`, `credits_raw`, `credits_normalized`, `credit_system` (semester/quarter/ects), `grade`, `grade_normalized`, `term`, `course_level`, `field_confidences` (JSONB), `source` (pesc_xml/born_digital_pdf/ocr_paddle/ocr_tesseract/llm_vision/manual), `bbox` (JSONB), `human_corrected_fields`, `anomaly_flags`

**Decision Record** (from matching engine): `id`, `course_row_id`, `decision_class` (direct_equivalent/subject_elective/gen_ed/generic_elective/denied/pending), `receiving_course_id`, `confidence_raw`, `confidence_calibrated`, `confidence_tier`, `prediction_set` (conformal, α=0.10), `top_candidates` (JSONB), `evidence_spans` (JSONB), `prior_decisions_cited`, `llm_rationale`, `llm_rationale_grounded` (boolean — all spans validated), `rubric_scores` (JSONB), `stage_matched`, `embedding_model_version`, `reranker_model_version`, `llm_model_version`, `input_hash` (SHA-256), `anomaly_flags`, `reviewer_id`, `override_reason_code`, `override_rationale`, `finalized_at`

---

## Key Constraints

- **CPU-only inference required** — 8 GB RAM laptop must run the full stack; no GPU assumed. Use int8 quantization for bge-m3 if memory-constrained.
- **PII stripping before LLM API calls** — Strip names and IDs from all prompts before dispatching to Claude API. For page images, `ocr_vision.redact_page` cuts off everything above the course table and blacks out personal lines; a page where no table is found is not sent.
- **Scans always end in `review`** — OCR can skip a row without any sign that it did.
- **An unsure institution match stays unresolved** — `institution_resolver` returns no `unit_id` rather than the nearest name.
- **Citation validation is non-optional** — Every `evidence_span` in LLM output must string-match back to source documents. Reject and retry if any span is ungrounded.
- **LLM fallback mandatory** — If Claude API unavailable: emit cross-encoder-only decision, cap confidence at 0.72, set `fallback_mode=true`.
- **OCR fallback order** — PaddleOCR → Tesseract (if PaddleOCR confidence <0.70 on >30% of cells) → Claude Vision (if Tesseract confidence <0.75). Vision stage is slow (~8–16s/page) — third-stage only.

---

## Success Metrics (Demo Targets)

| Metric | Target |
| :--- | :--- |
| Auto-decision rate | ≥55% |
| Precision on auto-decisions vs. synthetic GT | ≥85% |
| Recall@5 | ≥80% |
| ECE | <0.08 |
| LLM rationale grounding rate | ≥95% |
| Median time-to-decision (auto path) | <24 hours |
| Equity gap by institution type | <10pp |
| UI p95 latency | <500ms |
| Docker Compose cold-start | <120s |

---

## Phase Gates

| Week | Phase | Gate |
| :--- | :--- | :--- |
| 2 | 0 — Foundation | `docker-compose up` green; `seed.py` runs; all 5 institutions + catalog in DB |
| 5 | 1 — Ingestion | PDF ingestion returns valid canonical JSON for PESC, born-digital, and scanned types |
| 10 | 2 — Matching | recall@5 ≥75% on held-out GT; routing fires correctly for all confidence tiers |
| 17 | 3 — UI | End-to-end flow: upload → evaluate → student views → appeal submitted and resolved |
| 22 | 4 — Analytics | Analytics dashboard renders from real seeded data; equity audit script runs in CI |
| 24 | 5 — Demo | Public URL live; `seed --reset` works; Loom recorded; README complete |
