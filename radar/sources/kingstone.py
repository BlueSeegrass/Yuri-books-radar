"""金石堂網路書店：中文書 > 漫畫 > GL /百合（出版日期新到舊）。"""
from __future__ import annotations

import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from ..util import extract_edition, extract_volume, is_month_end, parse_iso_date, today_cst
from .base import http_get

SOURCE = "kingstone_gl"
START_URL = "https://www.kingstone.com.tw/book/pb/?dis=list&sort=pu_desc"
CARD_LINK = "https://www.kingstone.com.tw/basic/{prodno}/"


def parse_cards(html: str, page_url: str, today=None):
    today = today or today_cst()
    soup = BeautifulSoup(html, "html.parser")
    items = []
    for card in soup.select("div.mod_prod_card"):
        prodno = card.get("data-prodno")
        if not prodno:
            continue
        pubdate_el = card.select_one(".pubdate")
        if not pubdate_el:
            continue
        d = parse_iso_date(pubdate_el.get_text(" ", strip=True))
        if not d:
            continue
        name_el = card.select_one(".pdnamebox a") or card.select_one(".pdnamebox")
        raw_title = " ".join(name_el.get_text(" ", strip=True).split()) if name_el else ""
        if not raw_title:
            continue
        author_el = card.select_one(".author a")
        pub_el = card.select_one(".publish a")
        cover_el = card.select_one(".coverbox img")
        cover = None
        if cover_el:
            src = (cover_el.get("src") or "").strip()
            onerr = cover_el.get("onerror") or ""
            mm = re.search(r"https://assets\.kingstone\.com\.tw/prodassets/[0-9a-f]+m?\.jpg", onerr)
            if mm:
                src = mm.group(0)  # prodassets CDN URL works better than /book/images/product/
            if src.startswith("//"):
                src = "https:" + src
            if src.startswith("http") and "noimg" not in src:
                cover = src
        price = None
        price_el = card.select_one(".priceset")
        if price_el:
            ptext = price_el.get_text(" ", strip=True)
            mm = re.search(r"特價\s*([\d,]+)\s*元", ptext) or re.search(r"定價\s*([\d,]+)\s*元", ptext) or re.search(r"([\d,]+)\s*元", ptext)
            if mm:
                price = "NT$" + mm.group(1).replace(",", "")
        clean, edition = extract_edition(raw_title)
        base, vol = extract_volume(clean)
        items.append({
            "region": "tw",
            "lang": "zh-Hant",
            "source": SOURCE,
            "source_url": page_url,
            "url": CARD_LINK.format(prodno=prodno),
            "title": base,
            "display_title": raw_title,
            "volume": vol,
            "edition": edition,
            "author": author_el.get_text(strip=True) if author_el else None,
            "publisher": pub_el.get_text(strip=True) if pub_el else None,
            "imprint": None,
            "isbn": None,
            "cover": cover,
            "price": price,
            "release_date": d,
            "date_provisional": is_month_end(d),
            "status": "scheduled" if d > today else "on_sale",
            "status_raw": pubdate_el.get_text(" ", strip=True),
            "tags": ["yuri"],
            "yuri_reason": ["金石堂 GL /百合 分類"],
            "note": None,
            "list_price": None,
        })
    nxt = soup.select_one("li.pageNext a")
    next_url = urljoin(page_url, nxt.get("href")) if nxt and nxt.get("href") else None
    return items, next_url


def fetch(cfg, session, log=print):
    max_pages = int(cfg.get("max_pages", 3))
    url, visited, all_items, seen = START_URL, set(), [], set()
    pages = 0
    while url and pages < max_pages and url not in visited:
        visited.add(url)
        html = http_get(session, url)
        got, next_url = parse_cards(html, url)
        fresh = 0
        for it in got:
            if it["url"] in seen:
                continue
            seen.add(it["url"])
            all_items.append(it)
            fresh += 1
        pages += 1
        log(f"page {pages}: cards={len(got)} fresh={fresh} next={'yes' if next_url else 'no'}")
        url = next_url
    return all_items, {"pages": pages}
