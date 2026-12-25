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
def process_transcript_task(self, transcript_id: str, file_path: str, original_filename: str):
    """Full ingestion pipeline for an uploaded transcript."""
    from sqlalchemy import text

    db = _get_sync_db()
    try:
        _publish_progress(transcript_id, "parsing", "Parsing document")

        # Download from MinIO to local temp if needed
        local_path = Path(file_path)
        if not local_path.exists():
            import asyncio
            from app import storage

            suffix = Path(original_filename).suffix.lower() or ".pdf"
            with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
                tmp_path = Path(tmp.name)

            object_key = f"transcripts/{transcript_id}/{original_filename}"
            asyncio.run(storage.download_file(object_key, tmp_path))
            local_path = tmp_path

        from app.ingestion.pipeline import process
        result = process(local_path, uuid.UUID(transcript_id))

        _publish_progress(transcript_id, "inserting", f"Inserting {len(result.courses)} courses")

        # Bulk insert course rows
        for course in result.courses:
            db.execute(
                text("""
                    INSERT INTO courses_sending (
                        id, transcript_id, course_code, title, description,
                        credits_raw, credits_normalized, credit_system,
                        grade, grade_normalized, term, term_year, course_level,
                        field_confidences, source, bbox,
                        human_corrected_fields, anomaly_flags, created_at
                    ) VALUES (
                        :id, :transcript_id, :course_code, :title, :description,
                        :credits_raw, :credits_normalized, :credit_system,
                        :grade, :grade_normalized, :term, :term_year, :course_level,
                        :field_confidences::jsonb, :source, :bbox::jsonb,
                        :human_corrected_fields, :anomaly_flags, now()
                    ) ON CONFLICT (id) DO NOTHING
                """),
                {
                    "id": str(course.id),
                    "transcript_id": transcript_id,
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

        final_status = "complete" if not result.parse_errors else "review"
        db.execute(
            text("UPDATE transcripts SET status = :status WHERE id = :id"),
            {"status": final_status, "id": transcript_id},
        )
        db.commit()
        _publish_progress(transcript_id, final_status, f"{len(result.courses)} courses processed")

    except Exception as exc:
        db.rollback()
        logger.exception("process_transcript_task failed for %s", transcript_id)
        try:
            db.execute(
                text("UPDATE transcripts SET status = 'failed' WHERE id = :id"),
                {"id": transcript_id},
            )
            db.commit()
        except Exception:
            pass
        _publish_progress(transcript_id, "failed", str(exc))
        raise self.retry(exc=exc, countdown=30)
    finally:
        db.close()


@celery_app.task(name="rematch_course")
def rematch_course_task(course_id: str):
    """Placeholder — triggers matching engine re-evaluation after human correction."""
    logger.info("Re-match requested for course %s (matching engine Phase 2)", course_id)
    _publish_progress(course_id, "rematch_queued", "Re-matching will run in Phase 2")
