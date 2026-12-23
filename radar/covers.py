"""Cover cache: download cover images and store small JPEG thumbnails under assets/covers/."""
from __future__ import annotations

import hashlib
import io
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

import requests
from PIL import Image

from .sources.base import DEFAULT_HEADERS

COVER_DIR = "assets/covers"
TARGET_WIDTH = 260
JPEG_QUALITY = 80


def cover_relpath(book_id: str) -> str:
    h = hashlib.sha1(book_id.encode("utf-8")).hexdigest()[:16]
    return COVER_DIR + "/" + h + ".jpg"


def _download_one(url: str, dest: Path):
    """Try to download + resize one cover. Returns (ok, reason)."""
    attempts = [({}, "plain")]
    if "kingstone.com.tw" in url:
        attempts.append(({"Referer": "https://www.kingstone.com.tw/"}, "referer"))
    last = ""
    for hdrs, tag in attempts:
        try:
            headers = dict(DEFAULT_HEADERS)
            headers["Accept"] = "image/avif,image/webp,image/apng,image/*,*/*;q=0.8"
            headers.update(hdrs)
            resp = requests.get(url, headers=headers, timeout=25)
            if resp.status_code != 200:
                last = tag + ":HTTP " + str(resp.status_code)
                continue
            if len(resp.content) < 500:
                last = tag + ":small " + str(len(resp.content)) + "B"
                continue
            try:
                img = Image.open(io.BytesIO(resp.content))
                img.load()
            except Exception as ex:
                last = tag + ":img " + type(ex).__name__
                continue
            img = img.convert("RGB")
            w, h = img.size
            if w < 60 or h < 60:
                last = tag + ":tiny %dx%d" % (w, h)
                continue
            if w > TARGET_WIDTH:
                img = img.resize((TARGET_WIDTH, max(1, round(h * TARGET_WIDTH / w))), Image.LANCZOS)
            dest.parent.mkdir(parents=True, exist_ok=True)
            img.save(dest, "JPEG", quality=JPEG_QUALITY, optimize=True)
            return True, ""
        except Exception as ex:
            last = (tag + ":" + type(ex).__name__ + ":" + str(ex)[:60])
    return False, last


def ensure_covers(store: dict, root, log=print, max_workers: int = 6) -> dict:
    """Download missing covers for books that have a cover URL. Mutates book['cover_file']."""
    root = Path(root)
    todo = []
    for b in store["books"].values():
        if not b.get("cover"):
            continue
        rel = cover_relpath(b["id"])
        fp = root / rel
        if fp.exists() and fp.stat().st_size > 0:
            b["cover_file"] = rel
            continue
        if b.get("cover_file") and not fp.exists():
            b["cover_file"] = None
        todo.append((b, fp))

    stats = {"covers_todo": len(todo), "covers_ok": 0, "covers_failed": 0}
    if not todo:
        return stats

    def _kingstone_detail_cover(book: dict):
        """Fallback: fetch the Kingstone product page and use its og:image (prodassets CDN)."""
        page_url = None
        for meta in (book.get("sources") or {}).values():
            iu = meta.get("item_url") or ""
            if "kingstone.com.tw/basic/" in iu:
                page_url = iu
                break
        if not page_url and "kingstone.com.tw/basic/" in (book.get("url") or ""):
            page_url = book.get("url")
        if not page_url:
            return None
        try:
            headers = dict(DEFAULT_HEADERS)
            headers["Accept"] = "text/html,application/xhtml+xml,*/*;q=0.8"
            resp = requests.get(page_url, headers=headers, timeout=25)
            if resp.status_code != 200:
                return None
            m = re.search(r'<meta[^>]+property="og:image"[^>]+content="(https://[^"]+)"', resp.text)
            if not m:
                m = re.search(r'(https://assets\.kingstone\.com\.tw/prodassets/[0-9a-zA-Z_]+\.jpg)', resp.text)
            if not m:
                return None
            url = m.group(1) if m.groups() else m.group(0)
            if "noimg" in url or "restricted" in url:
                return None
            return url
        except Exception:
            return None

    fail_detail = []
    failed_books = []
    with ThreadPoolExecutor(max_workers=max_workers) as ex:
        futs = {}
        for b, fp in todo:
            futs[ex.submit(_download_one, b["cover"], fp)] = (b, cover_relpath(b["id"]))
        for fut in as_completed(futs):
            b, rel = futs[fut]
            try:
                ok, reason = fut.result()
            except Exception as ex:
                ok, reason = False, type(ex).__name__
            if ok:
                b["cover_file"] = rel
                stats["covers_ok"] += 1
            else:
                stats["covers_failed"] += 1
                failed_books.append((b, root / rel))
                if len(fail_detail) < 8:
                    fail_detail.append(b["id"][:40] + " => " + str(reason)[:120])

    # fallback for Kingstone /book/images/product/ 403s: take og:image from the product page
    fallback_ok = 0
    for b, fp in failed_books:
        if "kingstone.com.tw" not in (b.get("cover") or ""):
            continue
        new_url = _kingstone_detail_cover(b)
        if not new_url or new_url == b.get("cover"):
            continue
        ok, reason = _download_one(new_url, fp)
        if ok:
            b["cover"] = new_url
            b["cover_file"] = cover_relpath(b["id"])
            fallback_ok += 1
        else:
            if len(fail_detail) < 12:
                fail_detail.append("detail " + b["id"][:30] + " => " + str(reason)[:100])
    if fallback_ok:
        stats["covers_detail_fallback_ok"] = fallback_ok
        stats["covers_ok"] += fallback_ok
        stats["covers_failed"] = max(0, stats["covers_failed"] - fallback_ok)
    if fail_detail and stats["covers_failed"] > 0:
        stats["covers_fail_detail"] = fail_detail
    log("covers: todo=%d ok=%d failed=%d fallback=%d" % (stats["covers_todo"], stats["covers_ok"], stats["covers_failed"], fallback_ok))
    return stats
