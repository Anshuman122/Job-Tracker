"""Small HTTP helper: one session, retries, and a polite delay per host."""
from __future__ import annotations

import os
import threading
import time
from urllib.parse import urlparse

import requests

USER_AGENT = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/131.0 Safari/537.36 personal-job-tracker"
)
TIMEOUT = 30
MIN_GAP_PER_HOST = 0.5  # seconds between two requests to the same host
# All Workday tenants (<tenant>.wdN.myworkdayjobs.com) share one rate limit per IP,
# so they are throttled as a single host. JT_WORKDAY_GAP (seconds) overrides the gap.
SHARED_HOSTS = {"myworkdayjobs.com": float(os.environ.get("JT_WORKDAY_GAP") or 1.0)}
COOLDOWN_AFTER_429 = 20.0  # seconds every request to that host waits after a 429

_session = requests.Session()
_session.headers.update({"User-Agent": USER_AGENT, "Accept": "application/json, text/html;q=0.9"})
# requests keeps connection pools for only 10 hosts by default. With hundreds of career
# sites and 12 threads, pools kept getting evicted, so almost every request paid for a
# new TLS handshake (and a CA-bundle load): CPU-bound and very slow. Keep one per host.
_adapter = requests.adapters.HTTPAdapter(pool_connections=1000, pool_maxsize=16)
_session.mount("https://", _adapter)
_session.mount("http://", _adapter)
_last_hit: dict[str, float] = {}
_host_locks: dict[str, threading.Lock] = {}
_registry_lock = threading.Lock()


def throttle_key(url: str) -> tuple[str, float]:
    host = urlparse(url).netloc.lower()
    for shared, gap in SHARED_HOSTS.items():
        if host == shared or host.endswith("." + shared):
            return shared, gap
    return host, MIN_GAP_PER_HOST


class HttpError(Exception):
    def __init__(self, status: int, url: str):
        super().__init__(f"HTTP {status} for {url}")
        self.status = status
        self.url = url


def _wait_turn(url: str) -> None:
    key, min_gap = throttle_key(url)
    with _registry_lock:
        lock = _host_locks.setdefault(key, threading.Lock())
    with lock:
        gap = time.monotonic() - _last_hit.get(key, 0.0)
        if gap < min_gap:
            time.sleep(min_gap - gap)
        _last_hit[key] = time.monotonic()


def _cool_down(url: str) -> None:
    """After a 429, make every thread wait before the next request to that host."""
    key, _ = throttle_key(url)
    with _registry_lock:
        _last_hit[key] = max(_last_hit.get(key, 0.0), time.monotonic() + COOLDOWN_AFTER_429)


def request(method: str, url: str, *, retries: int = 3, **kwargs) -> requests.Response:
    kwargs.setdefault("timeout", TIMEOUT)
    last_exc: Exception | None = None
    for attempt in range(retries):
        _wait_turn(url)
        try:
            resp = _session.request(method, url, **kwargs)
        except requests.RequestException as exc:
            last_exc = exc
        else:
            if resp.status_code == 429:
                last_exc = HttpError(resp.status_code, url)
                _cool_down(url)
                continue
            if resp.status_code >= 500:
                last_exc = HttpError(resp.status_code, url)
            elif resp.status_code >= 400:
                raise HttpError(resp.status_code, url)
            else:
                return resp
        time.sleep(2 ** attempt)
    assert last_exc is not None
    raise last_exc


def get_json(url: str, **kwargs):
    return request("GET", url, **kwargs).json()


def post_json(url: str, payload: dict, **kwargs):
    return request("POST", url, json=payload, **kwargs).json()


def get_text(url: str, **kwargs) -> str:
    return request("GET", url, **kwargs).text
