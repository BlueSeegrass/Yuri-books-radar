"""Watch matching + notification level decisions."""
from __future__ import annotations

from .util import norm_key

STATUS_LABELS = {
    "announced": "预告（未定档）",
    "scheduled": "已定档",
    "preorder": "预购中",
    "on_sale": "已发售",
}
STATUS_RANK = {"announced": 1, "scheduled": 2, "preorder": 3, "on_sale": 4}
REGION_LABELS = {"tw": "台版", "jp": "日版"}


def match_watch(book: dict, watch: dict):
    """Return a list of match reasons (empty -> not watched)."""
    reasons = []
    tags = set(book.get("tags") or [])
    for t in watch.get("tags") or []:
        if t in tags:
            reasons.append(f"tag:{t}")
    for name in watch.get("authors") or []:
        if name and norm_key(name) in norm_key(book.get("author") or ""):
            reasons.append(f"author:{name}")
    for name in watch.get("publishers") or []:
        hay = norm_key((book.get("publisher") or "") + " " + (book.get("imprint") or ""))
        if name and norm_key(name) in hay:
            reasons.append(f"publisher:{name}")
    for name in watch.get("series") or []:
        if name and norm_key(name) in norm_key(book.get("title") or ""):
            reasons.append(f"series:{name}")
    return reasons


def event_level(book: dict, reasons, baseline: bool = False) -> str:
    """'instant' (mail right away) or 'digest' (wait for the daily digest)."""
    if baseline:
        return "digest"
    if any(r.split(":", 1)[0] in ("author", "publisher", "series") for r in reasons):
        return "instant"
    if "tag:yuri" in reasons:
        if book.get("status") == "preorder":
            return "instant"
        if book.get("status") == "scheduled" and not book.get("date_provisional"):
            return "instant"
    return "digest"
