"""Migration, seeding, upload and corrections against a real PostgreSQL server.

Runs in a temporary database, dropped afterwards. Skipped when no server is reachable.
"""

import os
import subprocess
import sys
import uuid
from pathlib import Path

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import create_engine, make_url, text
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.pool import NullPool

from app import storage, worker
from app.api.v1 import transcripts
from app.core.config import settings
from app.db.session import AsyncSessionLocal
from app.main import app

BACKEND = Path(__file__).parents[1]
SAMPLE_PESC = BACKEND / "tests" / "fixtures" / "sample_pesc.xml"


def run(*args, url: str) -> str:
    env = os.environ | {"SYNC_DATABASE_URL": url, "LOCAL_SYNC_DATABASE_URL": url}
    done = subprocess.run(
        [sys.executable, *args], cwd=BACKEND, env=env, capture_output=True, text=True
    )
    assert done.returncode == 0, done.stdout + done.stderr
    return done.stdout


@pytest.fixture(scope="module")
def database():
    """URL of a freshly migrated and seeded database."""
    server = make_url(settings.sync_database_url)
    admin = create_engine(
        server,
        isolation_level="AUTOCOMMIT",
        poolclass=NullPool,
        connect_args={"connect_timeout": 3},
    )
    name = f"test_{uuid.uuid4().hex[:12]}"
    try:
        with admin.connect() as conn:
            conn.execute(text(f"CREATE DATABASE {name}"))
    except Exception as exc:
        if os.environ.get("CI"):
            raise
        pytest.skip(f"no PostgreSQL server: {exc.__class__.__name__}")
    url = server.set(database=name).render_as_string(hide_password=False)
    try:
        run("-m", "alembic", "upgrade", "head", url=url)
        run("../seed.py", "--demo", url=url)
        yield url
    finally:
        with admin.connect() as conn:
            conn.execute(text(f"DROP DATABASE {name} WITH (FORCE)"))


@pytest.fixture
def query(database):
    engine = create_engine(database, poolclass=NullPool)

    def _query(sql: str, **params):
        with engine.connect() as conn:
            return conn.execute(text(sql), params).fetchall()

    return _query


class NoMessages:
    """Stands in for Redis: accepts a subscription and never has a message."""

    async def __aenter__(self):
        return self

    async def __aexit__(self, *_):
        return None

    def pubsub(self):
        return self

    async def subscribe(self, _):
        return None

    async def get_message(self, **_):
        return None


@pytest.fixture
async def client(database, monkeypatch):
    """The API with files kept in memory and the worker run inside the request."""
    files: dict[str, bytes] = {}

    async def upload(content, key):
        files[key] = content

    monkeypatch.setattr(storage, "upload_bytes", upload)
    monkeypatch.setattr(storage, "download_file", lambda key, to: to.write_bytes(files[key]))
    monkeypatch.setattr(settings, "sync_database_url", database)
    monkeypatch.setattr(worker, "_publish_progress", lambda *_: None)
    monkeypatch.setattr(transcripts.aioredis, "from_url", lambda _: NoMessages())

    original = AsyncSessionLocal.kw["bind"]
    engine = create_async_engine(
        make_url(database).set(drivername="postgresql+asyncpg"), poolclass=NullPool
    )
    AsyncSessionLocal.configure(bind=engine)
    worker.celery_app.conf.update(task_always_eager=True)
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as c:
        yield c
    worker.celery_app.conf.update(task_always_eager=False)
    AsyncSessionLocal.configure(bind=original)


async def upload(client, name, content):
    response = await client.post("/api/v1/transcripts/", files={"file": (name, content)})
    assert response.status_code == 202, response.text
    return response.json()["transcript_id"]


def test_models_match_the_migration(database):
    run("-m", "alembic", "check", url=database)


def test_demo_data_is_complete_and_a_second_run_changes_nothing(database, query):
    def counts():
        tables = ("institutions", "courses_receiving", "articulation_table", "courses_sending")
        return [query(f"SELECT count(*) FROM {t}")[0][0] for t in tables]

    assert counts() == [5, 130, 175, 1000]
    assert "already loaded" in run("../seed.py", "--demo", url=database)
    assert counts() == [5, 130, 175, 1000]


async def test_upload_is_parsed_and_linked_to_its_institution(client, query):
    tid = await upload(client, "Jane Doe transcript.xml", SAMPLE_PESC.read_bytes())

    body = (await client.get(f"/api/v1/transcripts/{tid}")).json()
    assert body["status"] == "complete"
    assert [c["course_code"] for c in body["courses"]][:2] == ["CS 101", "MATH 151"]

    [(path, institution)] = query(
        "SELECT t.upload_path, i.name FROM transcripts t"
        " JOIN institutions i ON i.id = t.sending_institution_id WHERE t.id = :id",
        id=tid,
    )
    assert path == f"transcripts/{tid}/original.xml"  # without the student's name
    assert institution == "Riverside Community College"


async def test_unreadable_upload_goes_to_review_and_progress_says_so(client):
    tid = await upload(client, "t.xml", b"<CollegeTranscript/>")
    response = await client.get(f"/api/v1/transcripts/{tid}/progress")
    assert '"status": "review"' in response.text


async def test_progress_of_unknown_transcript_is_404(client):
    response = await client.get(f"/api/v1/transcripts/{uuid.uuid4()}/progress")
    assert response.status_code == 404


async def test_storage_failure_is_reported(client, monkeypatch, query):
    async def broken(*_):
        raise ConnectionError

    monkeypatch.setattr(storage, "upload_bytes", broken)
    before = query("SELECT count(*) FROM transcripts")
    response = await client.post("/api/v1/transcripts/", files={"file": ("t.xml", b"<a/>")})
    assert response.status_code == 503
    assert query("SELECT count(*) FROM transcripts") == before


async def test_correction_updates_the_normalized_values(client):
    tid = await upload(client, "t.xml", SAMPLE_PESC.read_bytes())
    course = (await client.get(f"/api/v1/transcripts/{tid}")).json()["courses"][0]
    url = f"/api/v1/transcripts/{tid}/courses/{course['id']}"

    assert (await client.patch(url, json={"grade": "C", "credits_raw": 6})).status_code == 200
    assert (await client.patch(url, json={"credit_system": "quarter"})).status_code == 200

    courses = (await client.get(f"/api/v1/transcripts/{tid}")).json()["courses"]
    [fixed] = [c for c in courses if c["id"] == course["id"]]
    assert float(fixed["grade_normalized"]) == 2.0
    assert float(fixed["credits_normalized"]) == 4.0
    assert set(fixed["human_corrected_fields"]) == {"grade", "credits_raw", "credit_system"}


@pytest.mark.parametrize(
    "bad", [{"credit_system": "banana"}, {"grade": "x" * 50}, {"credits_raw": -1}]
)
async def test_bad_correction_is_rejected(client, bad):
    tid = await upload(client, "t.xml", SAMPLE_PESC.read_bytes())
    course = (await client.get(f"/api/v1/transcripts/{tid}")).json()["courses"][0]
    response = await client.patch(f"/api/v1/transcripts/{tid}/courses/{course['id']}", json=bad)
    assert response.status_code == 422
