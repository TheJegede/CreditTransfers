import asyncio
import uuid
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

from app.core.config import settings

_s3_client = None


def _get_client():
    global _s3_client
    if _s3_client is None:
        _s3_client = boto3.client(
            "s3",
            endpoint_url=f"http://{settings.minio_endpoint}",
            aws_access_key_id=settings.minio_root_user,
            aws_secret_access_key=settings.minio_root_password,
            region_name="us-east-1",
        )
        _ensure_bucket(_s3_client)
    return _s3_client


def _ensure_bucket(client) -> None:
    try:
        client.head_bucket(Bucket=settings.minio_bucket)
    except ClientError:
        client.create_bucket(Bucket=settings.minio_bucket)


def _upload_sync(local_path: Path, object_key: str) -> str:
    client = _get_client()
    client.upload_file(str(local_path), settings.minio_bucket, object_key)
    return object_key


def _download_sync(object_key: str, dest_path: Path) -> None:
    client = _get_client()
    client.download_file(settings.minio_bucket, object_key, str(dest_path))


async def upload_file(local_path: Path, transcript_id: uuid.UUID, filename: str) -> str:
    object_key = f"transcripts/{transcript_id}/{filename}"
    await asyncio.to_thread(_upload_sync, local_path, object_key)
    return object_key


async def download_file(object_key: str, dest_path: Path) -> None:
    await asyncio.to_thread(_download_sync, object_key, dest_path)
