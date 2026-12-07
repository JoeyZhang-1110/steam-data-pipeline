"""Turn Steam API responses into raw records, one per API response."""

import logging
from datetime import datetime, timezone

import requests

from pipeline.steam_client import SteamClient

log = logging.getLogger(__name__)

# A few apps may be delisted or fail; a run with more failures than this is broken.
MAX_FAILURE_RATE = 0.2


def make_record(endpoint: str, payload: dict, app_id: int | None = None) -> dict:
    return {
        "endpoint": endpoint,
        "app_id": app_id,
        "extracted_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S"),
        "payload": payload,
    }


def chart_app_ids(chart_records: list[dict]) -> list[int]:
    """Every distinct app that appears on any of the charts."""
    return sorted(
        {row["appid"] for r in chart_records for row in r["payload"]["response"]["ranks"]}
    )


def extract_charts(client: SteamClient) -> list[dict]:
    records = [
        make_record("concurrent_players", client.concurrent_players()),
        make_record("most_played", client.most_played()),
    ]
    for r in records:
        if not r["payload"].get("response", {}).get("ranks"):
            raise ValueError(f"Steam returned an empty chart for {r['endpoint']}")
    return records


def extract_per_app(endpoint: str, fetch, app_ids: list[int]) -> list[dict]:
    """Call `fetch` for each app, tolerating a limited number of failures."""
    records, failed = [], []
    for i, app_id in enumerate(app_ids, 1):
        try:
            payload = fetch(app_id)
            # Steam signals "not available" in the body, as true/false or 1/0.
            if payload.get("success") not in (True, 1):
                raise ValueError("success flag not set")
            records.append(make_record(endpoint, payload, app_id))
        except (requests.RequestException, ValueError) as exc:
            log.warning("%s failed for app %s: %s", endpoint, app_id, exc)
            failed.append(app_id)
        if i % 25 == 0:
            log.info("%s: %d/%d", endpoint, i, len(app_ids))
    if len(failed) > MAX_FAILURE_RATE * len(app_ids):
        raise RuntimeError(f"{endpoint}: {len(failed)} of {len(app_ids)} apps failed")
    return records
