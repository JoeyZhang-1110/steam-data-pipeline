"""Load raw records into Snowflake: NDJSON file -> internal stage -> COPY INTO."""

import json
import logging
import os
import tempfile
import uuid
from pathlib import Path

import snowflake.connector
from dotenv import load_dotenv

# Table names are interpolated into SQL below, so only these are accepted.
RAW_TABLES = {"CHARTS", "APP_DETAILS", "REVIEW_HISTOGRAMS"}

log = logging.getLogger(__name__)


def connect(**overrides):
    load_dotenv()
    params = {
        "account": os.environ["SNOWFLAKE_ACCOUNT"],
        "user": os.environ["SNOWFLAKE_USER"],
        "private_key_file": os.environ["SNOWFLAKE_PRIVATE_KEY_PATH"],
        "authenticator": "SNOWFLAKE_JWT",
        "role": os.environ["SNOWFLAKE_ROLE"],
        "warehouse": os.environ["SNOWFLAKE_WAREHOUSE"],
    }
    return snowflake.connector.connect(**{**params, **overrides})


def load_records(conn, table: str, records: list[dict]) -> int:
    """Append records to RAW.<table> and return the number of rows loaded."""
    if table not in RAW_TABLES:
        raise ValueError(f"Unknown raw table {table}")
    if not records:
        return 0
    database = os.environ["SNOWFLAKE_DATABASE"]
    raw = f"{database}.RAW"
    # A unique file name keeps COPY from confusing this load with an earlier one.
    name = f"{table.lower()}_{uuid.uuid4().hex}.json"
    with tempfile.TemporaryDirectory() as tmp, conn.cursor() as cur:
        path = Path(tmp) / name
        with path.open("w", encoding="utf-8", newline="\n") as f:
            for r in records:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")
        cur.execute(f"PUT 'file://{path.as_posix()}' @{raw}.STEAM_STAGE/{table}/ AUTO_COMPRESS=TRUE")
        cur.execute(
            f"""
            COPY INTO {raw}.{table} (record, source_file)
            FROM (SELECT $1, METADATA$FILENAME FROM @{raw}.STEAM_STAGE/{table}/)
            FILES = ('{name}.gz')
            FILE_FORMAT = (FORMAT_NAME = '{raw}.NDJSON')
            ON_ERROR = ABORT_STATEMENT
            """
        )
        # COPY result columns: file, status, rows_parsed, rows_loaded, ...
        loaded = sum(row[3] for row in cur.fetchall())
    if loaded != len(records):
        raise RuntimeError(f"{table}: loaded {loaded} rows, expected {len(records)}")
    log.info("Loaded %d rows into %s.%s", loaded, raw, table)
    return loaded
