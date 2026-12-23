"""Shared helpers for 百合新刊雷达."""
from __future__ import annotations

import re
from datetime import date, datetime, timedelta, timezone

CST = timezone(timedelta(hours=8))

_FW_TRANS = str.maketrans("０１２３４５６７８９（）．", "0123456789().")
_CIRCLED = {chr(0x2460 + i): str(i + 1) for i in range(20)}


def now_cst() -> datetime:
    return datetime.now(CST)


def today_cst() -> date:
    return now_cst().date()


def iso_now() -> str:
    return now_cst().isoformat(timespec="seconds")


def ascii_digits(s: str) -> str:
    """Convert full-width digits/parens and circled numbers to ASCII."""
    if not s:
        return ""
    s = s.translate(_FW_TRANS)
    return "".join(_CIRCLED.get(ch, ch) for ch in s)


def norm_key(s: str) -> str:
    if not s:
        return ""
    s = ascii_digits(s).lower()
    s = re.sub(r"\s+", "", s)
    return s


_EDITION_PAREN_RE = re.compile(r"[（(]\s*([^（）()]{0,12}(?:版|限定|特典|附錄)[^（）()]{0,12})\s*[）)]")
_EDITION_BRACKET_RE = re.compile(r"【\s*([^】]{0,18}(?:首刷|特典|限定|附錄|版)[^】]{0,12})\s*】")
_EDITION_WORDS_RE = re.compile(
    r"(首刷限定版|首刷附錄版|首刷书盒版|首刷書盒版|特裝版|特装版|特典版|愛藏版|爱藏版|新裝版|新装版|典藏版|完全版|限定版)"
)


def extract_edition(title: str):
    """Split an edition marker out of a title. Returns (title_without_edition, edition|None)."""
    edition = None

    def _take(m):
        nonlocal edition
        if edition is None:
            edition = re.sub(r"\s+", " ", m.group(1)).strip()
        return " "

    t = _EDITION_BRACKET_RE.sub(_take, title or "")
    t = _EDITION_PAREN_RE.sub(_take, t)
    if edition is None:
        m = _EDITION_WORDS_RE.search(t)
        if m:
            edition = m.group(1)
            t = t.replace(edition, " ")
    t = re.sub(r"[（(]\s*[）)]", " ", t)
    return re.sub(r"\s+", " ", t).strip(), edition


def extract_volume(title: str):
    """Extract a trailing volume marker. Returns (base_title, volume|None)."""
    t = re.sub(r"\s+", " ", ascii_digits(title or "")).strip()
    t = re.sub(r"[【\[]\s*[】\]]", " ", t)
    t = re.sub(r"\s+", " ", t).strip()
    patterns = [
        r"[-—]?\s*(\d{1,3})\s*完$",
        r"(\d{1,3})\s*[（(]\s*完\s*[）)]$",
        r"[（(]\s*(\d{1,3})\s*[）)]\s*完$",
        r"[（(]\s*(\d{1,3})\s*[）)]\s*(?:END|End|end)$",
        r"[（(]\s*(\d{1,3})\s*[）)]\s*(?:漫畫|漫画|小說|小说)$",
        r"[（(]\s*(全|上|中|下)\s*[）)]$",
        r"[（(]\s*(?:第\s*)?(\d{1,3})\s*(?:集|巻|卷)\s*[）)]$",
        r"(?:第\s*)?(\d{1,3})\s*(?:集|巻|卷)$",
        r"[（(]\s*(\d{1,3})\s*[）)]$",
        r"\s(\d{1,3})$",
        r"(\d{1,3})$",
        r"\s*(全|上|中|下)$",
    ]
    for pat in patterns:
        m = re.search(pat, t)
        if not m:
            continue
        vol = m.group(1)
        base = t[: m.start()].strip(" 　-—・,，、")
        if not base:
            continue
        if vol.isdigit():
            vol = str(int(vol))
        return base, vol
    return t, None


def parse_iso_date(s: str):
    """Parse strings like 2027/01/31, 2027-01-31 or 2027年1月31日 into a date."""
    if not s:
        return None
    m = re.search(r"(\d{4})\s*[-/.年]\s*(\d{1,2})\s*[-/.月]\s*(\d{1,2})", s)
    if not m:
        return None
    try:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    except ValueError:
        return None


def is_month_end(d: date) -> bool:
    return (d + timedelta(days=1)).day == 1


def make_book_id(region: str, base_title: str, volume=None, edition=None) -> str:
    parts = [region, norm_key(base_title), (volume or "").lower()]
    if edition:
        parts.append(norm_key(edition))
    return ":".join(parts)


def display_name(book: dict) -> str:
    name = book.get("title") or ""
    vol = book.get("volume")
    if vol:
        name = f"{name} {vol}"
    if book.get("edition"):
        name = f"{name}（{book['edition']}）"
    return name.strip()
