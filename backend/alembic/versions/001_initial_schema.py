"""Initial schema: 12 tables + pgvector + audit_log trigger

Revision ID: 001
Revises:
Create Date: 2026-05-02
"""

from collections.abc import Sequence

import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

from alembic import op

revision: str = "001"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS vector")
    op.execute('CREATE EXTENSION IF NOT EXISTS "uuid-ossp"')

    # --- ENUM TYPES ---
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE institution_type AS ENUM (
                'community_college', 'four_year_public', 'four_year_private',
                'online', 'military', 'foreign'
            );
        EXCEPTION WHEN duplicate_object THEN null; END $$;
    """)
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE evaluator_role AS ENUM ('registrar', 'faculty', 'admin');
        EXCEPTION WHEN duplicate_object THEN null; END $$;
    """)
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE transcript_status AS ENUM (
                'uploaded', 'parsing', 'matching', 'review', 'complete', 'failed'
            );
        EXCEPTION WHEN duplicate_object THEN null; END $$;
    """)
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE course_level AS ENUM (
                '100', '200', '300', '400', 'graduate', 'unknown'
            );
        EXCEPTION WHEN duplicate_object THEN null; END $$;
    """)
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE credit_system AS ENUM (
                'semester', 'quarter', 'ects', 'cats', 'unknown'
            );
        EXCEPTION WHEN duplicate_object THEN null; END $$;
    """)
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE course_source AS ENUM (
                'pesc_xml', 'born_digital_pdf', 'ocr_paddle',
                'ocr_tesseract', 'llm_vision', 'manual'
            );
        EXCEPTION WHEN duplicate_object THEN null; END $$;
    """)
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE decision_class AS ENUM (
                'direct_equivalent', 'subject_elective', 'gen_ed',
                'generic_elective', 'denied', 'pending'
            );
        EXCEPTION WHEN duplicate_object THEN null; END $$;
    """)
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE confidence_tier AS ENUM (
                'auto_approve', 'evaluator_queue', 'faculty_queue', 'manual'
            );
        EXCEPTION WHEN duplicate_object THEN null; END $$;
    """)
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE stage_matched AS ENUM (
                'articulation_table', 'vector_retrieval', 'cross_encoder', 'llm_judge'
            );
        EXCEPTION WHEN duplicate_object THEN null; END $$;
    """)
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE override_reason_code AS ENUM (
                'topic_mismatch', 'credit_mismatch', 'level_mismatch', 'rigor_insufficient',
                'prerequisite_gap', 'department_policy', 'age_limit', 'other'
            );
        EXCEPTION WHEN duplicate_object THEN null; END $$;
    """)
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE appeal_status AS ENUM (
                'submitted', 'under_review', 'resolved_upheld',
                'resolved_reversed', 'withdrawn'
            );
        EXCEPTION WHEN duplicate_object THEN null; END $$;
    """)
    op.execute("""
        DO $$ BEGIN
            CREATE TYPE appeal_reason_code AS ENUM (
                'additional_evidence', 'policy_misapplication',
                'equivalent_outcomes', 'other'
            );
        EXCEPTION WHEN duplicate_object THEN null; END $$;
    """)

    # --- TABLES ---
    op.create_table(
        "institutions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("uuid_generate_v4()"),
        ),
        sa.Column("ipeds_unit_id", sa.String(8), unique=True),
        sa.Column("name", sa.String(300), nullable=False),
        sa.Column(
            "type",
            postgresql.ENUM(
                "community_college",
                "four_year_public",
                "four_year_private",
                "online",
                "military",
                "foreign",
                name="institution_type",
                create_type=False,
            ),
            nullable=False,
        ),
        sa.Column("state", sa.String(2)),
        sa.Column("accreditation_status", sa.String(100)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )

    op.create_table(
        "evaluators",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("uuid_generate_v4()"),
        ),
        sa.Column("email", sa.String(200), unique=True, nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column(
            "role",
            postgresql.ENUM(
                "registrar", "faculty", "admin", name="evaluator_role", create_type=False
            ),
            nullable=False,
        ),
        sa.Column("department", sa.String(100)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )

    op.create_table(
        "students",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("uuid_generate_v4()"),
        ),
        sa.Column("email", sa.String(200), unique=True, nullable=False),
        sa.Column("name", sa.String(200), nullable=False),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )

    op.create_table(
        "transcripts",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("uuid_generate_v4()"),
        ),
        sa.Column("student_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("students.id")),
        sa.Column(
            "sending_institution_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("institutions.id"),
        ),
        sa.Column("upload_path", sa.String(500)),
        sa.Column(
            "status",
            postgresql.ENUM(
                "uploaded",
                "parsing",
                "matching",
                "review",
                "complete",
                "failed",
                name="transcript_status",
                create_type=False,
            ),
            server_default="uploaded",
            nullable=False,
        ),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )

    op.create_table(
        "courses_receiving",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("uuid_generate_v4()"),
        ),
        sa.Column("course_code", sa.String(20), nullable=False, index=True),
        sa.Column("title", sa.String(200), nullable=False),
        sa.Column("description", sa.Text),
        sa.Column("credits", sa.Numeric(4, 1)),
        sa.Column(
            "level",
            postgresql.ENUM(
                "100",
                "200",
                "300",
                "400",
                "graduate",
                "unknown",
                name="course_level",
                create_type=False,
            ),
            server_default="unknown",
            nullable=False,
        ),
        sa.Column("department", sa.String(100), index=True),
        sa.Column("catalog_year", sa.Integer),
        sa.Column("embedding", sa.Text),  # placeholder; pgvector Vector(1024) added below
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    # Replace placeholder with real vector column
    op.execute("ALTER TABLE courses_receiving DROP COLUMN embedding")
    op.execute("ALTER TABLE courses_receiving ADD COLUMN embedding vector(1024)")

    op.create_table(
        "courses_sending",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("uuid_generate_v4()"),
        ),
        sa.Column(
            "transcript_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("transcripts.id"),
            nullable=False,
        ),
        sa.Column(
            "sending_institution_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("institutions.id"),
        ),
        sa.Column("course_code", sa.String(20)),
        sa.Column("title", sa.String(200)),
        sa.Column("description", sa.Text),
        sa.Column("credits_raw", sa.Numeric(4, 1)),
        sa.Column("credits_normalized", sa.Numeric(4, 1)),
        sa.Column(
            "credit_system",
            postgresql.ENUM(
                "semester",
                "quarter",
                "ects",
                "cats",
                "unknown",
                name="credit_system",
                create_type=False,
            ),
            server_default="semester",
            nullable=False,
        ),
        sa.Column("grade", sa.String(10)),
        sa.Column("grade_normalized", sa.Numeric(3, 1)),
        sa.Column("term", sa.String(50)),
        sa.Column("term_year", sa.Integer),
        sa.Column(
            "course_level",
            postgresql.ENUM(
                "100",
                "200",
                "300",
                "400",
                "graduate",
                "unknown",
                name="course_level",
                create_type=False,
            ),
            server_default="unknown",
            nullable=False,
        ),
        sa.Column("field_confidences", postgresql.JSONB),
        sa.Column(
            "source",
            postgresql.ENUM(
                "pesc_xml",
                "born_digital_pdf",
                "ocr_paddle",
                "ocr_tesseract",
                "llm_vision",
                "manual",
                name="course_source",
                create_type=False,
            ),
            server_default="manual",
            nullable=False,
        ),
        sa.Column("bbox", postgresql.JSONB),
        sa.Column("human_corrected_fields", postgresql.ARRAY(sa.String)),
        sa.Column("anomaly_flags", postgresql.ARRAY(sa.String)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_courses_sending_transcript_id", "courses_sending", ["transcript_id"])

    op.create_table(
        "articulation_table",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("uuid_generate_v4()"),
        ),
        sa.Column(
            "sending_institution_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("institutions.id"),
            nullable=False,
        ),
        sa.Column("sending_course_code", sa.String(20), nullable=False),
        sa.Column(
            "receiving_course_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("courses_receiving.id"),
            nullable=False,
        ),
        sa.Column("confidence", sa.Numeric(4, 3), server_default="1.000", nullable=False),
        sa.Column("source", sa.String(100)),
        sa.Column("notes", sa.Text),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.UniqueConstraint(
            "sending_institution_id", "sending_course_code", name="uq_articulation_sender_code"
        ),
    )
    op.create_index(
        "ix_articulation_table_sending_institution_id",
        "articulation_table",
        ["sending_institution_id"],
    )

    op.create_table(
        "decisions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("uuid_generate_v4()"),
        ),
        sa.Column(
            "course_row_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("courses_sending.id"),
            nullable=False,
        ),
        sa.Column(
            "decision_class",
            postgresql.ENUM(
                "direct_equivalent",
                "subject_elective",
                "gen_ed",
                "generic_elective",
                "denied",
                "pending",
                name="decision_class",
                create_type=False,
            ),
            nullable=False,
        ),
        sa.Column(
            "receiving_course_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("courses_receiving.id"),
        ),
        sa.Column("confidence_raw", sa.Numeric(4, 3)),
        sa.Column("confidence_calibrated", sa.Numeric(4, 3)),
        sa.Column(
            "confidence_tier",
            postgresql.ENUM(
                "auto_approve",
                "evaluator_queue",
                "faculty_queue",
                "manual",
                name="confidence_tier",
                create_type=False,
            ),
        ),
        sa.Column("prediction_set", postgresql.ARRAY(postgresql.UUID(as_uuid=True))),
        sa.Column("top_candidates", postgresql.JSONB),
        sa.Column("evidence_spans", postgresql.JSONB),
        sa.Column("prior_decisions_cited", postgresql.ARRAY(postgresql.UUID(as_uuid=True))),
        sa.Column("llm_rationale", sa.Text),
        sa.Column("llm_rationale_grounded", sa.Boolean),
        sa.Column("rubric_scores", postgresql.JSONB),
        sa.Column(
            "stage_matched",
            postgresql.ENUM(
                "articulation_table",
                "vector_retrieval",
                "cross_encoder",
                "llm_judge",
                name="stage_matched",
                create_type=False,
            ),
        ),
        sa.Column("embedding_model_version", sa.String(200)),
        sa.Column("reranker_model_version", sa.String(200)),
        sa.Column("llm_model_version", sa.String(200)),
        sa.Column("input_hash", sa.String(64)),
        sa.Column("anomaly_flags", postgresql.ARRAY(sa.String)),
        sa.Column("reviewer_id", postgresql.UUID(as_uuid=True), sa.ForeignKey("evaluators.id")),
        sa.Column(
            "override_reason_code",
            postgresql.ENUM(
                "topic_mismatch",
                "credit_mismatch",
                "level_mismatch",
                "rigor_insufficient",
                "prerequisite_gap",
                "department_policy",
                "age_limit",
                "other",
                name="override_reason_code",
                create_type=False,
            ),
        ),
        sa.Column("override_rationale", sa.Text),
        sa.Column("finalized_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_decisions_course_row_id", "decisions", ["course_row_id"])

    op.create_table(
        "match_candidates",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("uuid_generate_v4()"),
        ),
        sa.Column(
            "course_row_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("courses_sending.id"),
            nullable=False,
        ),
        sa.Column(
            "receiving_course_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("courses_receiving.id"),
            nullable=False,
        ),
        sa.Column("stage", sa.String(50), nullable=False),
        sa.Column("score", sa.Numeric(6, 4)),
        sa.Column("rank", sa.Integer),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )
    op.create_index("ix_match_candidates_course_row_id", "match_candidates", ["course_row_id"])

    op.create_table(
        "appeals",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("uuid_generate_v4()"),
        ),
        sa.Column(
            "decision_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("decisions.id"),
            nullable=False,
        ),
        sa.Column(
            "student_id",
            postgresql.UUID(as_uuid=True),
            sa.ForeignKey("students.id"),
            nullable=False,
        ),
        sa.Column(
            "reason_code",
            postgresql.ENUM(
                "additional_evidence",
                "policy_misapplication",
                "equivalent_outcomes",
                "other",
                name="appeal_reason_code",
                create_type=False,
            ),
            nullable=False,
        ),
        sa.Column("statement", sa.Text),
        sa.Column("document_path", sa.String(500)),
        sa.Column(
            "status",
            postgresql.ENUM(
                "submitted",
                "under_review",
                "resolved_upheld",
                "resolved_reversed",
                "withdrawn",
                name="appeal_status",
                create_type=False,
            ),
            server_default="submitted",
            nullable=False,
        ),
        sa.Column("sla_deadline", sa.DateTime(timezone=True)),
        sa.Column("resolved_at", sa.DateTime(timezone=True)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )

    op.create_table(
        "audit_log",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("uuid_generate_v4()"),
        ),
        sa.Column("event_type", sa.String(100), nullable=False),
        sa.Column("entity_type", sa.String(100), nullable=False),
        sa.Column("entity_id", postgresql.UUID(as_uuid=True)),
        sa.Column("actor_id", postgresql.UUID(as_uuid=True)),
        sa.Column("actor_type", sa.String(50)),
        sa.Column("payload", postgresql.JSONB),
        sa.Column("model_version", sa.String(200)),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
    )

    # INSERT-only trigger on audit_log (ADR-004)
    op.execute("""
        CREATE OR REPLACE FUNCTION prevent_audit_log_modification()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION 'audit_log is append-only: UPDATE and DELETE are not permitted';
        END;
        $$ LANGUAGE plpgsql;
    """)
    op.execute("""
        CREATE TRIGGER enforce_audit_log_immutability
        BEFORE UPDATE OR DELETE ON audit_log
        FOR EACH ROW EXECUTE FUNCTION prevent_audit_log_modification();
    """)

    op.create_table(
        "model_versions",
        sa.Column(
            "id",
            postgresql.UUID(as_uuid=True),
            primary_key=True,
            server_default=sa.text("uuid_generate_v4()"),
        ),
        sa.Column("component", sa.String(100), nullable=False),
        sa.Column("model_id", sa.String(200), nullable=False),
        sa.Column(
            "deployed_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False
        ),
        sa.Column("accuracy_delta", sa.Numeric(5, 4)),
        sa.Column("human_agreement_rate", sa.Numeric(5, 4)),
        sa.Column("override_rate", sa.Numeric(5, 4)),
        sa.Column("notes", sa.Text),
    )

    # Seed initial model version records
    op.execute("""
        INSERT INTO model_versions (component, model_id, notes) VALUES
        ('embedding', 'BAAI/bge-m3', 'Initial deployment — Phase 2'),
        ('reranker', 'BAAI/bge-reranker-v2-m3', 'Initial deployment — Phase 2'),
        ('llm_judge', 'claude-haiku-4-5-20251001', 'Initial deployment — Phase 2')
    """)


def downgrade() -> None:
    op.execute("DROP TRIGGER IF EXISTS enforce_audit_log_immutability ON audit_log")
    op.execute("DROP FUNCTION IF EXISTS prevent_audit_log_modification()")

    for table in [
        "model_versions",
        "audit_log",
        "appeals",
        "match_candidates",
        "decisions",
        "articulation_table",
        "courses_sending",
        "courses_receiving",
        "transcripts",
        "students",
        "evaluators",
        "institutions",
    ]:
        op.drop_table(table)

    for enum_name in [
        "institution_type",
        "evaluator_role",
        "transcript_status",
        "course_level",
        "credit_system",
        "course_source",
        "decision_class",
        "confidence_tier",
        "stage_matched",
        "override_reason_code",
        "appeal_status",
        "appeal_reason_code",
    ]:
        op.execute(f"DROP TYPE IF EXISTS {enum_name}")
