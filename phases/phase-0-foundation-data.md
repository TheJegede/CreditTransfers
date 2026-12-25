# Phase 0 — Foundation & Data
**Weeks 1–2**

---

## Goals

Stand up the development environment and create a realistic synthetic dataset. Nothing ships to users in this phase, but every subsequent phase depends on it.

---

## Tasks

1. Create GitHub monorepo with structure: `/backend` (FastAPI), `/frontend` (Next.js), `/ml` (models/scripts), `/infra` (Docker Compose), `/data` (fixtures), `/docs`

2. Write `docker-compose.yml` spinning up:
   - PostgreSQL 16 + pgvector
   - Redis 7
   - MinIO
   - FastAPI backend (dev mode)
   - Next.js frontend (dev mode)
   - Celery worker

3. Define and migrate PostgreSQL schema: `institutions`, `courses_receiving` (catalog), `courses_sending` (transcript rows), `decisions`, `match_candidates`, `articulation_table`, `evaluators`, `students`, `appeals`, `audit_log`, `model_versions`

4. Build synthetic dataset generator:
   - 5 realistic sending institutions (community college, regional 4-year, HBCU, online, military)
   - 200 transcript rows per institution
   - 10–15% ambiguous/novel courses
   - 5% OCR-dirty variants

5. Scrape or download open catalog data: 3 representative receiving-institution catalogs from public university websites (course title + description + code + credits). Use `wget` + BeautifulSoup. Target: 800–1,200 courses.

6. Pull Open Syllabus Project sample data (API or published dataset download); align to catalog course IDs.

7. Populate `articulation_table` with 150–200 pre-known equivalencies covering the synthetic sending institutions — this is Stage 1 lookup data.

8. Configure pre-commit hooks (black, ruff, eslint), GitHub Actions CI (lint + pytest smoke test).

---

## Build Order

DB schema → seed script → Docker Compose → CI pipeline

---

## Go/No-Go Gate (Week 2)

- `docker-compose up` is green
- `seed.py` runs without errors
- All 5 synthetic sending institutions and receiving catalog are in DB

**Contingency:** Simplify catalog to static JSON if DB setup blocks.

---

## Deliverable

`docker-compose up` brings everything live. `python seed.py --demo` populates the database with synthetic data. The system is ready for pipeline development.
