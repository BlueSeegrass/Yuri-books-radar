"""JSON state store + merge/event detection."""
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
        data.setdefault("meta", {})
        return data
    return {"schema_version": SCHEMA_VERSION, "updated_at": None, "books": {}, "runs": [], "meta": {}}


def save_store(path, store: dict) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    store["updated_at"] = iso_now()
    path.write_text(json.dumps(store, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def merge_items(store: dict, items: list, cfg: dict, is_baseline: bool = False):
    """Merge freshly fetched items into the store.

    Returns (event_refs, created_count, updated_count). event_refs is a list of
    (book_id, event_index) for events created in this call.
    """
    watch = cfg.get("watch") or {}
    now = iso_now()
    books = store["books"]
    created_this_run = set()
    updated_this_run = set()
    event_refs = []

    def _add_event(book, kind, from_v, to_v):
        reasons = rules.match_watch(book, watch)
        lvl = rules.event_level(book, reasons, baseline=is_baseline)
        ev = {"at": now, "kind": kind, "from": from_v, "to": to_v, "level": lvl, "notified_at": None}
        book["events"].append(ev)
        event_refs.append((book["id"], len(book["events"]) - 1))
        return ev

    def _refresh_new_event(book):
        if book["id"] not in created_this_run:
            return
        ev = book["events"][-1]
        reasons = rules.match_watch(book, watch)
        ev["level"] = rules.event_level(book, reasons, baseline=is_baseline)
        ev["to"] = book.get("status")

    for raw in items:
        src = raw["source"]
        rd = raw.get("release_date")
        rd_iso = rd.isoformat() if hasattr(rd, "isoformat") else rd
        base_title = raw["title"]
        vol = raw.get("volume")
        edition = raw.get("edition")
        bid = make_book_id(raw["region"], base_title, vol, edition)
        book = books.get(bid)
        src_meta = {
            "url": raw.get("source_url") or raw.get("url"),
            "item_url": raw.get("url"),
            "status_raw": raw.get("status_raw"),
            "last_seen": now,
        }
        if book is None:
            book = {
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
                "events": [],
            }
            books[bid] = book
            created_this_run.add(bid)
            _add_event(book, "new", None, book["status"])
            continue

        changed = False
        for key in ("author", "publisher", "imprint", "isbn", "note", "list_price", "url", "lang"):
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
        status_evt = False
        if rules.STATUS_RANK.get(new_status, 0) > rules.STATUS_RANK.get(old_status, 0):
            book["status"] = new_status
            status_evt = True
            changed = True

        old_date = book.get("release_date")
        date_evt = None
        if rd_iso and rd_iso != old_date:
            date_evt = (old_date, rd_iso)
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
            updated_this_run.add(bid)

        if book["id"] in created_this_run:
            _refresh_new_event(book)
            continue

        if status_evt:
            _add_event(book, "status", old_status, book["status"])
        if date_evt:
            kind = "date_changed" if date_evt[0] else "date"
            _add_event(book, kind, date_evt[0], date_evt[1])

    return event_refs, len(created_this_run), len(updated_this_run)


def pending_events(store: dict, level: str):
    out = []
    for bid, book in store["books"].items():
        for idx, ev in enumerate(book.get("events") or []):
            if ev.get("level") == level and not ev.get("notified_at"):
                out.append((bid, idx))
    return out


def mark_notified(store: dict, refs, at=None):
    at = at or iso_now()
    for bid, idx in refs:
        store["books"][bid]["events"][idx]["notified_at"] = at
