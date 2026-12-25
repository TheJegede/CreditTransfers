import asyncio
from pathlib import Path

import boto3
from botocore.exceptions import ClientError

from app.core.config import settings

_s3_client = None


def _get_client():
    global _s3_client
    if _s3_client is None:
        client = boto3.client(
            "s3",
            endpoint_url=f"http://{settings.minio_endpoint}",
            aws_access_key_id=settings.minio_root_user,
            aws_secret_access_key=settings.minio_root_password,
            region_name="us-east-1",
        )
        _ensure_bucket(client)
        _s3_client = client
    return _s3_client


def _ensure_bucket(client) -> None:
    try:
        client.head_bucket(Bucket=settings.minio_bucket)
    except ClientError:
        client.create_bucket(Bucket=settings.minio_bucket)


def _upload_sync(content: bytes, object_key: str) -> None:
    _get_client().put_object(Bucket=settings.minio_bucket, Key=object_key, Body=content)


def download_file(object_key: str, dest_path: Path) -> None:
    _get_client().download_file(settings.minio_bucket, object_key, str(dest_path))


async def upload_bytes(content: bytes, object_key: str) -> None:
    await asyncio.to_thread(_upload_sync, content, object_key)
