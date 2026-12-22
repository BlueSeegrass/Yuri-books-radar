"""JSON state store: merge scraped books, detect new/changed entries."""
from __future__ import annotations

import json
from pathlib import Path

from . import rules
from .util import display_name, iso_now, make_book_id

SCHEMA_VERSION = 1
MAX_RUNS = 30


def load_store(path) -> dict:
    path = Path(path)
    if path.exists():
        data = json.loads(path.read_text(encoding="utf-8"))
        data.setdefault("schema_version", SCHEMA_VERSION)
        data.setdefault("books", {})
        data.setdefault("runs", [])
        return data
    return {"schema_version": SCHEMA_VERSION, "updated_at": None, "books": {}, "runs": []}


def save_store(path, store: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    store["updated_at"] = iso_now()
    path.write_text(json.dumps(store, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def merge_items(store: dict, items: list):
    """Merge freshly scraped items into the store. Returns (new_count, updated_count)."""
    now = iso_now()
    books = store["books"]
    created, updated = set(), set()

    for raw in items:
        src = raw["source"]
        rd = raw.get("release_date")
        rd_iso = rd.isoformat() if hasattr(rd, "isoformat") else rd
        base_title, vol, edition = raw["title"], raw.get("volume"), raw.get("edition")
        bid = make_book_id(raw["region"], base_title, vol, edition)
        src_meta = {
            "url": raw.get("source_url") or raw.get("url"),
            "item_url": raw.get("url"),
            "status_raw": raw.get("status_raw"),
            "last_seen": now,
        }
        book = books.get(bid)
        if book is None:
            books[bid] = {
                "id": bid,
                "region": raw["region"],
                "lang": raw.get("lang"),
                "title": base_title,
                "volume": vol,
                "edition": edition,
                "display_name": display_name({"title": base_title, "volume": vol, "edition": edition}),
                "author": raw.get("author"),
                "publisher": raw.get("publisher"),
                "imprint": raw.get("imprint"),
                "isbn": raw.get("isbn"),
                "cover": raw.get("cover"),
                "price": raw.get("price"),
                "cover_file": None,
                "release_date": rd_iso,
                "date_provisional": bool(raw.get("date_provisional")),
                "status": raw.get("status") or "announced",
                "status_raw": raw.get("status_raw"),
                "tags": list(raw.get("tags") or []),
                "yuri_reason": list(raw.get("yuri_reason") or []),
                "note": raw.get("note"),
                "list_price": raw.get("list_price"),
                "url": raw.get("url"),
                "first_seen": now,
                "last_seen": now,
                "updated_at": now,
                "sources": {src: {"first_seen": now, **src_meta}},
                "events": [{"at": now, "kind": "new", "from": None, "to": raw.get("status") or "announced"}],
            }
            created.add(bid)
            continue

        changed = False
        if raw.get("cover") and not book.get("cover_file") and raw.get("cover") != book.get("cover"):
            book["cover"] = raw["cover"]
            changed = True
        if raw.get("price") and raw.get("price") != book.get("price"):
            book["price"] = raw["price"]
            changed = True
        for key in ("author", "publisher", "imprint", "isbn", "note", "list_price", "price", "cover", "url", "lang"):
            val = raw.get(key)
            if val and not book.get(key):
                book[key] = val
                changed = True
        for r in raw.get("yuri_reason") or []:
            if r not in book["yuri_reason"]:
                book["yuri_reason"].append(r)
        for t in raw.get("tags") or []:
            if t not in book["tags"]:
                book["tags"].append(t)

        old_status = book.get("status")
        new_status = raw.get("status") or old_status
        if rules.STATUS_RANK.get(new_status, 0) > rules.STATUS_RANK.get(old_status, 0):
            book["status"] = new_status
            book["events"].append({"at": now, "kind": "status", "from": old_status, "to": new_status})
            changed = True

        old_date = book.get("release_date")
        if rd_iso and rd_iso != old_date:
            book["events"].append({"at": now, "kind": "date_changed" if old_date else "date", "from": old_date, "to": rd_iso})
            book["release_date"] = rd_iso
            book["date_provisional"] = bool(raw.get("date_provisional"))
            changed = True
        elif rd_iso and rd_iso == old_date and raw.get("date_provisional"):
            book["date_provisional"] = True

        prev_src = book["sources"].get(src, {})
        book["sources"][src] = {"first_seen": prev_src.get("first_seen", now), **src_meta}
        book["last_seen"] = now
        if raw.get("status_raw"):
            book["status_raw"] = raw["status_raw"]
        if changed:
            book["updated_at"] = now
            updated.add(bid)

    return len(created), len(updated)
