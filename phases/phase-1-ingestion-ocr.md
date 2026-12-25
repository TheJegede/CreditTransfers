# Phase 1 — Ingestion & OCR Pipeline
**Weeks 3–5**

---

## Goals

Accept a PDF transcript and produce a structured canonical JSON transcript object with per-field confidence. This is the "mouth" of the system.

---

## Tasks

9. Build document classifier: detect born-digital PDF (check for text layer with pdfplumber) vs. scanned vs. PESC XML.

10. PESC XML parser: XSD-validate against PESC College Transcript v1.8 schema; extract CourseWork elements to canonical schema; mark as `confidence=1.0`.

11. Born-digital PDF parser: pdfplumber table extraction → pandas DataFrame → map to canonical schema; confidence derived from cell completeness.

12. Scanned PDF OCR pipeline: `pdf2image` → PaddleOCR PP-StructureV3 table mode → cell extraction → canonical schema mapping; per-cell confidence from PaddleOCR score.

13. Tesseract fallback: triggered when PaddleOCR confidence <0.70 for >30% of cells; pytesseract + layout parsing.

14. Vision-LLM fallback: triggered on Tesseract confidence <0.75; send page image to Claude API with structured prompt requesting JSON extraction; strip all PII from prompt before dispatch.

15. Institution resolver: fuzzy match institution name + state against IPEDS public dataset (CSV download, ~6,900 institutions); return UnitID + accreditation status from DAPIP CSV.

16. Canonical JSON schema validation with Pydantic v2; invalid rows create `HumanReviewRequired` events.

17. Upload endpoint: `POST /api/v1/transcripts` accepts multipart PDF or XML; returns `transcript_id`; triggers Celery async processing job; SSE endpoint for progress updates.

18. Evaluator correction API: `PATCH /api/v1/transcripts/{id}/courses/{course_id}` accepts field corrections; marks field as human-corrected; triggers re-match.

---

## Key Decisions

- **PaddleOCR over Tesseract as primary** — table detection is superior; Tesseract retained as fallback because it handles edge cases PaddleOCR misses on degraded scans.
- **Vision-LLM is third-stage only** — slow (~8–16s/page) and costs API credits; reserved for truly ambiguous inputs.
- **PESC XML is highest-confidence path** — always prefer it when available; Parchment delivers PESC for 40–60% of US institutional traffic.

---

## Build Order

PESC parser → born-digital PDF parser → OCR cascade → institution resolver → upload API → correction API

---

## Functional Requirements Covered

| FR | Requirement |
| :--- | :--- |
| FR-1.1 | Accept PDF transcript uploads (≤50 MB) and PESC XML v1.8 files |
| FR-1.2 | Detect born-digital PDFs and parse without OCR using pdfplumber |
| FR-1.3 | Run PaddleOCR PP-StructureV3 on scanned pages; fall back to Tesseract 5 on failure |
| FR-1.4 | Apply vision-LLM (Claude API free tier) as third-stage fallback for low-confidence cells |
| FR-1.5 | Emit canonical JSON schema per course row |
| FR-1.6 | Flag per-field confidence against thresholds: ≥0.95 pass, 0.85–0.95 soft flag, <0.85 human review |
| FR-1.7 | Resolve sending institution to IPEDS UnitID via fuzzy name match + state filter |
| FR-1.8 | Allow evaluator to correct OCR fields inline; corrections re-trigger matching |

---

## Go/No-Go Gate (Week 5)

PDF ingestion endpoint returns valid canonical JSON for all 3 test transcript types (PESC, born-digital, scanned); institution resolver hits >90% on synthetic names.

**Contingency:** Drop scanned PDF support to Phase 4 if OCR blocks timeline; use typed input fallback.

---

## Deliverable

```bash
curl -F "file=@transcript.pdf" http://localhost:8000/api/v1/transcripts
```

Returns a JSON transcript with structured course rows and per-field confidence scores. Test suite covers: PESC XML, born-digital PDF, scanned PDF, and a synthetic dirty scan.
