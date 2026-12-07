"""Run sql/01_setup.sql. Safe to re-run."""

from pathlib import Path

from pipeline.load import connect

if __name__ == "__main__":
    sql = (Path(__file__).parents[1] / "sql" / "01_setup.sql").read_text(encoding="utf-8")
    with connect() as conn:
        for cur in conn.execute_string(sql):
            print(cur.fetchone()[0])
