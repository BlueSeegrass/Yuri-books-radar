"""Cover cache: download cover images and store small JPEG thumbnails under assets/covers/."""
from __future__ import annotations

import hashlib
import io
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

    fail_detail = []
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
                if len(fail_detail) < 8:
                    fail_detail.append(b["id"][:40] + " => " + str(reason)[:120])
    if fail_detail:
        stats["covers_fail_detail"] = fail_detail
    log("covers: todo=%d ok=%d failed=%d" % (stats["covers_todo"], stats["covers_ok"], stats["covers_failed"]))
    return stats
