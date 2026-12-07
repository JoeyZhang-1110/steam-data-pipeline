#!/usr/bin/env bash
# Start Airflow locally (Linux / WSL). See README for the one-time install.
#   SNOWFLAKE_PRIVATE_KEY_PATH=/path/to/key.p8 ./airflow/start_airflow.sh
set -euo pipefail

export STEAM_REPO="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
export STEAM_VENV="${STEAM_VENV:-$HOME/steam-pipeline}"
AIRFLOW_VENV="${AIRFLOW_VENV:-$HOME/steam-airflow}"

export AIRFLOW_HOME="${AIRFLOW_HOME:-$HOME/airflow-steam}"
export AIRFLOW__CORE__DAGS_FOLDER="$STEAM_REPO/airflow/dags"
export AIRFLOW__CORE__LOAD_EXAMPLES=False
export AIRFLOW__CORE__DAGS_ARE_PAUSED_AT_CREATION=False
# Keep dbt output out of the repo so it cannot clash with manual dbt runs.
export DBT_TARGET_PATH="$HOME/steam-dbt/target" DBT_LOG_PATH="$HOME/steam-dbt/logs"
export PATH="$AIRFLOW_VENV/bin:$PATH"

airflow db migrate
airflow pools set dbt 1 "Serializes dbt builds"
exec airflow standalone     # http://localhost:8080
