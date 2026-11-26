import os
import sys
from io import BytesIO
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent.parent.parent))

import logging

logger = logging.getLogger(__name__)

from google.oauth2.service_account import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaIoBaseDownload

class GoogleDriveService:
    """Owns one Google Drive API service for the lifetime of an ingestion run."""

    def __init__(self):
        logger.debug("Reading Google Drive service configuration.")
        credentials_path_value = os.getenv("CREDENTIALS_FILE")
        if not credentials_path_value:
            logger.error("Google Drive configuration is missing CREDENTIALS_FILE.")
            raise ValueError("CREDENTIALS_FILE must be configured.")

        base_dir = Path(__file__).resolve().parent
        credentials_path = base_dir / os.getenv("CREDENTIALS_FILE")

        if not credentials_path.is_file():
            logger.error("Google Drive service-account file does not exist.")
            raise FileNotFoundError(
                f"Google service-account file not found: {credentials_path}"
            )

        scopes_value = os.getenv("SCOPES")
        if not scopes_value:
            logger.error("Google Drive configuration is missing SCOPES.")
            raise ValueError("SCOPES must be defined")

        scopes = [
            scope.strip()
            for scope in scopes_value.split(",")
            if scope.strip()
        ]

        credentials = Credentials.from_service_account_file(
            credentials_path,
            scopes=scopes
        )
        self.service = build(
            "drive",
            "v3",
            credentials=credentials,
            cache_discovery=False
        )
        logger.info("Initialized Google Drive API service.")

    def get_folder(self, folder_id: str) -> dict:
        logger.info("Fetching Google Drive folder metadata (folder_id=%s).", folder_id)
        folder = self.service.files().get(
            fileId=folder_id,
            fields="id, name, mimeType"
        ).execute()
        logger.info("Fetched Google Drive folder metadata (folder_id=%s).", folder_id)
        return folder

    
    def list_files(self, folder_id: str) -> dict:
        """Get all files from the target folder"""
        logger.info("Listing Google Drive files (folder_id=%s).", folder_id)
        files = []
        page_token = None
        page_count = 0

        while True:
            response = self.service.files().list(
                q=f"'{folder_id}' in parents and trashed = false",
                pageSize=1000,
                pageToken=page_token,
                fields='nextPageToken, files(id, name, mimeType, size)',
            ).execute()

            page_count += 1
            files.extend(response.get("files", []))
            page_token = response.get("nextPageToken")

            if not page_token:
                break

        logger.info(
            "Listed %d Google Drive files across %d page(s) (folder_id=%s).",
            len(files),
            page_count,
            folder_id,
        )
        return tuple(files)
        
    def download_file(self, file_id: str) -> BytesIO:
        logger.info("Downloading Google Drive file (file_id=%s).", file_id)
        request = self.service.files().get_media(fileId=file_id)
        buffer = BytesIO()
        downloader = MediaIoBaseDownload(buffer, request)

        done = False
        while not done:
            _, done = downloader.next_chunk()

        buffer.seek(0)
        logger.info(
            "Downloaded Google Drive file (file_id=%s, size_bytes=%d).",
            file_id,
            buffer.getbuffer().nbytes,
        )
        return buffer