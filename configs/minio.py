import os
from typing import BinaryIO

import logging

logger = logging.getLogger(__name__)

from minio import Minio
from collections.abc import Iterator
from typing import Any
from datetime import date
from contextlib import contextmanager
from pathlib import Path, PurePosixPath
from tempfile import TemporaryDirectory

class MinioStorage:
    """Owns one MinIO client for the lifetime of an ingestion run."""

    def __init__(self):
        logger.debug("Reading MinIO client configuration.")
        endpoint = os.getenv("MINIO_ENDPOINT")
        access_key = os.getenv("MINIO_ROOT_USER")
        secret_key = os.getenv("MINIO_ROOT_PASSWORD")
        secure = True if os.getenv("MINIO_SECURE") == "true" else False

        if not all([endpoint, access_key, secret_key]):
            logger.error("MinIO client configuration is incomplete.")
            raise ValueError(
                "MINIO_ENDPOINT, MINIO_ACCESS_KEY, and MINIO_SECRET_KEY "
                "must be configured."
            )

        self.client = Minio(
            endpoint=endpoint,
            access_key=access_key,
            secret_key=secret_key,
            secure=secure
        )
        logger.info("Initialized MinIO storage client (secure=%s).", secure)

    def ensure_bucket(self, bucket_name: str):
        logger.debug("Checking whether MinIO bucket '%s' exists.", bucket_name)
        if not self.client.bucket_exists(bucket_name):
            self.client.make_bucket(bucket_name)
            logger.info("Created MinIO bucket '%s'.", bucket_name)
        else:
            logger.debug("MinIO bucket '%s' already exists.", bucket_name)
            return

    def upload_file(self, data: BinaryIO, bucket_name: str, object_name: str, content_type: str = "application/octet-stream"):
        self.ensure_bucket(bucket_name)
        data.seek(0)
        length = data.getbuffer().nbytes
        logger.info(
            "Uploading %d bytes to MinIO bucket '%s' (content_type=%s).",
            length,
            bucket_name,
            content_type,
        )

        result = self.client.put_object(
            bucket_name=bucket_name,
            object_name=object_name,
            data=data,
            length=length,
            content_type=content_type
        )
        logger.info("MinIO upload completed (%d bytes).", length)
        return result

    def iter_objects(self, type_files: str, date: date, bucket_name: str, folder: str = None) -> Iterator[Any]:
        match (type_files):
            case "purchase-orders":
                prefix=f"{type_files}/{folder}/{date:%Y}/{date:%m}/{date:%d}/"
            case "exchange-rates":
                prefix=f"{type_files}/{date:%Y}/{date:%m}/{date:%d}/"

        objects = self.client.list_objects(
            bucket_name=bucket_name,
            prefix=prefix
        )

        for object in objects:
            yield object

    @contextmanager
    def download_object(self, bucket_name: str, object_name: str) -> Iterator[Path]:
        filename = PurePosixPath(object_name).name

        if not filename:
            logger.warning(
                f"Invalid object name: {object_name}"
            )

        with TemporaryDirectory(prefix="minio-etl-") as temp_dir:
            local_path = Path(temp_dir) / filename

            self.client.fget_object(
                bucket_name=bucket_name,
                object_name=object_name,
                file_path=str(local_path)
            )

            yield local_path