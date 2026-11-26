# Multi-Source Data Platform

A work-in-progress data platform that collects purchase-order documents from Google Drive and foreign-exchange rates from the [Frankfurter API](https://www.frankfurter.dev/). The project is designed around a **Data Lakehouse** architecture, with MinIO as the object-storage layer and separate ingestion paths for document data and reference data.

The long-term goal is to make both data sources available for analysis independently or together. In particular, purchase-order values should be convertible to Indonesian rupiah (IDR) using the relevant exchange rates, providing a consistent basis for financial analysis and decision-making.

> **Project status:** The ingestion of purchase-order PDFs into the MinIO landing zone and the exchange-rate extraction, validation, transformation, and storage workflow are implemented. Purchase-order data extraction, the integrated analytical model, and downstream analytics are not yet complete.

## Project Goals

- Ingest purchase-order documents from configured Google Drive folders.
- Retrieve exchange-rate data from the Frankfurter API.
- Validate and clean exchange-rate records before storing them in a columnar format.
- Organize data in object storage so that future processing and analytical workloads can be added.
- Enable future analysis of purchase orders, exchange rates, and purchase orders converted to IDR.

## Architecture

The project follows a Data Lakehouse approach. MinIO stores the data objects, while SQLite is used as an operational registry for tracking Google Drive folders and files that have already been ingested.

```mermaid
flowchart TD
    GD[Google Drive<br/>Purchase-order PDFs] --> PI[Purchase-order ingestion]
    PI --> LZ[(MinIO<br/>landing-zone)]
    PI <--> SQ[(SQLite<br/>ingestion metadata)]

    FA[Frankfurter API<br/>Exchange rates] --> ER[Extract and validate]
    ER --> TR[Clean and transform]
    TR --> PQ[Parquet serialization]
    PQ --> SL[(MinIO<br/>silver-layer)]

    LZ -. Future: PDF extraction and modeling .-> PO[Structured purchase-order data]
    SL -. Future: currency mapping .-> FX[Curated exchange-rate data]
    PO -. Future: join by currency and date .-> AN[IDR-based analytics]
    FX -. Future: join by currency and date .-> AN
```

### Current storage layout

| Storage location | Contents | Status |
|---|---|---|
| `landing-zone` bucket | Purchase-order PDF files copied from Google Drive | Implemented |
| `silver-layer` bucket | Exchange-rate data serialized as Snappy-compressed Parquet | Implemented |
| SQLite database | Google Drive folder and ingested-file metadata | Implemented |
| Curated analytical datasets | Structured purchase orders and integrated purchase-order / FX data | Planned |

### Purchase-order ingestion

The purchase-order workflow:

1. Reads the configured Google Drive folder IDs.
2. Retrieves folder metadata and registers the folders in SQLite.
3. Lists files in each folder and checks their Drive file IDs against the SQLite registry.
4. Downloads files that have not previously been recorded.
5. Uploads each downloaded document to the `landing-zone` bucket.
6. Records the file metadata after a successful upload.

Objects are organized by source folder and ingestion date:

```text
landing-zone/
└── purchase-orders/
    └── <folder-name>/
        └── YYYY/MM/DD/<file-name>.pdf
```

The current workflow stores the original documents. It does **not** yet extract purchase-order fields from the PDFs or create structured purchase-order tables.

### Exchange-rate workflow

The exchange-rate workflow:

1. Requests data from the Frankfurter API endpoint `/v2/rates` with `IDR` as the configured base currency and the previous calendar day as the requested date.
2. Validates records with Pydantic.
3. Removes duplicate and null rows from the resulting DataFrame.
4. Builds a DataFrame with `date`, `currency_code`, and `rate_to_idr` columns.
5. Serializes the data to Parquet using Snappy compression.
6. Uploads the file to the `silver-layer` bucket.

Objects are partitioned by the load date in the `Asia/Jakarta` timezone:

```text
silver-layer/
└── exchange-rates/
    └── YYYY/MM/DD/exchange_rate.parquet
```

**Exchange-rate interpretation note:** The current transformation assigns `currency_code` from the API response's `base` field and calculates the reciprocal of `rate`. Since the request sets `base=IDR`, verify the resulting currency pair and rate direction before using this dataset for financial calculations. The final conversion-ready model has not yet been implemented.

## Technology Stack

- **Python 3.12** for application and pipeline logic
- **Google Drive API** for purchase-order document discovery and download
- **Frankfurter API** for exchange-rate data
- **MinIO** for object storage
- **SQLite** for ingestion metadata and duplicate-ingestion tracking
- **Pandas** for tabular data cleaning and transformation
- **Pydantic** for exchange-rate record validation
- **PyArrow / Parquet** for columnar serialization
- **Docker Compose** for running MinIO locally
- **uv** for Python dependency management (the repository includes `pyproject.toml` and `uv.lock`)

## Repository Structure

```text
.
├── configs/
│   ├── minio.py                 # MinIO storage client
│   └── sqlite.py                # SQLite metadata registry
├── runner/
│   └── runner.py                # Workflow orchestration
├── src/
│   ├── connectors/
│   │   ├── google_drive/
│   │   │   └── drive_service.py # Google Drive API client
│   │   └── rest_api/
│   │       └── frankfurter_api.py
│   ├── ingestions/
│   │   └── ingest_purchase_order.py
│   ├── transformations/
│   │   └── transform_exchange_rate.py
│   ├── loads/
│   │   └── load_dataframe.py   # Parquet serialization and MinIO load
│   └── utils/
│       └── logger.py
├── .env-example
├── docker-compose.yml
├── main.py
├── pyproject.toml
└── uv.lock
```

## Getting Started

### Prerequisites

- Python 3.12
- [uv](https://docs.astral.sh/uv/)
- Docker and Docker Compose
- A Google Cloud service account with read access to the target Google Drive folders
- Access to the Frankfurter API

### 1. Install dependencies

Clone the repository, move into the project directory, and install the dependencies:

```bash
uv sync
```

### 2. Configure environment variables

Create a local `.env` file from the example:

```bash
cp .env-example .env
```

Set the values required by the application:

```dotenv
ENV=development

# Google Drive
FOLDER_IDS=<comma-separated-google-drive-folder-ids>
CREDENTIALS_FILE=service-account.json
SCOPES=https://www.googleapis.com/auth/drive.readonly

# MinIO
MINIO_ENDPOINT=localhost:9000
MINIO_SECURE=false
MINIO_ROOT_USER=<minio-username>
MINIO_ROOT_PASSWORD=<minio-password>

# SQLite
DATABASE_NAME=drive.db
```

Place the Google service-account JSON file at:

```text
src/connectors/google_drive/service-account.json
```

`CREDENTIALS_FILE` is resolved relative to the `src/connectors/google_drive/` directory. Share the configured Drive folders with the service account so the API can list and download their files.

### 3. Start MinIO

The supplied Docker Compose file starts MinIO and exposes its S3-compatible API and console:

```bash
docker compose up -d minio
```

- API: `http://localhost:9000`
- Console: `http://localhost:9001`

The application creates the required buckets when it uploads an object. The MinIO credentials must match the values in `.env`.

### 4. Run the pipelines

Run the application from the repository root:

```bash
uv run python main.py
```

The current entry point runs the purchase-order ingestion workflow first, followed by the exchange-rate workflow.

## Current Limitations and Next Steps

The project is still under development. The main areas remaining are:

- Extract and normalize purchase-order information from the ingested PDF documents.
- Store structured purchase-order records in an appropriate curated layer.
- Review and standardize the currency-pair convention and rate direction in the exchange-rate transformation.
- Match purchase-order currencies and relevant transaction dates with exchange-rate records.
- Convert purchase-order amounts to IDR and expose analysis-ready datasets.
- Build analytical outputs for purchase orders, exchange rates, and combined financial insights.
- Add broader pipeline validation, failure handling, and automated tests.

## Security

Do not commit `.env`, Google service-account credentials, or production MinIO credentials. Use restricted credentials and grant the Google service account access only to the Drive folders required by the pipeline.
