"""Orchestrates the Steam pipeline.

steam_hourly: top-100 player counts -> Snowflake -> dbt build
steam_daily:  the above plus store details and review history for every game

Paths come from environment variables set in airflow/start_airflow.sh.
"""

import os
from datetime import datetime, timedelta

from airflow.providers.standard.operators.bash import BashOperator
from airflow.sdk import DAG

REPO = os.environ.get("STEAM_REPO", "/opt/steam-data-pipeline")
# dbt and Airflow pin conflicting packages, so pipeline code has its own venv.
BIN = os.environ.get("STEAM_VENV", "/opt/steam-venv") + "/bin"


def build_dag(dag_id: str, schedule: str, mode: str) -> DAG:
    with DAG(
        dag_id=dag_id,
        schedule=schedule,
        start_date=datetime(2026, 12, 1),
        catchup=False,          # the API only serves current data, nothing to backfill
        max_active_runs=1,
        default_args={"retries": 2, "retry_delay": timedelta(minutes=2)},
        tags=["steam"],
        doc_md=__doc__,
    ) as dag:
        extract_load = BashOperator(
            task_id="extract_load",
            bash_command=f"{BIN}/python -m pipeline.run --mode {mode}",
            cwd=REPO,
            execution_timeout=timedelta(minutes=30),
        )
        # One pool slot: the two DAGs must not rebuild the same tables at once.
        dbt_build = BashOperator(
            task_id="dbt_build",
            bash_command=(f"{BIN}/dotenv run --no-override -- "
                          f"{BIN}/dbt build --project-dir dbt --profiles-dir dbt"),
            cwd=REPO,
            pool="dbt",
            execution_timeout=timedelta(minutes=15),
        )
        extract_load >> dbt_build
    return dag


hourly = build_dag("steam_hourly", "5 * * * *", "players")
daily = build_dag("steam_daily", "30 6 * * *", "full")
