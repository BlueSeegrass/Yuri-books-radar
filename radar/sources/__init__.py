from __future__ import annotations

import time

from . import base, kingstone, rakuten, tongli, yurihime

FETCHERS = {
    "tongli_yotei": tongli.fetch,
    "kingstone_gl": kingstone.fetch,
    "yurihime_news": yurihime.fetch,
    "rakuten_yurihime": rakuten.fetch,
}


def fetch_all(cfg: dict, log=print):
    """Fetch every enabled source. One failing source never kills the others."""
    session = base.make_session()
    scfg_all = cfg.get("sources") or {}
    items, errors, stats = [], [], {}
    for name, fetcher in FETCHERS.items():
        scfg = scfg_all.get(name) or {}
        if not scfg.get("enabled", True):
            continue
        t0 = time.time()
        try:
            got, st = fetcher(scfg, session, log=lambda m, _n=name: log(f"[{_n}] {m}"))
            items.extend(got)
            st = dict(st or {})
            st["items"] = len(got)
            stats[name] = st
            log(f"[{name}] OK {len(got)} items in {time.time() - t0:.1f}s")
        except Exception as exc:  # noqa: BLE001 - isolate each source
            msg = f"{type(exc).__name__}: {exc}"
            errors.append({"source": name, "error": msg[:300]})
            stats[name] = {"error": msg[:300]}
            log(f"[{name}] FAILED {msg[:160]}")
    return items, errors, stats
