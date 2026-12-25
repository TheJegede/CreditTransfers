# Phase 2 — Matching Engine
**Weeks 6–10**

---

## Goals

The heart of the system and the most technically dense phase. Produces a structured decision with confidence, routing, and human-readable explanation for every course row in an ingested transcript.

---

## Sub-phases

| Sub-phase | Focus | Week |
| :--- | :--- | :--- |
| 2A | Catalog Indexing | 6 |
| 2B | Retrieval + Rerank | 7 |
| 2C | LLM Judge | 8 |
| 2D | Confidence Calibration & Routing | 9 |
| 2E | Integration & Batch Processing | 10 |

---

## 2A — Catalog Indexing (Week 6)

19. Generate embeddings for all receiving catalog courses using BAAI/bge-m3 (dense vector, 1024-dim); store in pgvector with HNSW index (`ef_construction=128`, `m=16`).

20. Build BM25 index over catalog descriptions + titles using `rank_bm25`; serialize to disk for fast reload.

21. Load cross-encoder `bge-reranker-v2-m3` with sentence-transformers; confirm CPU inference <500ms per pair.

22. Build simple catalog search API endpoint for evaluator UI typeahead: `GET /api/v1/catalog/search?q=calculus&dept=MATH`.

---

## 2B — Retrieval + Rerank (Week 7)

23. Implement Stage 1: exact `articulation_table` lookup on `(sending_institution_id, sending_course_code)`; if match found with `confidence=1.0`, skip to decision emit.

24. Implement Stage 2 hybrid retrieval: run BM25 + bge-m3 bi-encoder in parallel on course title + description; fuse with RRF (`k=60`); return top-20 candidates filtered by credit-hour band (±1 credit) and course level (100/200/300/400).

25. Implement Stage 3 cross-encoder: score all top-20 candidates against sending course; rerank; return top-5 with scores.

26. Unit test retrieval pipeline: for 50 known equivalencies, confirm correct match appears in top-5 ≥85% of the time.

---

## 2C — LLM Judge (Week 8)

27. Design structured prompt for Claude API (Haiku model):
    - **Input:** sending course metadata + top-5 candidates + rubric (topic overlap, learning outcomes, contact hours, prerequisite assumptions, level)
    - **Output:** JSON `{decision_class, primary_match_id, confidence, evidence_spans, rationale, rubric_scores}`

28. Implement citation validation: extract `evidence_spans` from LLM output; string-match each span back to source documents; reject and retry if any span is ungrounded (hallucinated).

29. Add prior-decision retrieval: for each sending course, vector-search the `decisions` table for top-3 similar prior cases; inject as few-shot examples in the LLM prompt.

30. Implement LLM fallback: if API unavailable or returns invalid JSON after 2 retries, emit cross-encoder-only decision with confidence capped at 0.72 and `fallback_mode=true` flag.

---

## 2D — Confidence Calibration & Routing (Week 9)

31. Implement temperature scaling on the cross-encoder score distribution using synthetic ground truth labels; compute optimal temperature T by minimizing ECE on held-out 20% split.

32. Implement routing logic:

    | Calibrated Confidence | Route |
    | :--- | :--- |
    | ≥0.90 | auto-approve |
    | 0.75–0.90 | evaluator queue |
    | 0.55–0.75 | faculty queue |
    | <0.55 | manual (low-confidence flag) |

    Write routing rules as a configurable policy YAML.

33. Implement conformal prediction set: for evaluator-queue items, emit a prediction set (e.g., `[MATH 101, MATH 150]`) at α=0.10 coverage; display set in review UI.

34. Implement anomaly detection flags:
    - Credit-hour mismatch >2
    - Course age >7 years (STEM)
    - Sending institution first-encounter
    - Quarter-to-semester conversion required
    - Foreign institution
    - Military/JST

35. Write decision serialization: every output writes a `DecisionRecord` to Postgres with all input hashes, model versions, prompt template hash, top-K candidates, routing reason, and timestamp.

---

## 2E — Integration & Batch Processing (Week 10)

36. Wire full pipeline into Celery task chain: ingest → per-course match → batch decision routing → notification events.

37. Build batch status API: `GET /api/v1/transcripts/{id}/status` returns per-course decision status with routing.

38. Performance test: process 100 synthetic transcript rows end-to-end; confirm ≤3s per course on CPU.

39. Build matching engine evaluation script: compare auto-decisions against synthetic ground truth; report precision, recall, F1 by decision class; run as CI step.

---

## Build Order

Catalog indexer → BM25 index → pgvector index → articulation table lookup → Stage 2 hybrid retrieval → Stage 3 reranker → temperature calibration → LLM judge → routing logic → batch pipeline → evaluation script

---

## Functional Requirements Covered

| FR | Requirement |
| :--- | :--- |
| FR-2.1 | Maintain articulation table; exact-match lookup is Stage 1 |
| FR-2.2 | Stage 2 hybrid retrieval: BM25 + bge-m3 bi-encoder; RRF fusion; top-20 candidates |
| FR-2.3 | Stage 3 cross-encoder rerank; top-5 with scores |
| FR-2.4 | LLM judge (Claude API) evaluates top-5 against structured rubric; emits structured JSON |
| FR-2.5 | Calibrated confidence output with threshold routing |
| FR-2.6 | Every decision includes matched courses, evidence spans, prior decisions, calibrated probability, anomaly flags |
| FR-2.7 | Quarter-to-semester credit conversion (×2/3); ECTS conversion (÷2) flagged |
| FR-2.8 | Age-limit policy enforcement (configurable; default: flag courses >7 years in STEM) |

---

## Go/No-Go Gate (Week 10)

- Matching engine recall@5 ≥75% on held-out synthetic GT
- Auto-decision route fires correctly for all confidence tiers
- LLM rationale cites valid spans ≥90% of time

**Contingency:** Drop LLM judge to Phase 4 if API issues; use cross-encoder-only with lower auto-approve threshold.

---

## Deliverable

```bash
python demo.py --transcript data/demo_transcript.pdf
```

Processes a 15-course transcript and prints a formatted decision report with routing, confidence tiers, evidence spans, and prior-decision citations. A Jupyter notebook shows the evaluation metrics against synthetic ground truth.
