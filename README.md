# Transfer Credit AI

Reads college transcripts into structured course records, as the first part of a planned system for
evaluating transfer credit.

## What works

| Part | State |
| :--- | :--- |
| Upload API, background processing, live progress | Works |
| PESC College Transcript XML, PDF with text | Works |
| Scanned PDF | Works with Tesseract; every scan is marked for human review |
| College name → IPEDS ID (4,353 US institutions) | Works; unsure matches are left open |
| Corrections by an evaluator | Works through the API |
| Synthetic demo data with known answers | Works |
| Course matching, decisions, evaluator dashboard, student portal | **Not built** |
| Login and access control | **Not built: do not put real transcripts in it or expose it to a network** |

The accuracy targets in `CLAUDE.md` are targets. Nothing has been measured against them yet.

## Run it

Needs Docker, and Python 3.12 for the demo data.

```bash
cp .env.example .env
docker compose up
pip install -e backend/
python seed.py --demo
```

API documentation is at http://localhost:8000/docs, the home page at http://localhost:3000.

If you ran a version from before the migration was fixed, its tables block the new ones. Remove the
old local database first; this deletes everything in it: `docker compose down -v`.

## Test it

```bash
cd backend
pip install -e ".[dev]"
pytest
```

The database tests need PostgreSQL with pgvector (`docker compose up -d db`) and use a temporary
database. The scan tests need Tesseract and Poppler. Without them those tests are skipped.

## Good to know

- **Scans and Claude:** if Tesseract is unsure and `ANTHROPIC_API_KEY` is set, the page image goes to
  Claude. Everything above the course table is cut off first, and lines with personal details are
  blacked out. Without a key nothing is sent.
- **PaddleOCR** is tried first if installed (`pip install paddlepaddle paddleocr`). That step has not
  been tested with the real package.
- **Demo data** is made by rules: 130 handwritten courses, the rest reworded from the catalog. A good
  score on it shows that a matcher works, not how it would do on real transcripts.
- **College list** comes from [IPEDS HD2024](https://nces.ed.gov/ipeds/datacenter/data/HD2024.zip);
  rebuild it with `data/scripts/build_institutions.py`. Three demo colleges are added to it.
