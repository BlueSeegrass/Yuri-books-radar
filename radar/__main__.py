"""CLI entry: python -m radar run | status"""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from . import covers, rules, store as store_mod
from .sources import fetch_all
from .util import iso_now, now_cst

ROOT = Path(__file__).resolve().parent.parent


def run(args) -> int:
    base = ROOT if args.root is None else Path(args.root)
    cfg = json.loads((base / args.config).read_text(encoding="utf-8"))
    data_path = base / args.data
    store = store_mod.load_store(data_path)
    now = now_cst()
    print(f"[radar] {now.isoformat(timespec='seconds')} books_before={len(store['books'])}")

    items, errors, stats = fetch_all(cfg, log=print)
    for e in errors:
        print(f"[radar] source error: {e['source']}: {e['error']}")
    if not items:
        print("[radar] no items fetched - aborting without touching books")
        store["runs"].append({"at": iso_now(), "stats": stats, "errors": errors})
        store["runs"] = store["runs"][-store_mod.MAX_RUNS:]
        store_mod.save_store(data_path, store)
        return 1

    n_new, n_upd = store_mod.merge_items(store, items)
    cover_stats = covers.ensure_covers(store, base, log=print)
    store["runs"].append({"at": iso_now(), "stats": stats, "errors": errors, "new": n_new, "updated": n_upd, **cover_stats})
    store["runs"] = store["runs"][-store_mod.MAX_RUNS:]
    store_mod.save_store(data_path, store)
    print(f"[radar] done. items={len(items)} new={n_new} updated={n_upd} books={len(store['books'])} errors={len(errors)}")
    return 0


def show_status(args) -> int:
    base = ROOT if args.root is None else Path(args.root)
    store = store_mod.load_store(base / args.data)
    books = store["books"]
    c = Counter(f"{b.get('region')}/{b.get('status')}" for b in books.values())
    upcoming = sorted(
        (b for b in books.values() if b.get("status") in ("scheduled", "preorder")),
        key=lambda b: (b.get("release_date") or "9999", b.get("title") or ""),
    )
    last = (store.get("runs") or [None])[-1]
    print(json.dumps({
        "books": len(books),
        "by_region_status": dict(c),
        "updated_at": store.get("updated_at"),
        "last_run": {k: last.get(k) for k in ("at", "new", "updated", "errors")} if last else None,
        "upcoming": [
            f"{b.get('release_date') or '未定'} [{rules.REGION_LABELS.get(b.get('region'), b.get('region'))}] "
            f"{b.get('title')} {b.get('volume') or ''} {b.get('edition') or ''} ({rules.STATUS_LABELS.get(b.get('status'), b.get('status'))})"
            for b in upcoming[:25]
        ],
    }, ensure_ascii=False, indent=2))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="radar", description="百合新刊雷达：台版/日版百合新书抓取")
    ap.add_argument("action", nargs="?", default="run", choices=["run", "status"])
    ap.add_argument("--root", default=None)
    ap.add_argument("--config", default="config.json")
    ap.add_argument("--data", default="data/books.json")
    args = ap.parse_args(argv)
    return show_status(args) if args.action == "status" else run(args)


if __name__ == "__main__":
    sys.exit(main())
