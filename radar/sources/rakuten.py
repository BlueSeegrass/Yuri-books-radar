"""楽天ブックス：百合姫コミックス 予約受付中（発売日つき）。"""
from __future__ import annotations

import re
from datetime import date
from urllib.parse import quote

from bs4 import BeautifulSoup

from ..util import extract_edition, extract_volume, today_cst
from .base import http_get

SOURCE = "rakuten_yurihime"
SEARCH_URL = "https://books.rakuten.co.jp/search?sitem={kw}&e=4"


def _parse_item(it, today):
    t = it.select_one("span.rbcomp__item-list__item__title")
    if not t:
        return None
    raw_title = " ".join(t.get_text(" ", strip=True).split())
    if "電子書籍" in raw_title or "単話" in raw_title or "【単話】" in raw_title:
        return None
    imprint = None
    m = re.search(r"[（(]([^（）()]*(?:コミックス|文庫|ノベルズ|百合姫)[^（）()]*)[）)]\s*$", raw_title)
    cleaned = raw_title
    if m:
        imprint = m.group(1).strip()
        cleaned = raw_title[: m.start()].strip()
    cover = None
    img_el = it.select_one(".rbcomp__item-list__item__image img")
    if img_el:
        src = (img_el.get("src") or "").strip()
        if src.startswith("//"):
            src = "https:" + src
        if src.startswith("http") and "noimage" not in src:
            cover = re.sub(r"downsize=\d+:\*", "downsize=400:*", src)
    price = None
    pr_el = it.select_one(".rbcomp__price")
    if pr_el:
        pm = re.search(r"([\d,]+)\s*円", pr_el.get_text(" ", strip=True))
        if pm:
            price = "¥" + pm.group(1).replace(",", "")
    clean, edition = extract_edition(cleaned)
    base, vol = extract_volume(clean)
    author_el = it.select_one(".rbcomp__item-list__item__author")
    author = " ".join(author_el.get_text(" ", strip=True).split()) if author_el else None
    isbn = None
    isbn_el = it.select_one(".rbcomp__item-list__item__isbn")
    if isbn_el:
        mm = re.search(r"\d{13}", isbn_el.get_text())
        isbn = mm.group(0) if mm else None
    release, provisional, publisher, kind = None, False, None, None
    for st in it.select(".rbcomp__item-list__item__subtext"):
        txt = " ".join(st.get_text(" ", strip=True).split())
        if "発売" not in txt:
            continue
        mm = re.search(r"(\d{4})年\s*(\d{1,2})月\s*(\d{1,2})日", txt)
        if mm:
            try:
                release = date(int(mm.group(1)), int(mm.group(2)), int(mm.group(3)))
            except ValueError:
                release = None
        if "頃" in txt:
            provisional = True
        parts = [p.strip() for p in txt.split("／")]
        tail = parts[1:]
        if len(tail) >= 2 and any(k in tail[0] for k in ("漫画", "コミック", "文庫", "BL", "TL", "ノベル")):
            kind, publisher = tail[0], tail[1]
        elif len(tail) >= 1:
            publisher = tail[0]
            kind = tail[1] if len(tail) > 1 else None
        break
    stock_el = it.select_one(".rbcomp__item-list__item__stock")
    stock = stock_el.get_text(" ", strip=True) if stock_el else ""
    if "予約" in stock:
        status = "preorder"
    elif release and release <= today:
        status = "on_sale"
    elif release:
        status = "scheduled"
    else:
        status = "preorder"
    link = it.select_one("h3 a")
    url = link.get("href") if link else None
    if url and url.startswith("/"):
        url = "https://books.rakuten.co.jp" + url
    return {
        "region": "jp",
        "lang": "ja",
        "source": SOURCE,
        "source_url": None,
        "url": url,
        "title": base,
        "display_title": raw_title,
        "volume": vol,
        "edition": edition,
        "author": author,
        "publisher": publisher or "一迅社",
        "imprint": imprint,
        "isbn": isbn,
        "cover": cover,
        "price": price,
        "release_date": release,
        "date_provisional": provisional,
        "status": status,
        "status_raw": stock or None,
        "tags": ["yuri"],
        "yuri_reason": ["楽天ブックス：百合姫コミックス"],
        "note": None,
        "list_price": None,
    }


def parse_search(html: str, page_url: str, today=None):
    today = today or today_cst()
    soup = BeautifulSoup(html, "html.parser")
    items, skipped = [], 0
    for it in soup.select("div.rbcomp__item-list__item"):
        got = _parse_item(it, today)
        if got is None:
            skipped += 1
            continue
        got["source_url"] = page_url
        items.append(got)
    return items, {"cards": len(items) + skipped, "skipped_digital": skipped}


def fetch(cfg, session, log=print):
    keyword = cfg.get("keyword", "百合姫コミックス")
    url = SEARCH_URL.format(kw=quote(keyword))
    html = http_get(session, url)
    items, stats = parse_search(html, url)
    log(f"keyword={keyword} items={len(items)} skipped_digital={stats['skipped_digital']}")
    return items, stats
