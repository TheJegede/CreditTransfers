#!/usr/bin/env python
"""Seed the Transfer Credit AI demo database.

Usage:
    python seed.py --demo     # populate DB with synthetic demo data
    python seed.py --reset    # wipe all rows, uploads included, and re-seed

Prerequisites:
    1. DB is running (docker compose up -d db)
    2. pip install -e backend/  (or uv pip install -e backend/)
    3. Only if the DB is not on localhost:5432, set LOCAL_SYNC_DATABASE_URL in the environment

The script uses the LOCAL_SYNC_DATABASE_URL env var (or falls back to SYNC_DATABASE_URL)
so it can connect to the DB from the host machine (localhost:5432) rather than
the Docker-internal hostname (db:5432).
"""

import argparse
import json
import os
import sys
import uuid
from pathlib import Path

# Add backend to path so app modules resolve
sys.path.insert(0, str(Path(__file__).parent / "backend"))

from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from alembic import command

# ---------------------------------------------------------------------------
# DB connection — prefer LOCAL_SYNC_DATABASE_URL for host-machine runs
# ---------------------------------------------------------------------------

DEFAULT_DB_URL = "postgresql+psycopg2://credituser:creditpass@localhost:5432/creditdb"
DB_URL = (
    os.environ.get("LOCAL_SYNC_DATABASE_URL")
    or os.environ.get("SYNC_DATABASE_URL")
    or DEFAULT_DB_URL
)


def get_engine():
    return create_engine(DB_URL, echo=False)


# ---------------------------------------------------------------------------
# Schema bootstrap
# ---------------------------------------------------------------------------

def bootstrap_schema() -> None:
    print("Bootstrapping schema...")
    backend = Path(__file__).parent / "backend"
    config = Config(backend / "alembic.ini")
    config.set_main_option("script_location", str(backend / "alembic"))
    os.environ["SYNC_DATABASE_URL"] = DB_URL  # read by alembic/env.py
    command.upgrade(config, "head")
    print("  Schema ready.")


# ---------------------------------------------------------------------------
# Wipe all data (--reset)
# ---------------------------------------------------------------------------

_WIPE_ORDER = [
    "appeals", "match_candidates", "decisions", "articulation_table",
    "courses_sending", "transcripts", "courses_receiving",
    "students", "evaluators", "institutions", "model_versions",
]


def wipe_data(engine) -> None:
    print("Wiping existing data...")
    with engine.begin() as conn:
        # audit_log is append-only — skip wipe to preserve history
        for table in _WIPE_ORDER:
            conn.execute(text(f"TRUNCATE TABLE {table} CASCADE"))
    print("  Wiped.")


# ---------------------------------------------------------------------------
# Load institutions
# ---------------------------------------------------------------------------

def load_institutions(session: Session) -> dict[str, uuid.UUID]:
    """Insert institutions from fixture; return {key: uuid}."""
    fixtures_path = Path(__file__).parent / "data" / "fixtures" / "institutions.json"
    institutions = json.loads(fixtures_path.read_text())

    key_to_id: dict[str, uuid.UUID] = {}
    for inst in institutions:
        # if the row already exists its id differs from the new one, so use the id returned
        inst_id = session.execute(
            text("""
                INSERT INTO institutions (id, ipeds_unit_id, name, type, state, accreditation_status)
                VALUES (:id, :ipeds_unit_id, :name, :type, :state, :accreditation_status)
                ON CONFLICT (ipeds_unit_id) DO UPDATE SET name = EXCLUDED.name
                RETURNING id
            """),
            {
                "id": str(uuid.uuid4()),
                "ipeds_unit_id": inst["ipeds_unit_id"],
                "name": inst["name"],
                "type": inst["type"],
                "state": inst["state"],
                "accreditation_status": inst["accreditation_status"],
            },
        ).scalar_one()
        key_to_id[inst["key"]] = inst_id
        print(f"  Institution: {inst['name']}")

    return key_to_id


# ---------------------------------------------------------------------------
# Load catalog courses
# ---------------------------------------------------------------------------

def load_catalog(session: Session, catalog: list[dict]) -> dict[str, uuid.UUID]:
    """Bulk-insert receiving catalog; return {course_code: uuid}."""
    code_to_id: dict[str, uuid.UUID] = {}
    rows = []
    for course in catalog:
        cid = uuid.uuid4()
        code_to_id[course["course_code"]] = cid
        rows.append({
            "id": str(cid),
            "course_code": course["course_code"],
            "title": course["title"],
            "description": course["description"],
            "credits": course["credits"],
            "level": course["level"],
            "department": course["department"],
            "catalog_year": course["catalog_year"],
        })

    # Batch insert in chunks
    chunk_size = 200
    for i in range(0, len(rows), chunk_size):
        chunk = rows[i : i + chunk_size]
        session.execute(
            text("""
                INSERT INTO courses_receiving
                    (id, course_code, title, description, credits, level, department, catalog_year)
                VALUES
                    (:id, :course_code, :title, :description, :credits, :level, :department, :catalog_year)
                ON CONFLICT DO NOTHING
            """),
            chunk,
        )
    print(f"  Catalog: {len(rows)} courses inserted.")
    return code_to_id


# ---------------------------------------------------------------------------
# Load articulation table
# ---------------------------------------------------------------------------

def load_articulation(
    session: Session,
    articulation: list[dict],
    inst_key_to_id: dict[str, uuid.UUID],
    code_to_id: dict[str, uuid.UUID],
) -> None:
    rows = []
    skipped = 0
    for entry in articulation:
        inst_id = inst_key_to_id.get(entry["institution_key"])
        recv_id = code_to_id.get(entry["receiving_code"])
        if not inst_id or not recv_id:
            skipped += 1
            continue
        rows.append({
            "id": str(uuid.uuid4()),
            "sending_institution_id": str(inst_id),
            "sending_course_code": entry["sending_code"],
            "receiving_course_id": str(recv_id),
            "confidence": entry["confidence"],
            "source": entry["source"],
            "notes": entry["notes"],
        })

    if rows:
        session.execute(
            text("""
                INSERT INTO articulation_table
                    (id, sending_institution_id, sending_course_code, receiving_course_id,
                     confidence, source, notes)
                VALUES
                    (:id, :sending_institution_id, :sending_course_code, :receiving_course_id,
                     :confidence, :source, :notes)
                ON CONFLICT (sending_institution_id, sending_course_code) DO NOTHING
            """),
            rows,
        )
    print(f"  Articulation: {len(rows)} entries inserted ({skipped} skipped — unknown code).")


# ---------------------------------------------------------------------------
# Load demo students + evaluators
# ---------------------------------------------------------------------------

def load_demo_users(session: Session) -> dict[str, uuid.UUID]:
    evaluator_id = uuid.uuid4()
    student_id = uuid.uuid4()

    session.execute(
        text("""
            INSERT INTO evaluators (id, email, name, role, department)
            VALUES (:id, :email, :name, :role, :dept)
            ON CONFLICT (email) DO NOTHING
        """),
        {"id": str(evaluator_id), "email": "evaluator@demo.edu", "name": "Alex Registrar", "role": "registrar", "dept": "Registrar's Office"},
    )
    session.execute(
        text("""
            INSERT INTO evaluators (id, email, name, role, department)
            VALUES (:id, :email, :name, :role, :dept)
            ON CONFLICT (email) DO NOTHING
        """),
        {"id": str(uuid.uuid4()), "email": "faculty@demo.edu", "name": "Dr. Jordan Faculty", "role": "faculty", "dept": "Mathematics"},
    )
    session.execute(
        text("""
            INSERT INTO students (id, email, name)
            VALUES (:id, :email, :name)
            ON CONFLICT (email) DO NOTHING
        """),
        {"id": str(student_id), "email": "student@demo.edu", "name": "Sam Transfer"},
    )
    print("  Demo users: evaluator@demo.edu, faculty@demo.edu, student@demo.edu")
    return {"evaluator": evaluator_id, "student": student_id}


# ---------------------------------------------------------------------------
# Load sending transcript rows
# ---------------------------------------------------------------------------

def load_transcripts(
    session: Session,
    transcripts: list[dict],
    inst_key_to_id: dict[str, uuid.UUID],
    users: dict[str, uuid.UUID],
) -> None:
    import json as _json

    # Group by institution
    by_inst: dict[str, list[dict]] = {}
    for row in transcripts:
        key = row["institution_key"]
        by_inst.setdefault(key, []).append(row)

    total_courses = 0
    for inst_key, rows in by_inst.items():
        inst_id = inst_key_to_id.get(inst_key)
        if not inst_id:
            continue

        # Create one transcript record per institution for the demo student
        transcript_id = uuid.uuid4()
        session.execute(
            text("""
                INSERT INTO transcripts (id, student_id, sending_institution_id, status)
                VALUES (:id, :student_id, :sending_institution_id, 'uploaded')
            """),
            {"id": str(transcript_id), "student_id": str(users["student"]), "sending_institution_id": str(inst_id)},
        )

        course_rows = []
        for row in rows:
            course_rows.append({
                "id": row["row_id"],
                "transcript_id": str(transcript_id),
                "sending_institution_id": str(inst_id),
                "course_code": row["course_code"],
                "title": row["title"],
                "description": row["description"],
                "credits_raw": row["credits_raw"],
                "credits_normalized": row["credits_normalized"],
                "credit_system": row["credit_system"],
                "grade": row["grade"],
                "grade_normalized": row.get("grade_normalized"),
                "term": row["term"],
                "term_year": row["term_year"],
                "course_level": row["course_level"],
                "field_confidences": _json.dumps(row.get("field_confidences", {})),
                "source": row["source"],
                "anomaly_flags": row.get("anomaly_flags", []),
            })

        chunk_size = 100
        for i in range(0, len(course_rows), chunk_size):
            chunk = course_rows[i : i + chunk_size]
            session.execute(
                text("""
                    INSERT INTO courses_sending
                        (id, transcript_id, sending_institution_id, course_code, title, description,
                         credits_raw, credits_normalized, credit_system, grade, grade_normalized,
                         term, term_year, course_level, field_confidences, source, anomaly_flags)
                    VALUES
                        (:id, :transcript_id, :sending_institution_id, :course_code, :title, :description,
                         :credits_raw, :credits_normalized, :credit_system, :grade, :grade_normalized,
                         :term, :term_year, :course_level, CAST(:field_confidences AS jsonb), :source,
                         :anomaly_flags)
                """),
                chunk,
            )
        total_courses += len(course_rows)
        print(f"  Transcript from {inst_key}: {len(course_rows)} course rows.")

    print(f"  Total sending courses: {total_courses}")


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Seed the Transfer Credit AI demo database")
    parser.add_argument("--demo", action="store_true", help="Populate DB with synthetic demo data")
    parser.add_argument("--reset", action="store_true", help="Wipe all rows, then re-seed")
    parser.add_argument("--seed-int", type=int, default=42, help="RNG seed for data generation")
    args = parser.parse_args()

    if not args.demo and not args.reset:
        parser.print_help()
        sys.exit(1)

    engine = get_engine()
    print(f"Connecting to: {engine.url}")
    bootstrap_schema()

    if args.reset:
        wipe_data(engine)
    else:
        with engine.connect() as conn:
            if conn.execute(text("SELECT COUNT(*) FROM courses_receiving")).scalar():
                print("Demo data is already loaded. Use --reset to wipe it and start again.")
                return

    if args.demo or args.reset:
        # Generate data
        sys.path.insert(0, str(Path(__file__).parent / "data" / "scripts"))
        from generate_synthetic import generate

        print(f"\nGenerating synthetic data (seed={args.seed_int})...")
        catalog, transcripts, articulation, _ = generate(seed=args.seed_int)
        print(f"  Generated {len(catalog)} catalog courses, {len(transcripts)} sending rows, {len(articulation)} articulation entries.\n")

        with Session(engine) as session:
            inst_key_to_id = load_institutions(session)
            session.flush()
            code_to_id = load_catalog(session, catalog)
            session.flush()
            load_articulation(session, articulation, inst_key_to_id, code_to_id)
            session.flush()
            users = load_demo_users(session)
            session.flush()
            load_transcripts(session, transcripts, inst_key_to_id, users)
            session.commit()

        print("\nSeed complete. Verification:")
        with engine.connect() as conn:
            for table in ["institutions", "courses_receiving", "articulation_table", "students", "courses_sending"]:
                count = conn.execute(text(f"SELECT COUNT(*) FROM {table}")).scalar()
                print(f"  {table}: {count:,} rows")


if __name__ == "__main__":
    main()
