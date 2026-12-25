import json
import logging
import tempfile
import uuid
from pathlib import Path

from celery import Celery

from app.core.config import settings

logger = logging.getLogger(__name__)

celery_app = Celery(
    "credit_transfer",
    broker=settings.redis_url,
    backend=settings.redis_url,
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
)


def _get_sync_db():
    """Synchronous SQLAlchemy session for Celery workers."""
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker

    engine = create_engine(settings.sync_database_url, pool_pre_ping=True)
    Session = sessionmaker(bind=engine)
    return Session()


def _publish_progress(transcript_id: str, status: str, detail: str = "") -> None:
    try:
        import redis

        r = redis.from_url(settings.redis_url)
        channel = f"transcript:progress:{transcript_id}"
        payload = json.dumps({"transcript_id": transcript_id, "status": status, "detail": detail})
        r.publish(channel, payload)
    except Exception as exc:
        logger.warning("Failed to publish progress event: %s", exc)


@celery_app.task(name="process_transcript", bind=True, max_retries=2)
def process_transcript_task(self, transcript_id: str, object_key: str):
    """Full ingestion pipeline for an uploaded transcript."""
    from sqlalchemy import text

    from app import storage
    from app.ingestion.pipeline import process

    db = _get_sync_db()
    try:
        _publish_progress(transcript_id, "parsing", "Parsing document")

        # The local copy holds personal data: the folder is deleted even if parsing fails
        with tempfile.TemporaryDirectory() as folder:
            local_path = Path(folder) / Path(object_key).name
            storage.download_file(object_key, local_path)
            result = process(local_path, uuid.UUID(transcript_id))

        institution_id = None
        if result.institution and result.institution.unit_id:
            institution_id = db.execute(
                text("SELECT id FROM institutions WHERE ipeds_unit_id = :unit_id"),
                {"unit_id": result.institution.unit_id},
            ).scalar()

        _publish_progress(transcript_id, "inserting", f"Inserting {len(result.courses)} courses")

        # Bulk insert course rows
        for course in result.courses:
            db.execute(
                text("""
                    INSERT INTO courses_sending (
                        id, transcript_id, sending_institution_id, course_code, title, description,
                        credits_raw, credits_normalized, credit_system,
                        grade, grade_normalized, term, term_year, course_level,
                        field_confidences, source, bbox,
                        human_corrected_fields, anomaly_flags, created_at
                    ) VALUES (
                        :id, :transcript_id, :institution_id, :course_code, :title, :description,
                        :credits_raw, :credits_normalized, :credit_system,
                        :grade, :grade_normalized, :term, :term_year, :course_level,
                        CAST(:field_confidences AS jsonb), :source, CAST(:bbox AS jsonb),
                        :human_corrected_fields, :anomaly_flags, now()
                    ) ON CONFLICT (id) DO NOTHING
                """),
                {
                    "id": str(course.id),
                    "transcript_id": transcript_id,
                    "institution_id": institution_id,
                    "course_code": course.course_code,
                    "title": course.title,
                    "description": course.description,
                    "credits_raw": course.credits_raw,
                    "credits_normalized": course.credits_normalized,
                    "credit_system": course.credit_system,
                    "grade": course.grade,
                    "grade_normalized": course.grade_normalized,
                    "term": course.term,
                    "term_year": course.term_year,
                    "course_level": course.course_level,
                    "field_confidences": json.dumps(course.field_confidences),
                    "source": course.source,
                    "bbox": json.dumps(course.bbox) if course.bbox else None,
                    "human_corrected_fields": course.human_corrected_fields,
                    "anomaly_flags": course.anomaly_flags,
                },
            )

        final_status = "review" if result.needs_review() else "complete"
        if result.parse_errors:
            logger.warning("Transcript %s needs review: %s", transcript_id, result.parse_errors)
        db.execute(
            text("""
                UPDATE transcripts SET status = :status, sending_institution_id = :institution_id
                WHERE id = :id
            """),
            {"status": final_status, "institution_id": institution_id, "id": transcript_id},
        )
        db.commit()
        _publish_progress(transcript_id, final_status, f"{len(result.courses)} courses processed")

    except Exception as exc:
        db.rollback()
        logger.exception("process_transcript_task failed for %s", transcript_id)
        if self.request.retries < self.max_retries:
            raise self.retry(exc=exc, countdown=30) from exc
        try:
            db.execute(
                text("UPDATE transcripts SET status = 'failed' WHERE id = :id"),
                {"id": transcript_id},
            )
            db.commit()
        except Exception:
            logger.exception("Could not mark transcript %s as failed", transcript_id)
        _publish_progress(transcript_id, "failed", "Processing failed")
        raise
    finally:
        db.close()


@celery_app.task(name="rematch_course")
def rematch_course_task(course_id: str):
    """Placeholder — triggers matching engine re-evaluation after human correction."""
    logger.info("Re-match requested for course %s (matching engine Phase 2)", course_id)
    _publish_progress(course_id, "rematch_queued", "Re-matching will run in Phase 2")
