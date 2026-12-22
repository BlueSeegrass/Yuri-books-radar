"""Email builders: instant alerts + daily digest."""
from __future__ import annotations

import html
from datetime import date, timedelta

from . import rules
from .util import display_name

SITE_NAME = "百合新刊雷达"
PAGE_BG = "#f3f4f6"
CARD_BG = "#ffffff"
REGION_COLORS = {"tw": "#2563eb", "jp": "#db2777"}


def _e(v) -> str:
    return html.escape("" if v is None else str(v), quote=True)


def _date_text(book: dict) -> str:
    d = book.get("release_date")
    if not d:
        return "未定"
    return d + ("（暂定）" if book.get("date_provisional") else "")


def _card_html(book: dict, extra_lines=None) -> str:
    region = book.get("region") or ""
    region_label = rules.REGION_LABELS.get(region, region)
    color = REGION_COLORS.get(region, "#6b7280")
    status_label = rules.STATUS_LABELS.get(book.get("status"), book.get("status") or "")
    name = display_name(book)
    author = book.get("author") or "—"
    pub = book.get("publisher") or ""
    imprint = f"（{book['imprint']}）" if book.get("imprint") else ""
    url = book.get("url") or ""
    extras = ""
    for line in extra_lines or []:
        extras += (
            '<div style="font-size:12px;color:#92400e;background:#fffbeb;border:1px solid #fde68a;'
            'border-radius:6px;padding:4px 8px;margin-top:8px;">' + _e(line) + "</div>"
        )
    link = f'<a href="{_e(url)}" style="color:#2563eb;text-decoration:none;">查看来源 ›</a>' if url else ""
    return f"""
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="border-collapse:separate;margin:0 0 10px 0;border:1px solid #e5e7eb;border-radius:10px;background:{CARD_BG};">
  <tr><td style="padding:12px 14px;">
    <div style="font-size:15px;font-weight:700;color:#111827;line-height:1.5;">
      <span style="display:inline-block;font-size:11px;font-weight:600;color:#ffffff;background:{color};border-radius:4px;padding:1px 6px;margin-right:4px;vertical-align:2px;">{_e(region_label)}</span>{_e(name)}
    </div>
    <div style="font-size:13px;color:#4b5563;line-height:1.7;margin-top:6px;">
      作者：{_e(author)}　｜　出版社：{_e(pub)}{_e(imprint)}<br>
      出版日：{_e(_date_text(book))}　｜　状态：{_e(status_label)}
    </div>
    <div style="font-size:12px;color:#6b7280;margin-top:6px;">{link}</div>
    {extras}
  </td></tr>
</table>"""


def _sections_html(sections, intro=None, footer=None) -> str:
    parts = []
    if intro:
        parts.append(f'<div style="font-size:14px;color:#374151;line-height:1.8;margin:0 0 6px 0;">{_e(intro)}</div>')
    for sec in sections:
        items = sec.get("items") or []
        if not items:
            continue
        parts.append(
            f'<div style="font-size:15px;font-weight:700;color:#111827;margin:18px 0 8px 0;">{_e(sec["title"])}'
            f'<span style="font-weight:400;color:#6b7280;font-size:13px;">（{len(items)}）</span></div>'
        )
        for it in items:
            parts.append(_card_html(it["book"], it.get("extra")))
    if footer:
        parts.append(f'<div style="font-size:12px;color:#9ca3af;line-height:1.7;margin-top:14px;">{_e(footer)}</div>')
    return "".join(parts)


def _wrap_html(body_html: str, preheader: str = "") -> str:
    return f"""<!DOCTYPE html>
<html lang="zh-CN"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{SITE_NAME}</title></head>
<body style="margin:0;padding:0;background:{PAGE_BG};">
<div style="display:none;font-size:1px;color:{PAGE_BG};">{_e(preheader)}</div>
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="background:{PAGE_BG};">
<tr><td align="center" style="padding:18px 10px;">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:640px;">
<tr><td style="padding:4px 2px 12px 2px;">
  <div style="font-size:20px;font-weight:800;color:#111827;">{SITE_NAME} <span style="font-size:13px;font-weight:500;color:#6b7280;">· 台版 / 日版 百合新书提醒</span></div>
</td></tr>
<tr><td>{body_html}</td></tr>
<tr><td style="padding:10px 2px 0 2px;font-size:12px;color:#9ca3af;line-height:1.7;">
  本邮件由 GitHub Actions 自动发送。改关注范围请编辑仓库 config.json；不提供自动下单，日期以来源页面为准。
</td></tr>
</table>
</td></tr></table></body></html>"""


def _card_text(book: dict, extra=None) -> str:
    lines = [f"[{rules.REGION_LABELS.get(book.get('region'), book.get('region'))}] {display_name(book)}"]
    pub = book.get("publisher") or ""
    if book.get("imprint"):
        pub += f"（{book['imprint']}）"
    lines.append(f"  作者：{book.get('author') or '—'} ｜ 出版社：{pub}")
    lines.append(f"  出版日：{_date_text(book)} ｜ 状态：{rules.STATUS_LABELS.get(book.get('status'), book.get('status'))}")
    for l in extra or []:
        lines.append(f"  ! {l}")
    if book.get("url"):
        lines.append(f"  {book['url']}")
    return "\n".join(lines)


def _sections_text(sections, intro=None, footer=None) -> str:
    out = []
    if intro:
        out.append(intro)
        out.append("")
    for sec in sections:
        items = sec.get("items") or []
        if not items:
            continue
        out.append(f"== {sec['title']}（{len(items)}）==")
        for it in items:
            out.append(_card_text(it["book"], it.get("extra")))
        out.append("")
    if footer:
        out.append(footer)
    return "\n".join(out)


def _collect_books(store: dict, refs):
    order, latest = [], {}
    for bid, idx in refs:
        if bid not in latest:
            order.append(bid)
        latest[bid] = idx
    return [(bid, latest[bid]) for bid in order]


def _event_extra(book: dict, ev: dict):
    kind = ev.get("kind")
    if kind == "date_changed":
        return [f"改期：{ev.get('from') or '未定'} → {ev.get('to')}"]
    if kind == "date":
        return [f"公布出版日：{ev.get('to')}"]
    if kind == "status":
        old = rules.STATUS_LABELS.get(ev.get("from"), ev.get("from"))
        new = rules.STATUS_LABELS.get(ev.get("to"), ev.get("to"))
        return [f"状态变化：{old} → {new}"]
    return []


def build_instant(store: dict, refs, cfg: dict):
    books = _collect_books(store, refs)
    groups = {"preorder": [], "scheduled": [], "changed": [], "other": []}
    first_name = ""
    for bid, idx in books:
        book = store["books"][bid]
        ev = book["events"][idx]
        first_name = first_name or display_name(book)
        entry = {"book": book, "extra": _event_extra(book, ev)}
        if ev.get("kind") == "date_changed":
            groups["changed"].append(entry)
        elif book.get("status") == "preorder":
            groups["preorder"].append(entry)
        elif book.get("status") == "scheduled":
            groups["scheduled"].append(entry)
        else:
            groups["other"].append(entry)
    sections = [s for s in [
        {"title": "开放预购 / 新书可订", "items": groups["preorder"]},
        {"title": "出版日已公布", "items": groups["scheduled"]},
        {"title": "改期提醒", "items": groups["changed"]},
        {"title": "其他提醒", "items": groups["other"]},
    ] if s["items"]]
    n = len(books)
    subject = f"【{SITE_NAME}】{n} 条新书提醒：{first_name}" + (" 等" if n > 1 else "")
    intro = f"以下 {n} 本书有大动静（开放预购 / 公布出版日 / 改期），先下手为强。"
    html_body = _wrap_html(_sections_html(sections, intro=intro), preheader=subject)
    text = f"{subject}\n\n" + _sections_text(sections, intro=intro)
    return subject, html_body, text


def build_digest(store: dict, refs, cfg: dict, today: date, first_run: bool = False, errors=None, calendar_days: int = 14):
    books = _collect_books(store, refs)
    new_announced, new_dated, changed = [], [], []
    for bid, idx in books:
        book = store["books"][bid]
        ev = book["events"][idx]
        entry = {"book": book, "extra": _event_extra(book, ev)}
        if ev.get("kind") == "new":
            if book.get("status") == "announced":
                new_announced.append(entry)
            else:
                new_dated.append(entry)
        else:
            changed.append(entry)

    all_books = list(store["books"].values())
    n_tw = sum(1 for b in all_books if b.get("region") == "tw")
    n_jp = sum(1 for b in all_books if b.get("region") == "jp")

    preorder_entries = [{"book": b, "extra": []} for b in all_books if b.get("status") == "preorder"]
    preorder_entries.sort(key=lambda e: (e["book"].get("release_date") or "9999", display_name(e["book"])))

    end = today + timedelta(days=calendar_days)
    cal = []
    for b in all_books:
        d = b.get("release_date")
        if not d:
            continue
        try:
            dd = date.fromisoformat(d)
        except ValueError:
            continue
        if today <= dd <= end and b.get("status") in ("scheduled", "preorder", "announced"):
            cal.append((dd, b))
    cal.sort(key=lambda x: (x[0], display_name(x[1])))
    cal_entries = []
    for dd, b in cal[:12]:
        extra = ["来源标注为暂定日期，可能变动"] if b.get("date_provisional") else []
        cal_entries.append({"book": b, "extra": extra})

    if first_run:
        sections = [s for s in [
            {"title": "正在预购（可下单）", "items": preorder_entries},
            {"title": f"未来 {calendar_days} 天发售日历", "items": cal_entries},
        ] if s["items"]]
        intro = (f"初始化完成：已收录 {len(all_books)} 本（台版 {n_tw} · 日版 {n_jp}），"
                 f"其中正在预购 {len(preorder_entries)} 本。之后每 2 小时盯一次："
                 f"开放预购或确认出版日会立刻发邮件，只有预告/未定档的进每日摘要。")
        subject = f"【{SITE_NAME}】初始化完成：已收录 {len(all_books)} 本百合新刊"
    else:
        sections = [s for s in [
            {"title": "今日新增 · 预告 / 未定档", "items": new_announced},
            {"title": "今日新增 · 已定档 / 预购中", "items": new_dated},
            {"title": "变动提醒", "items": changed},
            {"title": f"未来 {calendar_days} 天发售日历", "items": cal_entries},
        ] if s["items"]]
        total_new = len(new_announced) + len(new_dated) + len(changed)
        intro = f"今天新增/变动 {total_new} 条；当前共跟踪 {len(all_books)} 本（台版 {n_tw} · 日版 {n_jp}）。"
        subject = f"【{SITE_NAME}】{today.month}/{today.day} 新刊日报：新增 {total_new} 条"

    footer = None
    if errors:
        names = "、".join(e.get("source", "?") for e in errors)
        footer = f"本次抓取异常：{names}（下次运行会自动重试，不影响其他来源）。"
    html_body = _wrap_html(_sections_html(sections, intro=intro, footer=footer), preheader=subject)
    text = f"{subject}\n\n" + _sections_text(sections, intro=intro, footer=footer)
    return subject, html_body, text
