"""CLI entry: python -m radar run [--dry-run] [--force-digest]."""
from __future__ import annotations

import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from . import digest as digest_mod
from . import mailer, store as store_mod
from .sources import fetch_all
from .util import iso_now, now_cst

ROOT = Path(__file__).resolve().parent.parent


def _write_preview(outbox: Path, name: str, subject: str, html: str, text: str) -> Path:
    outbox.mkdir(parents=True, exist_ok=True)
    (outbox / f"{name}.html").write_text(html, encoding="utf-8")
    (outbox / f"{name}.txt").write_text(f"Subject: {subject}\n\n{text}", encoding="utf-8")
    return outbox / f"{name}.html"


def run(args) -> int:
    base = ROOT if args.root is None else Path(args.root)
    cfg = json.loads((base / args.config).read_text(encoding="utf-8"))
    data_path = base / args.data
    store = store_mod.load_store(data_path)
    first_run = not store["books"]
    now = now_cst()
    today = now.date()
    today_iso = today.isoformat()
    print(f"[radar] {now.isoformat(timespec='seconds')} first_run={first_run}")
    print("[radar] env:", mailer.env_diagnostics())

    items, errors, stats = fetch_all(cfg, log=print)
    for e in errors:
        print(f"[radar] source error: {e['source']}: {e['error']}")
    if not items:
        print("[radar] no items fetched - aborting without touching books")
        store["runs"].append({"at": iso_now(), "stats": stats, "errors": errors})
        store["runs"] = store["runs"][-store_mod.MAX_RUNS:]
        store_mod.save_store(data_path, store)
        return 1

    refs, n_new, n_upd = store_mod.merge_items(store, items, cfg, is_baseline=first_run)
    instant_refs = store_mod.pending_events(store, "instant")
    digest_refs = store_mod.pending_events(store, "digest")
    print(f"[radar] merged items={len(items)} new={n_new} updated={n_upd} events={len(refs)} "
          f"pending_instant={len(instant_refs)} pending_digest={len(digest_refs)}")

    outbox = base / args.outbox
    sent, previews = [], []

    def _deliver(kind: str, subject: str, html: str, text: str) -> bool:
        if args.dry_run:
            p = _write_preview(outbox, kind, subject, html, text)
            previews.append(str(p))
            print(f"[radar] DRY-RUN preview -> {p} | {subject}")
            return True
        if not mailer.smtp_configured():
            raise RuntimeError("SMTP 未配置：请设置 SMTP_HOST / SMTP_USER / SMTP_PASS / MAIL_TO")
        mailer.send_email(subject, html, text)
        sent.append(kind)
        print(f"[radar] sent {kind}: {subject}")
        return True

    if instant_refs and not first_run:
        subject, html, text = digest_mod.build_instant(store, instant_refs, cfg)
        if _deliver("instant", subject, html, text):
            store_mod.mark_notified(store, instant_refs)

    should_digest = False
    if first_run and digest_refs:
        should_digest = True
    elif digest_refs:
        due = now.hour >= int(cfg.get("digest_hour", 21))
        already = store["meta"].get("last_digest_date") == today_iso
        if args.force_digest or (due and not already):
            should_digest = True
    if should_digest:
        subject, html, text = digest_mod.build_digest(
            store, digest_refs, cfg, today, first_run=first_run, errors=errors,
            calendar_days=(45 if first_run else 14),
        )
        if _deliver("digest", subject, html, text):
            store_mod.mark_notified(store, digest_refs)
            store["meta"]["last_digest_date"] = today_iso

    store["runs"].append({
        "at": iso_now(), "stats": stats, "errors": errors, "new": n_new, "updated": n_upd,
        "pending_after": len(store_mod.pending_events(store, "instant")) + len(store_mod.pending_events(store, "digest")),
    })
    store["runs"] = store["runs"][-store_mod.MAX_RUNS:]
    store_mod.save_store(data_path, store)
    print(f"[radar] done. sent={sent} previews={len(previews)}")
    return 0


def send_test_email(args) -> int:
    """Send a one-off welcome/summary email using the current store (does not touch state)."""
    base = ROOT if args.root is None else Path(args.root)
    cfg = json.loads((base / args.config).read_text(encoding="utf-8"))
    store = store_mod.load_store(base / args.data)
    if not store["books"]:
        print("[radar] store is empty - run a dry-run first")
        return 1
    print("[radar] env:", mailer.env_diagnostics())
    now = now_cst()
    subject, html, text = digest_mod.build_digest(store, [], cfg, now.date(), first_run=True, calendar_days=45)
    if args.dry_run:
        p = _write_preview(base / args.outbox, "test_email", subject, html, text)
        print(f"[radar] DRY-RUN preview -> {p} | {subject}")
        return 0
    if not mailer.smtp_configured():
        raise RuntimeError("SMTP 未配置：请设置 SMTP_HOST / SMTP_USER / SMTP_PASS / MAIL_TO")
    mailer.send_email(subject, html, text)
    print(f"[radar] test email sent: {subject}")
    return 0


def show_status(args) -> int:
    base = ROOT if args.root is None else Path(args.root)
    store = store_mod.load_store(base / args.data)
    books = store["books"]
    c = Counter(f"{b.get('region')}/{b.get('status')}" for b in books.values())
    print(json.dumps({
        "books": len(books),
        "by_region_status": dict(c),
        "updated_at": store.get("updated_at"),
        "meta": store.get("meta"),
        "last_run": (store.get("runs") or [None])[-1],
    }, ensure_ascii=False, indent=2))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="radar", description="百合新刊雷达：台版/日版百合新书监控")
    ap.add_argument("action", nargs="?", default="run", choices=["run", "status", "test-email"])
    ap.add_argument("--dry-run", action="store_true", help="不发信，把邮件预览写到 outbox/ 并更新状态")
    ap.add_argument("--force-digest", action="store_true", help="不等到 21 点，立即生成日报")
    ap.add_argument("--root", default=None)
    ap.add_argument("--config", default="config.json")
    ap.add_argument("--data", default="data/books.json")
    ap.add_argument("--outbox", default="outbox")
    args = ap.parse_args(argv)
    try:
        if args.action == "status":
            return show_status(args)
        if args.action == "test-email":
            return send_test_email(args)
        return run(args)
    except RuntimeError as exc:
        print(f"[radar] ERROR: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
