import pandas as pd
import io
import pyarrow as pa
import pyarrow.parquet as pq

import logging

logger = logging.getLogger(__name__)

import sys
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent.parent))

from datetime import datetime
from zoneinfo import ZoneInfo

from configs.minio import MinioStorage

minio = MinioStorage()

def serialize_parquet(df: pd.DataFrame) -> io.BytesIO:
    table = pa.Table.from_pandas(df, preserve_index=False)

    buffer = io.BytesIO()

    pq.write_table(table, buffer, compression="snappy")

    buffer.seek(0)

    return buffer

def load(minio: MinioStorage, partition_timezone: ZoneInfo, df: pd.DataFrame):
    load_time = datetime.now(ZoneInfo(partition_timezone))
    minio.upload_file(
        data=serialize_parquet(df),
        bucket_name="silver-layer",
        object_name=f"exchange-rates/{load_time:%Y}/{load_time:%m}/{load_time:%d}/exchange_rate.parquet",
        content_type="application/vnd.apache.parquet"
    )