"""一迅社「コミック百合姫」官网：百合姫コミックス 每月新刊告知。"""
from __future__ import annotations

import re
from datetime import timedelta

from bs4 import BeautifulSoup

from ..util import ascii_digits, parse_iso_date, today_cst
from .base import http_get

SOURCE = "yurihime_news"
NEWS_URL = "https://www.ichijinsha.co.jp/yurihime/news/"

_ENTRY_RE = re.compile(
    r"●\s*(?P<kind>[^\s●]+)\s+(?P<lead>.*?)発売\s+"
    r"『(?P<title>[^』]+)』\s*(?P<vol>[0-9①-⑳]*)\s*"
    r"[（(](?P<author>[^）)]+)[）)]"
)
_DATE_RE = re.compile(r"(\d{1,2})月\s*(\d{1,2})日")


_COVER_IMG_RE = re.compile(r'『(?P<title>[^』]+)』.{0,260}?<img[^>]+src="(?P<src>[^"]+)"', re.S)


def extract_covers(body_html: str) -> dict:
    """Map title -> cover image URL from the raw article HTML (first image after each 『title』)."""
    covers = {}
    for m in _COVER_IMG_RE.finditer(body_html or ""):
        title = m.group("title").strip()
        src = m.group("src").strip()
        if src.startswith("/"):
            src = "https://www.ichijinsha.co.jp" + src
        if src.startswith("http") and title not in covers:
            covers[title] = src
    return covers


def parse_monthly_post(content_text: str, post_date, today, covers=None):
    """Parse one '百合姫コミックスN月刊のお知らせ' body into item dicts."""
    covers = covers or {}
    text = re.sub(r"\s+", " ", content_text)
    items = []
    for m in _ENTRY_RE.finditer(text):
        dm = _DATE_RE.search(m.group("lead"))
        if not dm:
            continue
        month, day = int(dm.group(1)), int(dm.group(2))
        year = post_date.year + (1 if month < post_date.month else 0)
        try:
            release = post_date.replace(year=year, month=month, day=day)
        except ValueError:
            continue
        pm = re.search(r"定価[：:]\s*([\d,]+)円", m.group("lead"))
        price = ("¥" + pm.group(1).replace(",", "")) if pm else None
        vol_raw = ascii_digits(m.group("vol")).strip()
        vol = str(int(vol_raw)) if vol_raw.isdigit() else (vol_raw or None)
        kind = m.group("kind").strip()
        title = m.group("title").strip()
        author = m.group("author").strip()
        if author.startswith("著"):
            author = author.lstrip("著：: ").strip()
        items.append({
            "region": "jp",
            "lang": "ja",
            "source": SOURCE,
            "source_url": NEWS_URL,
            "url": None,
            "title": title,
            "display_title": title,
            "volume": vol,
            "edition": None,
            "author": author,
            "publisher": "一迅社",
            "imprint": "百合姫コミックス" if kind.lower() == "yhc" else kind,
            "isbn": None,
            "cover": covers.get(title),
            "price": price,
            "release_date": release,
            "date_provisional": False,
            "status": "scheduled" if release >= today else "on_sale",
            "status_raw": re.sub(r"\s+", " ", m.group("lead")).strip(),
            "tags": ["yuri"],
            "yuri_reason": ["一迅社 百合姫 官方新刊告知"],
            "note": f"百合姫ニュース（{kind}）",
            "list_price": None,
        })
    return items


def parse_news(html: str, today=None, max_age_days: int = 150):
    today = today or today_cst()
    soup = BeautifulSoup(html, "html.parser")
    items, stats = [], {"articles": 0, "monthly_posts": 0, "matched": 0}
    for art in soup.select("article.c-entry"):
        stats["articles"] += 1
        h1 = art.select_one(".c-entry__title")
        meta = art.select_one(".c-entry__meta")
        if not h1 or not meta:
            continue
        title = h1.get_text(strip=True)
        post_date = parse_iso_date(meta.get_text(strip=True))
        if not post_date:
            continue
        if post_date < today - timedelta(days=max_age_days):
            continue
        if "百合姫コミックス" not in title or "お知らせ" not in title:
            continue
        body = art.select_one(".c-entry__content")
        if not body:
            continue
        stats["monthly_posts"] += 1
        art_id = art.get("id") or ""
        got = parse_monthly_post(body.get_text(" "), post_date, today, covers=extract_covers(str(body)))
        for it in got:
            it["url"] = f"{NEWS_URL}#{art_id}" if art_id else NEWS_URL
            it["note"] = f"{it['note']} / {title}（{post_date.isoformat()}）"
        stats["matched"] += len(got)
        items.extend(got)
    return items, stats


def fetch(cfg, session, log=print):
    html = http_get(session, NEWS_URL)
    items, stats = parse_news(html, max_age_days=int(cfg.get("max_age_days", 150)))
    log(f"articles={stats['articles']} monthly={stats['monthly_posts']} items={len(items)}")
    return items, stats
