"""Thin client for the public (no API key) Steam endpoints used by the pipeline."""

import logging
import time

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

API = "https://api.steampowered.com"
STORE = "https://store.steampowered.com"

log = logging.getLogger(__name__)


class SteamClient:
    def __init__(self, store_delay: float = 1.5):
        # The store API allows roughly 200 requests per 5 minutes per IP, so
        # store calls are spaced out. The two store endpoints are called in turn.
        self.store_delay = store_delay
        self.session = requests.Session()
        # Retries cover dropped connections, rate limiting and server errors.
        retry = Retry(
            total=5,
            backoff_factor=2,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=("GET",),
        )
        self.session.mount("https://", HTTPAdapter(max_retries=retry))

    def _get(self, url: str, **params) -> dict:
        # Steam answers unknown store pages with a redirect to its home page;
        # not following it turns that into an error instead of an HTML body.
        resp = self.session.get(url, params=params, timeout=30, allow_redirects=False)
        resp.raise_for_status()
        if resp.is_redirect:
            raise requests.HTTPError(f"Unexpected redirect from {url}", response=resp)
        return resp.json()

    def concurrent_players(self) -> dict:
        """Top 100 games by players in game right now."""
        return self._get(f"{API}/ISteamChartsService/GetGamesByConcurrentPlayers/v1/")

    def most_played(self) -> dict:
        """Top 100 most played games, with last week's rank."""
        return self._get(f"{API}/ISteamChartsService/GetMostPlayedGames/v1/")

    def app_details(self, app_id: int) -> dict:
        """Store metadata: name, genres, US price, release date, ..."""
        time.sleep(self.store_delay)
        body = self._get(f"{STORE}/api/appdetails", appids=app_id, cc="us", l="english")
        # The response is keyed by app id: {"730": {"success": true, "data": {...}}}
        return (body or {}).get(str(app_id)) or {"success": False}

    def review_histogram(self, app_id: int) -> dict:
        """Positive / negative review counts: full history plus the last 30 days."""
        time.sleep(self.store_delay)
        return self._get(f"{STORE}/appreviewhistogram/{app_id}", l="english")
