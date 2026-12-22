"""東立出版社：預定出書表（只取 百合姬 系列 / 百合相关）。"""
from __future__ import annotations

import re

from bs4 import BeautifulSoup

from ..util import extract_edition, extract_volume
from .base import http_get

SOURCE = "tongli_yotei"
URL = "https://www.tongli.com.tw/Search1.aspx?Page=1"


def parse_yotei(html: str, url: str = URL):
    soup = BeautifulSoup(html, "html.parser")
    full_text = soup.get_text(" ", strip=True)
    m = re.search(r"(\d{1,2}\s*[~～-]\s*\d{1,2}\s*月東立預定出書表)", full_text)
    note = m.group(1).replace(" ", "") if m else None
    items, total = [], 0
    for tr in soup.find_all("tr"):
        tds = tr.find_all("td")
        if not tds:
            continue
        row = {td.get("data-th"): td.get_text(" ", strip=True) for td in tds if td.get("data-th")}
        raw_title = (row.get("書名／集數") or "").strip()
        if not raw_title:
            continue
        total += 1
        series = (row.get("系列") or "").strip()
        if "百合" not in series and "百合" not in raw_title:
            continue
        clean, edition = extract_edition(raw_title)
        base, vol = extract_volume(clean)
        price = (row.get("定價") or "").strip()
        items.append({
            "region": "tw",
            "lang": "zh-Hant",
            "source": SOURCE,
            "source_url": url,
            "url": url,
            "title": base,
            "display_title": raw_title,
            "volume": vol,
            "edition": edition,
            "author": (row.get("作者") or "").strip() or None,
            "publisher": "東立",
            "imprint": series or None,
            "isbn": None,
            "cover": None,
            "price": ("NT$" + price) if price else None,
            "release_date": None,
            "date_provisional": False,
            "status": "announced",
            "status_raw": "東立預定出書表（未標出版日）",
            "tags": ["yuri"],
            "yuri_reason": [f"東立系列：{series or '未標示'}"],
            "note": note,
            "list_price": ("NT$" + price) if price else None,
        })
    return items, {"rows": total}


def fetch(cfg, session, log=print):
    html = http_get(session, URL)
    items, stats = parse_yotei(html, URL)
    log(f"yotei rows={stats['rows']} yuri={len(items)}")
    return items, stats
