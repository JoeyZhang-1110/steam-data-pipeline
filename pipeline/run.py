"""Extract + load entry point.

    python -m pipeline.run --mode players   # charts only, takes seconds (hourly)
    python -m pipeline.run --mode full      # charts + details + reviews, ~10 min (daily)
"""

import argparse
import logging

from pipeline.extract import chart_app_ids, extract_charts, extract_per_app
from pipeline.load import connect, load_records
from pipeline.steam_client import SteamClient


def main(mode: str) -> None:
    client = SteamClient()
    charts = extract_charts(client)
    with connect() as conn:
        load_records(conn, "CHARTS", charts)
    if mode == "players":
        return

    app_ids = chart_app_ids(charts)
    logging.info("Fetching details and reviews for %d apps", len(app_ids))
    details = extract_per_app("app_details", client.app_details, app_ids)
    reviews = extract_per_app("review_histogram", client.review_histogram, app_ids)
    # Connect only after the slow extraction, so no session sits idle.
    with connect() as conn:
        load_records(conn, "APP_DETAILS", details)
        load_records(conn, "REVIEW_HISTOGRAMS", reviews)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    logging.getLogger("snowflake").setLevel(logging.WARNING)
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--mode", choices=["players", "full"], default="full")
    main(parser.parse_args().mode)
