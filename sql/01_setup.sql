-- One-time (idempotent) setup: database, schemas, stage and raw landing tables.
-- Run with:  python -m pipeline.setup_snowflake

CREATE DATABASE IF NOT EXISTS STEAM_DW COMMENT = 'Steam game popularity pipeline (MLDS 430)';
CREATE SCHEMA IF NOT EXISTS STEAM_DW.RAW       COMMENT = 'Untouched API responses';
CREATE SCHEMA IF NOT EXISTS STEAM_DW.STAGING   COMMENT = 'dbt staging views';
CREATE SCHEMA IF NOT EXISTS STEAM_DW.ANALYTICS COMMENT = 'dbt marts read by Streamlit';

CREATE FILE FORMAT IF NOT EXISTS STEAM_DW.RAW.NDJSON TYPE = JSON;
CREATE STAGE IF NOT EXISTS STEAM_DW.RAW.STEAM_STAGE FILE_FORMAT = STEAM_DW.RAW.NDJSON;

-- Each row is one API response: {endpoint, app_id, extracted_at, payload}.
-- Raw tables are append-only; dbt staging models pick the latest version.
CREATE TABLE IF NOT EXISTS STEAM_DW.RAW.CHARTS (
    record VARIANT NOT NULL, source_file STRING NOT NULL, loaded_at TIMESTAMP_NTZ DEFAULT SYSDATE());
CREATE TABLE IF NOT EXISTS STEAM_DW.RAW.APP_DETAILS (
    record VARIANT NOT NULL, source_file STRING NOT NULL, loaded_at TIMESTAMP_NTZ DEFAULT SYSDATE());
CREATE TABLE IF NOT EXISTS STEAM_DW.RAW.REVIEW_HISTOGRAMS (
    record VARIANT NOT NULL, source_file STRING NOT NULL, loaded_at TIMESTAMP_NTZ DEFAULT SYSDATE());
