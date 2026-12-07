import pytest
import requests

from pipeline.extract import chart_app_ids, extract_charts, extract_per_app, make_record
from pipeline.load import load_records


def chart(*ids):
    return {"response": {"ranks": [{"appid": i} for i in ids]}}


def test_chart_app_ids_are_distinct_across_charts():
    records = [make_record("a", chart(3, 1)), make_record("b", chart(1, 2))]
    assert chart_app_ids(records) == [1, 2, 3]


def test_empty_chart_is_an_error():
    class Client:
        def concurrent_players(self):
            return {"response": {}}

        def most_played(self):
            return chart(1)

    with pytest.raises(ValueError):
        extract_charts(Client())


def test_few_failures_are_skipped():
    def fetch(app_id):
        if app_id == 1:
            raise requests.ConnectionError("down")
        return {"success": 1, "id": app_id}

    records = extract_per_app("x", fetch, list(range(1, 11)))
    assert [r["app_id"] for r in records] == list(range(2, 11))


def test_many_failures_stop_the_run():
    with pytest.raises(RuntimeError):
        extract_per_app("x", lambda _: {"success": False}, [1, 2, 3])


def test_unknown_table_is_rejected():
    with pytest.raises(ValueError):
        load_records(None, "CHARTS; DROP TABLE X", [{}])
