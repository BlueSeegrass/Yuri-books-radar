"""HTTP helpers shared by source adapters."""
from __future__ import annotations

import time

import requests

DEFAULT_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/126.0.0.0 Safari/537.36"
    ),
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
    "Accept-Language": "zh-TW,zh;q=0.9,ja;q=0.8,en;q=0.6",
}


class SourceError(RuntimeError):
    pass


def make_session() -> requests.Session:
    s = requests.Session()
    s.headers.update(DEFAULT_HEADERS)
    return s


def http_get(session: requests.Session, url: str, timeout: int = 30, retries: int = 2, backoff: float = 3.0) -> str:
    last = None
    for attempt in range(retries + 1):
        try:
            resp = session.get(url, timeout=timeout)
            if resp.status_code == 200:
                if not resp.encoding:
                    resp.encoding = resp.apparent_encoding or "utf-8"
                return resp.text
            last = SourceError(f"HTTP {resp.status_code} for {url}")
        except requests.RequestException as exc:
            last = SourceError(f"{type(exc).__name__}: {exc} for {url}")
        if attempt < retries:
            time.sleep(backoff * (attempt + 1))
    raise last if last else SourceError(f"fetch failed: {url}")
