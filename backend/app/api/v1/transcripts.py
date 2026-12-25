import json
import logging
import uuid
from pathlib import Path

import redis.asyncio as aioredis
from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from app import storage
from app.core.config import settings
from app.db.session import AsyncSessionLocal, get_db
from app.ingestion.schemas import (
    CourseCorrection,
    TranscriptUploadResponse,
    normalize_credits,
    normalize_grade,
)
from app.worker import process_transcript_task, rematch_course_task

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/transcripts", tags=["transcripts"])

_MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB
_ALLOWED_EXTENSIONS = {".pdf", ".xml"}
_FINISHED = {"complete", "review", "failed"}


async def _get_transcript_or_404(transcript_id: uuid.UUID, db: AsyncSession):
    result = await db.execute(
        text("SELECT id, status FROM transcripts WHERE id = :id"),
        {"id": str(transcript_id)},
    )
    row = result.fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Transcript not found")
    return row


@router.post("/", response_model=TranscriptUploadResponse, status_code=status.HTTP_202_ACCEPTED)
async def upload_transcript(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db),
):
    # Validate extension
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in _ALLOWED_EXTENSIONS:
        raise HTTPException(
            status_code=400,
            detail=f"Unsupported file type '{suffix}'. Accepted: .pdf, .xml",
        )

    # Read and size-check
    content = await file.read()
    if len(content) > _MAX_FILE_SIZE:
        raise HTTPException(status_code=413, detail="File exceeds 50 MB limit")

    transcript_id = uuid.uuid4()
    # The uploaded name often contains the student's name, so it is not kept
    object_key = f"transcripts/{transcript_id}/original{suffix}"
    try:
        await storage.upload_bytes(content, object_key)
    except Exception as exc:
        logger.exception("Could not store transcript %s", transcript_id)
        raise HTTPException(
            status_code=503, detail="File storage is unavailable. Please try again."
        ) from exc

    await db.execute(
        text("""
            INSERT INTO transcripts (id, upload_path, status, created_at)
            VALUES (:id, :path, 'parsing', now())
        """),
        {"id": str(transcript_id), "path": object_key},
    )
    await db.commit()

    try:
        process_transcript_task.delay(str(transcript_id), object_key)
    except Exception as exc:
        await db.execute(
            text("UPDATE transcripts SET status = 'failed' WHERE id = :id"),
            {"id": str(transcript_id)},
        )
        await db.commit()
        raise HTTPException(status_code=500, detail="Failed to enqueue processing task") from exc

    return TranscriptUploadResponse(
        transcript_id=transcript_id,
        status="parsing",
        message="Transcript accepted. Processing has started.",
    )


async def _current_status(transcript_id: uuid.UUID) -> str:
    # A short session of its own: the stream can stay open for minutes
    async with AsyncSessionLocal() as db:
        return (await _get_transcript_or_404(transcript_id, db)).status


@router.get("/{transcript_id}/progress")
async def transcript_progress(transcript_id: uuid.UUID):
    """SSE endpoint: the current status first, then updates until processing ends."""
    await _current_status(transcript_id)  # 404 before the stream starts

    async def event_generator():
        try:
            async with aioredis.from_url(settings.redis_url) as r, r.pubsub() as pubsub:
                # Subscribe before reading the status, so nothing is missed in between
                await pubsub.subscribe(f"transcript:progress:{transcript_id}")
                last = None
                while True:
                    current = await _current_status(transcript_id)
                    if current != last:
                        yield {"data": json.dumps({"status": current, "detail": ""})}
                        last = current
                    if current in _FINISHED:
                        return
                    # Wake up for a message, or look at the database again after 5 seconds
                    message = await pubsub.get_message(ignore_subscribe_messages=True, timeout=5)
                    if message:
                        payload = json.loads(message["data"])
                        yield {"data": json.dumps(payload)}
                        last = payload["status"]
                        if last in _FINISHED:
                            return
        except Exception:
            logger.exception("Progress stream failed for %s", transcript_id)
            yield {"data": json.dumps({"status": "error", "detail": "Progress is unavailable"})}

    return EventSourceResponse(event_generator())


@router.get("/{transcript_id}")
async def get_transcript(transcript_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    """Return transcript metadata and parsed course rows."""
    transcript = await _get_transcript_or_404(transcript_id, db)

    courses_result = await db.execute(
        text("""
            SELECT id, course_code, title, credits_raw, credits_normalized,
                   credit_system, grade, grade_normalized, term, term_year,
                   course_level, field_confidences, source, anomaly_flags,
                   human_corrected_fields
            FROM courses_sending
            WHERE transcript_id = :tid
            ORDER BY created_at
        """),
        {"tid": str(transcript_id)},
    )

    courses = [dict(row._mapping) for row in courses_result.fetchall()]
    return {
        "transcript_id": str(transcript_id),
        "status": transcript.status,
        "courses": courses,
    }


@router.patch("/{transcript_id}/courses/{course_id}", status_code=status.HTTP_200_OK)
async def correct_course(
    transcript_id: uuid.UUID,
    course_id: uuid.UUID,
    correction: CourseCorrection,
    db: AsyncSession = Depends(get_db),
):
    """Apply evaluator field corrections; marks fields as human-corrected."""
    await _get_transcript_or_404(transcript_id, db)

    result = await db.execute(
        text("""
            SELECT id, human_corrected_fields, grade, credits_raw, credit_system
            FROM courses_sending WHERE id = :id AND transcript_id = :tid
        """),
        {"id": str(course_id), "tid": str(transcript_id)},
    )
    row = result.fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Course not found on this transcript")

    existing_corrected: list = list(row.human_corrected_fields or [])
    updates: dict = {}
    corrected_fields: list[str] = list(existing_corrected)

    for field, value in correction.model_dump(exclude_none=True).items():
        updates[field] = value
        if field not in corrected_fields:
            corrected_fields.append(field)

    if not updates:
        return {"message": "No changes provided"}

    # Keep the normalized values in step with what was corrected
    if "grade" in updates:
        updates["grade_normalized"] = normalize_grade(updates["grade"])
    if "credits_raw" in updates or "credit_system" in updates:
        credits_raw = updates.get("credits_raw", row.credits_raw)
        updates["credits_normalized"] = normalize_credits(
            float(credits_raw) if credits_raw is not None else None,
            updates.get("credit_system", row.credit_system),
        )

    set_clauses = ", ".join(f"{k} = :{k}" for k in updates)
    updates["human_corrected_fields"] = corrected_fields
    updates["id"] = str(course_id)

    await db.execute(
        text(
            f"UPDATE courses_sending SET {set_clauses}, human_corrected_fields = :human_corrected_fields WHERE id = :id"
        ),
        updates,
    )
    await db.commit()

    # Trigger re-matching via Celery
    try:
        rematch_course_task.delay(str(course_id))
    except Exception:
        logger.warning("Could not queue re-matching for course %s", course_id)

    return {"message": "Corrections saved", "corrected_fields": corrected_fields}
