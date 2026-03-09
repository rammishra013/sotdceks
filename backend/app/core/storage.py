"""
MinIO / S3-compatible object storage helpers.
Uses boto3 so that the same code works with AWS S3 in production.
"""

import logging
from typing import Any

import boto3
from botocore.client import BaseClient
from botocore.config import Config as BotoConfig
from botocore.exceptions import ClientError

from app.config import settings

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Client factory
# ---------------------------------------------------------------------------

_client: BaseClient | None = None
_presign_client: BaseClient | None = None


def get_storage_client() -> BaseClient:
    """Return a shared boto3 S3 client pointed at the MinIO endpoint."""
    global _client
    if _client is None:
        _client = boto3.client(
            "s3",
            endpoint_url=f"http://{settings.MINIO_ENDPOINT}",  # NOSONAR — internal Docker network uses HTTP
            aws_access_key_id=settings.MINIO_ACCESS_KEY,
            aws_secret_access_key=settings.MINIO_SECRET_KEY,
            config=BotoConfig(signature_version="s3v4"),
            region_name="us-east-1",
        )
        _ensure_bucket_exists(_client, settings.MINIO_BUCKET)
    return _client


def _get_presign_client() -> BaseClient:
    """Return a client that signs URLs using the external (browser-reachable) endpoint."""
    global _presign_client
    ext = settings.MINIO_EXTERNAL_ENDPOINT
    if not ext or ext == settings.MINIO_ENDPOINT:
        return get_storage_client()
    if _presign_client is None:
        scheme = "https" if settings.MINIO_EXTERNAL_USE_HTTPS else "http"
        _presign_client = boto3.client(
            "s3",
            endpoint_url=f"{scheme}://{ext}",
            aws_access_key_id=settings.MINIO_ACCESS_KEY,
            aws_secret_access_key=settings.MINIO_SECRET_KEY,
            config=BotoConfig(signature_version="s3v4"),
            region_name="us-east-1",
        )
    return _presign_client


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _ensure_bucket_exists(client: BaseClient, bucket: str) -> None:
    """Create the bucket if it does not already exist."""
    try:
        client.head_bucket(Bucket=bucket)
    except ClientError:
        logger.info("Bucket '%s' not found — creating it.", bucket)
        client.create_bucket(Bucket=bucket)


def upload_file(
    file_path: str,
    object_name: str,
    bucket: str | None = None,
    extra_args: dict[str, Any] | None = None,
) -> str:
    """Upload a local file to the storage bucket.

    Returns the object name (key) on success.
    """
    bucket = bucket or settings.MINIO_BUCKET
    client = get_storage_client()
    client.upload_file(
        Filename=file_path,
        Bucket=bucket,
        Key=object_name,
        ExtraArgs=extra_args or {},
    )
    logger.info("Uploaded %s → s3://%s/%s", file_path, bucket, object_name)
    return object_name


def get_presigned_url(
    object_name: str,
    bucket: str | None = None,
    expiry: int = 3600,
) -> str:
    """Generate a pre-signed GET URL for *object_name*.

    Uses the external endpoint for signing so URLs are browser-reachable.
    """
    bucket = bucket or settings.MINIO_BUCKET
    client = _get_presign_client()
    url: str = client.generate_presigned_url(
        "get_object",
        Params={"Bucket": bucket, "Key": object_name},
        ExpiresIn=expiry,
    )
    return url
