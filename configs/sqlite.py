import os
from dotenv import load_dotenv

load_dotenv()

import logging

logger = logging.getLogger(__name__)

import sqlite3
from contextlib import contextmanager

class SQLiteDatabase:
    """Owns database configuration; opens a short-lived connection per operation."""

    def __init__(self):
        logger.debug("Reading SQLite database configuration.")
        self.database_name = os.getenv("DATABASE_NAME")
        if not self.database_name:
            logger.error("SQLite database configuration is missing DATABASE_NAME.")
            raise ValueError("DATABASE_NAME must be configured.")
        logger.info("SQLite database configuration loaded.")

    @contextmanager
    def connection(self):
        logger.debug("Opening SQLite database connection.")
        conn = sqlite3.connect(self.database_name)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")

        try:
            yield conn
            conn.commit()
            logger.debug("Committed SQLite transaction.")
        except Exception:
            conn.rollback()
            logger.exception("SQLite transaction failed.")
            raise
        finally:
            conn.close()
            logger.debug("Closed SQLite database connection.")

    def initialize_schema(self):
        logger.info("Initializing SQLite schema.")
        with self.connection() as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS folders (
                    id TEXT PRIMARY KEY,
                    name TEXT NOT NULL
                )
            """)
            conn.execute("""
                CREATE TABLE IF NOT EXISTS files (
                    id TEXT PRIMARY KEY,
                    folder_id TEXT NOT NULL,
                    name TEXT NOT NULL,
                    mime_type TEXT NOT NULL,
                    etag TEXT,
                    size_bytes INTEGER,
                    ingested_at TEXT NOT NULL,
                    FOREIGN KEY (folder_id) REFERENCES folders(id)
                )
            """)

            # You can add index if necessary such as if data becomes thousands or millions rows
            # You can use the query below for index's example

            # conn.execute(
            #     """
            #     CREATE UNIQUE INDEX IF NOT EXISTS idx_files_object_key
            #     ON files(object_key)
            #     WHERE object_key IS NOT NULL
            #     """
            # )
        logger.info("SQLite schema initialization completed.")
    
    def upsert_folders(self, folders: list[dict]):
        logger.info("Upserting %d folder records into SQLite.", len(folders))
        with self.connection() as conn:
            conn.executemany(
                """
                INSERT INTO folders (id, name)
                VALUES (?, ?)
                ON CONFLICT(id) DO UPDATE SET name = excluded.name
                """,
                [(folder['id'], folder['name']) for folder in folders]
            )
        logger.info("Finished upserting %d folder records into SQLite.", len(folders))
        

    def get_existing_file_ids(self) -> set[str]:
        logger.debug("Loading existing file IDs from SQLite.")
        with self.connection() as conn:
            rows = conn.execute("SELECT id FROM files").fetchall()
            file_ids = {row['id'] for row in rows}
        logger.info("Loaded %d existing file IDs from SQLite.", len(file_ids))
        return file_ids

    def insert_file(self, file_record: dict) -> None:
        logger.debug("Inserting file record into SQLite (file_id=%s).", file_record["id"])
        with self.connection() as conn:
            conn.execute(
                """
                INSERT INTO files (
                    id, folder_id, name, mime_type,
                    etag, size_bytes, ingested_at
                )
                VALUES (?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    file_record["id"],
                    file_record["folder_id"],
                    file_record["name"],
                    file_record["mime_type"],
                    file_record.get("etag"),
                    file_record.get("size_bytes"),
                    file_record["ingested_at"],
                ),
            )
        logger.info("Inserted file record into SQLite (file_id=%s).", file_record["id"])