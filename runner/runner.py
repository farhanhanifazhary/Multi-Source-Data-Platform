import os
import sys
from datetime import datetime
from zoneinfo import ZoneInfo
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

from configs.sqlite import SQLiteDatabase
from configs.minio import MinioStorage
from src.connectors.google_drive.drive_service import GoogleDriveService
from src.ingestions.ingest_purchase_order import upload_from_drive, iter_new_files, initialize
from src.connectors.rest_api.frankfurter_api import fetch_exchange_rate
from src.transformations.transform_exchange_rate import filter_valid_data, transform_data
from src.loads.load_dataframe import load

folder_ids = [folder_id.strip() for folder_id in os.getenv("FOLDER_IDS", "").split(",")]
partition_timezone = "Asia/Jakarta"

drive = GoogleDriveService()
minio = MinioStorage()
sqlite3 = SQLiteDatabase()

def run_purchase_orders_ingestion():
    folders = initialize(sqlite3, drive, folder_ids)

    for file, folder in iter_new_files(sqlite3, drive, folders):
        ingestion_time = datetime.now(ZoneInfo(partition_timezone))

        upload_from_drive(drive, minio, sqlite3, file, folder, ingestion_time)

def run_exchange_rates_transformation():
    # Extract
    exchange_rates = fetch_exchange_rate()

    # Transform
    filtered_data = filter_valid_data(exchange_rates)
    transformed_df = transform_data(filtered_data)

    # Load
    load(minio, partition_timezone, transformed_df)
