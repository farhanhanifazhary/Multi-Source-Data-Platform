import re
from collections.abc import Iterator
from datetime import datetime

import logging

logger = logging.getLogger(__name__)

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from configs.sqlite import SQLiteDatabase
from src.connectors.google_drive.drive_service import GoogleDriveService
from configs.minio import MinioStorage

def initialize(sqlite3: SQLiteDatabase, drive: GoogleDriveService, folder_ids: list[dict]) -> list[dict]:
    logger.info("Initializing purchase-order ingestion schema and folders.")
    sqlite3.initialize_schema()

    folders = [drive.get_folder(folder_id) for folder_id in folder_ids]
    for folder in folders:
        if folder.get("mimeType") != "application/vnd.google-apps.folder":
            logger.error("Configured Drive ID is not a folder (folder_id=%s).", folder.get("id"))
            raise ValueError(f"Drive ID is not a folder: {folder['id']}")

    sqlite3.upsert_folders(folders)
    logger.info("Initialized %d purchase-order folder(s).", len(folders))
    return folders

def safe_path_segment(value: str) -> str:
    """Keep a readable path segment while preventing path separators."""
    cleaned = re.sub(r"[^A-Za-z0-9._-]+", "_", value.strip())
    segment = cleaned.strip("._") or "unnamed"
    logger.debug(
        "Sanitized path segment (input_length=%d, output_length=%d).",
        len(value),
        len(segment),
    )
    return segment

def build_object_key(folder_name: str, file_id: str, file_name: str, ingestion_time: datetime) -> str:
    logger.debug("Building object key for Google Drive file (file_id=%s).", file_id)
    folder_segment = safe_path_segment(folder_name)
    file_segment = safe_path_segment(file_name)

    object_key = (
        f"purchase-orders/{folder_segment}/"
        f"{ingestion_time:%Y}/{ingestion_time:%m}/{ingestion_time:%d}/"
        f"{file_segment}.pdf"
    )
    logger.debug("Built object key for Google Drive file (file_id=%s).", file_id)
    return object_key

def upload_from_drive(drive: GoogleDriveService, minio: MinioStorage, sqlite3: SQLiteDatabase, file: dict, folder: dict, ingestion_time: datetime):
    file_id = file['id']
    mime_type = file.get("mimeType", "application/octet-stream")
    logger.info("Starting purchase-order file ingestion (file_id=%s).", file_id)
    object_key = build_object_key(
        folder_name=folder['name'],
        file_id=file_id,
        file_name=file['name'],
        ingestion_time=ingestion_time
    )

    buffer = drive.download_file(file_id)

    try:
        result = minio.upload_file(
            data=buffer,
            bucket_name="landing-zone",
            object_name=object_key,
            content_type=mime_type
        )

        record = {
            "id": file_id,
            "folder_id": folder["id"],
            "name": file["name"],
            "mime_type": mime_type,
            "object_key": object_key,
            "etag": getattr(result, "etag", None),
            "size_bytes": getattr(result, "size", None),
            "ingested_at": ingestion_time.isoformat(),
        }
        sqlite3.insert_file(record)

        logger.info(
            "Completed purchase-order file ingestion (file_id=%s, size_bytes=%s).",
            file_id,
            record["size_bytes"],
        )
    finally:
        buffer.close()

def iter_new_files(sqlite3: SQLiteDatabase, drive: GoogleDriveService, folders: list[dict]) -> Iterator[list[dict, dict]]:
    logger.info("Scanning %d Drive folder(s) for new files.", len(folders))
    existing_file_ids = sqlite3.get_existing_file_ids()
    discovered_files = 0
    new_files = 0

    for folder in folders:
        files = drive.list_files(folder['id'])
        discovered_files += len(files)
        logger.info(
            "Found %d file(s) in Drive folder (folder_id=%s).",
            len(files),
            folder['id'],
        )

        for file in files:
            if file["id"] in existing_file_ids:
                continue

            existing_file_ids.add(file["id"])
            new_files += 1

            yield file, folder

    logger.info(
        "Drive scanning completed "
        "(discovered=%d, new=%d, skipped=%d).",
        discovered_files,
        new_files,
        discovered_files - new_files,
    )


# def ingest_new_files(sqlite3: SQLiteDatabase, drive: GoogleDriveService, partition_timezone: str, folders: list) -> list[dict]:
#     folders = folders
#     logger.info("Scanning %d Drive folder(s) for new files.", len(folders))
#     existing_file_ids = sqlite3.get_existing_file_ids()
#     ingested_files = []
#     discovered_files = 0

#     for folder in folders:
#         files = drive.list_files(folder['id'])
#         discovered_files += len(files)
#         logger.info(
#             "Found %d file(s) in Drive folder (folder_id=%s).",
#             len(files),
#             folder['id'],
#         )

#         for file in files:
#             if file["id"] in existing_file_ids:
#                 continue

#             ingestion_time = datetime.now(
#                 ZoneInfo(partition_timezone)
#             )

#             record = upload_from_drive(drive, minio, sqlite3, file, folder, ingestion_time)

#             existing_file_ids.add(file["id"])
#             ingested_files.append(record)

#     logger.info(
#         "Purchase-order ingestion scan completed (discovered=%d, ingested=%d, skipped=%d).",
#         discovered_files,
#         len(ingested_files),
#         discovered_files - len(ingested_files),
#     )