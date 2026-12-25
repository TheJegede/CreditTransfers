import asyncio
import json
import tempfile
import uuid
from pathlib import Path

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession
from sse_starlette.sse import EventSourceResponse

from app.db.session import get_db
from app.ingestion.schemas import CourseCorrection, TranscriptUploadResponse

router = APIRouter(prefix="/transcripts", tags=["transcripts"])

_MAX_FILE_SIZE = 50 * 1024 * 1024  # 50 MB
_ALLOWED_EXTENSIONS = {".pdf", ".xml"}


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

    # Persist to temp file and upload to MinIO
    with tempfile.NamedTemporaryFile(suffix=suffix, delete=False) as tmp:
        tmp.write(content)
        tmp_path = Path(tmp.name)

    try:
        try:
            from app import storage
            object_key = await storage.upload_file(tmp_path, transcript_id, file.filename or "upload")
        except Exception:
            object_key = f"transcripts/{transcript_id}/{file.filename}"

        # Create transcript DB row
        await db.execute(
            text("""
                INSERT INTO transcripts (id, upload_path, status, created_at)
                VALUES (:id, :path, 'parsing', now())
            """),
            {"id": str(transcript_id), "path": object_key},
        )
        await db.commit()

        # Dispatch Celery task
        try:
            from app.worker import process_transcript_task
            process_transcript_task.delay(str(transcript_id), str(tmp_path), file.filename or "")
        except Exception:
            # Update status to failed if dispatch fails
            await db.execute(
                text("UPDATE transcripts SET status = 'failed' WHERE id = :id"),
                {"id": str(transcript_id)},
            )
            await db.commit()
            raise HTTPException(status_code=500, detail="Failed to enqueue processing task")

    finally:
        tmp_path.unlink(missing_ok=True)

    return TranscriptUploadResponse(
        transcript_id=transcript_id,
        status="parsing",
        message="Transcript accepted. Processing has started.",
    )


@router.get("/{transcript_id}/progress")
async def transcript_progress(transcript_id: uuid.UUID):
    """SSE endpoint for real-time processing status updates."""

    async def event_generator():
        try:
            import redis.asyncio as aioredis
            from app.core.config import settings

            r = aioredis.from_url(settings.redis_url)
            channel = f"transcript:progress:{transcript_id}"
            async with r.pubsub() as pubsub:
                await pubsub.subscribe(channel)
                async for message in pubsub.listen():
                    if message["type"] == "message":
                        data = message["data"]
                        if isinstance(data, bytes):
                            data = data.decode()
                        yield {"data": data}
                        payload = json.loads(data)
                        if payload.get("status") in ("complete", "failed"):
                            break
        except Exception as exc:
            yield {"data": json.dumps({"status": "error", "detail": str(exc)})}

    return EventSourceResponse(event_generator())


@router.get("/{transcript_id}")
async def get_transcript(transcript_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    """Return transcript metadata and parsed course rows."""
    await _get_transcript_or_404(transcript_id, db)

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
    return {"transcript_id": str(transcript_id), "courses": courses}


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
        text("SELECT id, human_corrected_fields FROM courses_sending WHERE id = :id AND transcript_id = :tid"),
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

    set_clauses = ", ".join(f"{k} = :{k}" for k in updates)
    updates["human_corrected_fields"] = corrected_fields
    updates["id"] = str(course_id)

    await db.execute(
        text(f"UPDATE courses_sending SET {set_clauses}, human_corrected_fields = :human_corrected_fields WHERE id = :id"),
        updates,
    )
    await db.commit()

    # Trigger re-matching via Celery
    try:
        from app.worker import rematch_course_task
        rematch_course_task.delay(str(course_id))
    except Exception:
        pass

    return {"message": "Corrections saved", "corrected_fields": corrected_fields}
