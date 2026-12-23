(() => {
  "use strict";

  const STATUS_LABELS = { preorder: "预购中", scheduled: "已定档", announced: "预告", on_sale: "已发售" };
  const STATUS_TABS = ["preorder", "scheduled", "announced", "on_sale"];
  const REGION_LABELS = { tw: "台版", jp: "日版" };
  const REGION_ORDER = [["", "全部地区"], ["tw", "台版"], ["jp", "日版"]];
  const SPECIAL_VOL = { "全": 1, "上": 2, "中": 3, "下": 4 };

  const state = { q: "", region: "", status: "all", publisher: "", author: "", sort: "date_desc" };
  let books = [];
  let seriesList = [];
  let seriesByKey = new Map();
  let zhMap = {};
  let overrides = { labels: {}, adult_keywords: [], adult_titles: [], exclude_keywords: [], exclude_titles: [] };
  let adultOk = false;
  let pendingAdult = null;
  let listScrollY = 0;
  let showingDetail = false;
  let currentSeries = null;
  const el = {};
  const $ = (id) => document.getElementById(id);

  const norm = (s) => (s == null ? "" : String(s)).normalize("NFKC").toLowerCase();
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const authorParts = (b) => (b.author || "").split(/[／/]/).map((s) => s.trim()).filter(Boolean);

  /* ---------------- overrides: labels / adult / exclude ---------------- */

  function hitList(hay, words, titles) {
    const h = norm(hay);
    for (const w of words || []) if (w && h.indexOf(norm(w)) >= 0) return true;
    for (const t of titles || []) if (t && h === norm(t)) return true;
    return false;
  }
  function isExcludedTitle(t) { return hitList(t, overrides.exclude_keywords, overrides.exclude_titles); }
  function isAdultTitle(t) { return hitList(t, overrides.adult_keywords, overrides.adult_titles); }

  // 通路（如金石堂）把「1-3 套書」当成独立商品、标题里带套书范围；归并回主系列里显示
  function boxSetInfo(title) {
    const t = String(title || "").trim();
    if (t.indexOf("套書") < 0 && t.indexOf("套书") < 0) return null;
    const m = t.match(/^(.+?)\s*[（(【\[]?\s*(\d+)\s*[-~～－—]\s*(\d+)\s*[)）】\]]?\s*(?:套書|套书)/);
    if (m && m[1].trim()) return { base: m[1].trim(), label: m[2] + "-" + m[3] + " 套書" };
    const m2 = t.match(/^(.+?)\s*[（(【\[]?\s*(?:套書|套书)/);
    if (m2 && m2[1].trim()) return { base: m2[1].trim(), label: "套書" };
    return null;
  }

  /* ---------------- data -> series ---------------- */

  function buildSeries() {
    const compact = (t) => norm(t).replace(/\s+/g, "");
    const map = new Map();          // 作品名（台版用书名，日版用中文译名）-> 聚合组
    const boxBooks = [];
    for (const b of books) {
      const box = boxSetInfo(b.title);
      if (box) {
        b._boxLabel = box.label;
        boxBooks.push([b, box]);
        continue;
      }
      if (b._boxLabel) delete b._boxLabel;
      const region = b.region || "";
      const zh = region === "jp" ? (zhMap[b.title] || "") : "";
      const workName = region === "tw" ? (b.title || "") : (zh || b.title || "");
      const wkey = compact(workName);
      let s = map.get(wkey);
      if (!s) { s = { workName: workName, books: [] }; map.set(wkey, s); }
      s.books.push(b);
    }
    for (const pair of boxBooks) {
      const b = pair[0], box = pair[1];
      const wkey = compact(box.base);
      let s = map.get(wkey);
      if (!s) { s = { workName: box.base, books: [] }; map.set(wkey, s); }
      s.books.push(b);
    }
    seriesList = [];
    for (const s of map.values()) {
      const twBooks = s.books.filter((b) => (b.region || "") === "tw");
      const jpBooks = s.books.filter((b) => (b.region || "") === "jp");
      const hasTW = twBooks.length > 0;
      const twMain = twBooks.find((b) => !b._boxLabel) || twBooks[0];
      const jpMain = jpBooks[0];
      const title = hasTW ? ((twMain && !twMain._boxLabel) ? (twMain.title || s.workName) : s.workName) : ((jpMain ? jpMain.title : "") || s.workName);
      const region = hasTW ? "tw" : ((jpMain || s.books[0] || {}).region || "");
      const series = { key: region + "|" + norm(title || ""), region: region, title: title || "", books: s.books };
      const titles = [series.title, s.workName].concat(
        s.books.map((b) => b.title || ""),
        s.books.map((b) => (b.region === "jp" ? (zhMap[b.title] || "") : ""))
      );
      if (titles.some(isExcludedTitle)) continue;           // 性转百合 / 百破 / 边缘题材 等：完全排除
      series.adult = titles.some(isAdultTitle);             // 18+：只在限制级专区出现
      finalizeSeries(series);
      seriesList.push(series);
    }
    seriesList.sort((a, b) => (a.title || "").localeCompare(b.title || "", "zh-Hans-CN"));
    seriesByKey = new Map();
    for (const s of seriesList) {
      seriesByKey.set(s.key, s);
      for (const b of s.books) {                            // 旧链接（如日版原名 key）也能定位到合并后的系列
        const ak = (b.region || "") + "|" + norm(b.title || "");
        if (!seriesByKey.has(ak)) seriesByKey.set(ak, s);
      }
    }
  }

  function normalSeries() { return seriesList.filter((s) => !s.adult); }
  function adultSeries() { return seriesList.filter((s) => s.adult); }

  function finalizeSeries(s) {
    s.title_zh = s.region === "jp" ? (zhMap[s.title] || "") : "";
    s.title_jp = "";
    if (s.region !== "jp") {
      const jb = s.books.find((b) => b.region === "jp");
      if (jb && jb.title && jb.title !== s.title) s.title_jp = jb.title;
    }
    const regions = [];
    for (const b of s.books) {
      const rg = b.region || "";
      if (rg && regions.indexOf(rg) < 0) regions.push(rg);
    }
    regions.sort((a, b) => (a === "tw" ? -1 : b === "tw" ? 1 : 0));
    s.regions = regions.length ? regions : [s.region];
    const auth = new Map(), pubs = [], imps = [];
    const counts = { preorder: 0, scheduled: 0, announced: 0, on_sale: 0 };
    const dates = [];
    let upcomingDate = "";
    let coverFile = "";
    let coverScore = -1;
    const hay = [s.title, s.title_zh];
    for (const b of s.books) {
      for (const a of authorParts(b)) auth.set(a, (auth.get(a) || 0) + 1);
      if (b.publisher && pubs.indexOf(b.publisher) < 0) pubs.push(b.publisher);
      if (b.imprint && imps.indexOf(b.imprint) < 0) imps.push(b.imprint);
      const st = b.status || "announced";
      counts[st] = (counts[st] || 0) + 1;
      hay.push(b.display_name, b.title, b.edition, b.volume);
      if (b.region === "jp") hay.push(zhMap[b.title] || "");
      if (b.release_date) {
        dates.push(b.release_date);
        if ((st === "preorder" || st === "scheduled") && (!upcomingDate || b.release_date < upcomingDate)) upcomingDate = b.release_date;
      }
      if (b.cover_file) {
        const stRank = st === "preorder" ? 3 : st === "scheduled" ? 2 : 1;
        const dnum = b.release_date ? Number(b.release_date.replace(/-/g, "")) : 0;
        const score = stRank * 1e8 + dnum;
        if (score > coverScore) { coverScore = score; coverFile = b.cover_file; }
      }
    }
    s.authors = Array.from(auth.keys()).join(" · ");
    s.authorKeys = Array.from(auth.keys());
    s.publishers = pubs;
    s.imprints = imps;
    s.counts = counts;
    s.count = s.books.length;
    s.cover = coverFile;
    dates.sort();
    s.minDate = dates.length ? dates[0] : "";
    s.maxDate = dates.length ? dates[dates.length - 1] : "";
    s.upcomingDate = upcomingDate;
    s.topStatus = counts.preorder ? "preorder" : counts.scheduled ? "scheduled" : counts.announced ? "announced" : "on_sale";
    s.topCount = counts[s.topStatus] || 0;
    s.hay = norm(hay.filter(Boolean).join(" "));
    const vols = new Set(), eds = new Set();
    for (const b of s.books) {
      if (b.volume != null && b.volume !== "") vols.add(String(b.volume));
      if (b.edition) eds.add(b.edition);
    }
    s.volCount = vols.size;
    s.edCount = eds.size;
  }

  /* ---------------- facets / filtering ---------------- */

  function fillSelect(node, options) {
    node.innerHTML = options.map((o) => '<option value="' + esc(o[0]) + '">' + esc(o[1]) + '</option>').join("");
  }

  function buildFacets() {
    fillSelect(el.region, REGION_ORDER);
    const pub = new Map();
    const auth = new Map();
    for (const s of normalSeries()) {
      for (const p of s.publishers) pub.set(p, (pub.get(p) || 0) + 1);
      for (const a of s.authorKeys) auth.set(a, (auth.get(a) || 0) + 1);
    }
    const byCount = (m) => Array.from(m.entries()).sort((x, y) => (y[1] - x[1]) || x[0].localeCompare(y[0], "zh-Hans-CN"));
    fillSelect(el.publisher, [["", "全部出版社"]].concat(byCount(pub).map(([k, n]) => [k, k + "（" + n + "）"])));
    fillSelect(el.author, [["", "全部作者"]].concat(byCount(auth).map(([k, n]) => [k, k + "（" + n + "）"])));
  }

  function baseFiltered() {
    const terms = norm(state.q).split(/\s+/).filter(Boolean);
    return normalSeries().filter((s) => {
      if (state.region && s.regions.indexOf(state.region) < 0) return false;
      if (state.publisher && s.publishers.indexOf(state.publisher) < 0) return false;
      if (state.author && s.authorKeys.indexOf(state.author) < 0) return false;
      if (terms.length) {
        for (const t of terms) if (s.hay.indexOf(t) < 0) return false;
      }
      return true;
    });
  }

  function applyStatus(list) {
    if (state.status === "all") return list.slice();
    return list.filter((s) => (s.counts[state.status] || 0) > 0);
  }

  function sortSeries(list) {
    const copy = list.slice();
    if (state.sort === "title") {
      copy.sort((a, b) => (a.title || "").localeCompare(b.title || "", "zh-Hans-CN"));
      return copy;
    }
    if (state.sort === "date_asc") {
      copy.sort((a, b) => (a.minDate || "9999").localeCompare(b.minDate || "9999"));
      return copy;
    }
    if (state.sort === "upcoming") {
      copy.sort((a, b) => {
        const au = a.upcomingDate ? 0 : 1, bu = b.upcomingDate ? 0 : 1;
        if (au !== bu) return au - bu;
        if (a.upcomingDate && b.upcomingDate && a.upcomingDate !== b.upcomingDate) return a.upcomingDate.localeCompare(b.upcomingDate);
        return (b.maxDate || "").localeCompare(a.maxDate || "");
      });
      return copy;
    }
    copy.sort((a, b) => (b.maxDate || "").localeCompare(a.maxDate || "") || (a.title || "").localeCompare(b.title || "", "zh-Hans-CN"));
    return copy;
  }

  function hasActiveFilter() {
    return !!(state.q || state.region || state.publisher || state.author || (state.status && state.status !== "all"));
  }

  function buildTabs(counts) {
    const tabs = [["all", "全部", counts.all]];
    for (const st of STATUS_TABS) {
      const n = counts[st] || 0;
      if (n > 0 || state.status === st) tabs.push([st, STATUS_LABELS[st], n]);
    }
    el.tabs.innerHTML = tabs.map(([v, label, n]) =>
      '<button type="button" class="tab" role="tab" data-status="' + v + '" aria-selected="' + (state.status === v) + '">' + esc(label) + '<span class="count">' + n + '</span></button>'
    ).join("");
  }

  /* ---------------- rendering: list ---------------- */

  function sourceLabel(u) {
    try {
      const h = new URL(u, location.href).hostname;
      if (h.indexOf("kingstone") >= 0) return "金石堂 ↗";
      if (h.indexOf("rakuten") >= 0) return "楽天ブックス ↗";
      if (h.indexOf("ichijinsha") >= 0) return "一迅社 ↗";
      if (h.indexOf("tongli") >= 0) return "東立 ↗";
    } catch (e) {}
    return "来源 ↗";
  }

  function shortTitle(s) {
    const t = (s.title || "").replace(/[，,。、·！!？?：:；;（）()「」『』【】\s]/g, "");
    return (t || s.title || "?").slice(0, 5);
  }

  function coverHtml(s, cls) {
    const ph = '<div class="cover-ph"><b>' + esc(shortTitle(s)) + '</b></div>';
    const img = s.cover ? '<img src="' + esc(s.cover) + '" alt="" loading="lazy" referrerpolicy="no-referrer" onerror="this.remove()">' : '';
    return '<div class="cover ' + (s.region === "jp" ? "cover-jp " : "") + (cls || "") + '">' + ph + img + '</div>';
  }

  function regionPills(s) {
    const rgs = (s.regions && s.regions.length) ? s.regions : [s.region];
    return rgs.map((rg) => '<span class="pill region-' + esc(rg) + '">' + esc(REGION_LABELS[rg] || rg) + '</span>').join("");
  }

  function seriesCardHtml(s) {
    const pills = regionPills(s)
      + '<span class="pill status-' + esc(s.topStatus) + '">' + esc(STATUS_LABELS[s.topStatus] || s.topStatus) + (s.topStatus !== "on_sale" && s.topCount > 1 ? " " + s.topCount : "") + '</span>'
      + (s.adult ? '<span class="pill pill-r18">18+ 限制级</span>' : '');
    const pubLine = [s.authors, s.publishers[0]].filter(Boolean).join(" · ");
    return '<a class="scard" href="#s=' + encodeURIComponent(s.key) + '">'
      + coverHtml(s)
      + '<div class="scard-body">'
      + '<div class="scard-pills">' + pills + '</div>'
      + '<h3 class="scard-title">' + esc(s.title) + '</h3>'
      + (s.title_zh ? '<p class="scard-zh">' + esc(s.title_zh) + '</p>' : '')
      + '<p class="scard-meta">' + esc(pubLine) + '</p>'
      + '<div class="scard-foot"><span>共 ' + s.count + ' 本</span><span class="more">查看 →</span></div>'
      + '</div></a>';
  }

  function render() {
    const base = baseFiltered();
    const tabCounts = { all: base.length };
    for (const st of STATUS_TABS) tabCounts[st] = base.filter((s) => (s.counts[st] || 0) > 0).length;
    buildTabs(tabCounts);
    const list = sortSeries(applyStatus(base));
    el.results.innerHTML = list.map(seriesCardHtml).join("");
    const totalBooks = list.reduce((n, s) => n + s.count, 0);
    const totalNormal = normalSeries().length;
    el.results.hidden = list.length === 0;
    el.empty.hidden = list.length !== 0;
    el.resultLine.innerHTML = '找到 <b>' + list.length + '</b> 个系列 · 共 <b>' + totalBooks + '</b> 本'
      + (list.length !== totalNormal ? ' <span class="of">/ 共 ' + totalNormal + ' 个系列</span>' : '');
    el.reset.hidden = !hasActiveFilter();
    el.qClear.hidden = !state.q;
  }

  function renderAdult() {
    const list = adultSeries().slice().sort((a, b) => (b.maxDate || "").localeCompare(a.maxDate || "") || (a.title || "").localeCompare(b.title || "", "zh-Hans-CN"));
    el.adultResults.innerHTML = list.map(seriesCardHtml).join("");
    if (!el.adultResults.innerHTML) {
      el.adultResults.innerHTML = '<p class="empty">暂时没有 18+ 作品。</p>';
    }
  }

  /* ---------------- rendering: detail ---------------- */

  function volLabel(v) {
    if (v == null || v === "") return "單冊 / 其他";
    if (v === "全") return "全一冊";
    if (v === "上" || v === "中" || v === "下") return v + "冊";
    if (/^\d+$/.test(v)) return "第 " + v + " 卷";
    return String(v);
  }

  function cmpVol(a, b) {
    const ga = (a === "" || a == null) ? 2 : (/^\d+$/.test(a) ? 0 : 1);
    const gb = (b === "" || b == null) ? 2 : (/^\d+$/.test(b) ? 0 : 1);
    if (ga !== gb) return ga - gb;
    if (ga === 0) return Number(b) - Number(a);
    if (ga === 1) {
      const sa = SPECIAL_VOL[a] == null ? 50 : SPECIAL_VOL[a], sb = SPECIAL_VOL[b] == null ? 50 : SPECIAL_VOL[b];
      if (sa !== sb) return sa - sb;
      return String(a).localeCompare(String(b));
    }
    return 0;
  }

  function renderDetail(s) {
    const groups = new Map();
    for (const b of s.books) {
      const v = b._boxLabel ? "套書" : (b.volume == null ? "" : String(b.volume));
      if (!groups.has(v)) groups.set(v, []);
      groups.get(v).push(b);
    }
    const vols = Array.from(groups.keys()).sort(cmpVol);

    const pills = regionPills(s)
      + STATUS_TABS.filter((st) => s.counts[st]).map((st) => '<span class="pill status-' + st + '">' + esc(STATUS_LABELS[st]) + ' ' + s.counts[st] + '</span>').join("")
      + (s.adult ? '<span class="pill pill-r18">18+ 限制级</span>' : '');
    const pub = s.publishers.join(" / ") + (s.imprints.length ? " · " + s.imprints.join(" / ") : "");
    const statBits = ["共 " + s.count + " 本"];
    if (s.volCount > 1) statBits.push(s.volCount + " 个卷次");
    if (s.edCount) statBits.push(s.edCount + " 种限定版");

    let html = '<div class="dhead">' + coverHtml(s, "dcover")
      + '<div class="dinfo"><div class="pills">' + pills + '</div>'
      + '<h2 class="dtitle">' + esc(s.title) + '</h2>'
      + ((s.title_zh || s.title_jp) ? '<p class="dzh">' + esc(s.title_zh || s.title_jp) + '</p>' : '')
      + (s.authors ? '<p class="dmeta"><span>作者</span>' + esc(s.authors) + '</p>' : '')
      + '<p class="dmeta"><span>出版社</span>' + esc(pub) + '</p>'
      + '<p class="dmeta"><span>收录</span>' + esc(statBits.join(" · ")) + '</p>'
      + '</div></div>';

    html += '<div class="vols">';
    for (const v of vols) {
      const rows = groups.get(v).slice().sort((a, b) => {
        const ar = a.region === "tw" ? 0 : 1, br = b.region === "tw" ? 0 : 1;
        if (ar !== br) return ar - br;
        const ae = a.edition || "", be = b.edition || "";
        if (!ae && be) return -1;
        if (ae && !be) return 1;
        return ae.localeCompare(be, "zh-Hans-CN");
      });
      html += '<section class="vol">'
        + '<header class="vol-head"><h3>' + esc(volLabel(v)) + '</h3><span class="vol-count">' + rows.length + ' 个版本</span></header>'
        + '<ul class="edlist">';
      for (const b of rows) {
        const st = b.status || "announced";
        const date = b.release_date ? b.release_date.replace(/-/g, ".") : "";
        const price = b.price || b.list_price || "";
        const meta = [];
        if (date) meta.push('<span class="ed-date">出版日 ' + esc(date) + (b.date_provisional ? '<em class="prov">暂定</em>' : '') + '</span>');
        else meta.push('<span class="ed-date none">出版日未定</span>');
        if (price) meta.push('<span class="ed-price">' + esc(price) + '</span>');
        const multi = s.regions && s.regions.length > 1;
        html += '<li class="ed">'
          + '<div class="ed-main"><div class="ed-top">'
          + (multi ? '<span class="pill region-' + esc(b.region || "") + '">' + esc(REGION_LABELS[b.region] || b.region || "") + '</span>' : '')
          + '<span class="ed-name">' + esc(b._boxLabel || b.edition || "普通版") + '</span>'
          + '<span class="pill status-' + esc(st) + '">' + esc(STATUS_LABELS[st] || st) + '</span></div>'
          + '<div class="ed-sub">' + meta.join('<span class="dot">·</span>') + '</div></div>'
          + (b.url ? '<a class="src" href="' + esc(b.url) + '" target="_blank" rel="noopener noreferrer">' + esc(sourceLabel(b.url)) + '</a>' : '')
          + '</li>';
      }
      html += '</ul></section>';
    }
    html += '</div>';
    el.detail.innerHTML = html;
  }

  /* ---------------- routing & 18+ gate ---------------- */

  function setView(which) {
    el.listView.hidden = which !== "list";
    el.adultView.hidden = which !== "adult";
    el.detailView.hidden = which !== "detail";
  }

  function showGate(next) { pendingAdult = next || null; el.gate.hidden = false; }
  function hideGate() { el.gate.hidden = true; pendingAdult = null; }

  function route() {
    const h = location.hash || "";
    if (h === "#adult") {
      if (!adultOk) { setView("list"); showGate({ type: "adult" }); return; }
      hideGate();
      showingDetail = false;
      currentSeries = null;
      setView("adult");
      renderAdult();
      window.scrollTo(0, 0);
      document.title = "18+ 限制级专区 · 百合新刊雷达";
      return;
    }
    const m = h.match(/^#s=(.+)$/);
    if (m) {
      let key = "";
      try { key = decodeURIComponent(m[1]); } catch (e) { key = ""; }
      const s = seriesByKey.get(key);
      if (s) {
        if (s.adult && !adultOk) { showGate({ type: "detail", key: key }); return; }
        hideGate();
        if (!showingDetail) listScrollY = window.scrollY || 0;
        showingDetail = true;
        currentSeries = s;
        el.backBtn.textContent = s.adult ? "← 返回限制级专区" : "← 返回系列列表";
        setView("detail");
        renderDetail(s);
        window.scrollTo(0, 0);
        document.title = s.title + " · 百合新刊雷达";
        return;
      }
    }
    hideGate();
    const wasDetail = showingDetail;
    showingDetail = false;
    currentSeries = null;
    setView("list");
    el.detail.innerHTML = "";
    document.title = "百合新刊雷达 · 台版 / 日版百合新书情报";
    if (wasDetail) setTimeout(() => window.scrollTo(0, listScrollY), 0);
  }

  function resetAll() {
    state.q = ""; state.region = ""; state.publisher = ""; state.author = ""; state.status = "all"; state.sort = "date_desc";
    el.q.value = ""; el.region.value = ""; el.publisher.value = ""; el.author.value = ""; el.sort.value = "date_desc";
    render();
  }

  function bind() {
    el.q.addEventListener("input", () => { state.q = el.q.value.trim(); render(); });
    el.qClear.addEventListener("click", () => { el.q.value = ""; state.q = ""; el.q.focus(); render(); });
    el.region.addEventListener("change", () => { state.region = el.region.value; render(); });
    el.publisher.addEventListener("change", () => { state.publisher = el.publisher.value; render(); });
    el.author.addEventListener("change", () => { state.author = el.author.value; render(); });
    el.sort.addEventListener("change", () => { state.sort = el.sort.value; render(); });
    el.tabs.addEventListener("click", (ev) => {
      const btn = ev.target.closest(".tab");
      if (!btn) return;
      state.status = btn.getAttribute("data-status") || "all";
      render();
    });
    el.reset.addEventListener("click", resetAll);
    el.emptyReset.addEventListener("click", resetAll);
    el.backBtn.addEventListener("click", () => { location.hash = (currentSeries && currentSeries.adult) ? "#adult" : ""; });
    el.adultEntry.addEventListener("click", () => {
      if (location.hash === "#adult") route(); else location.hash = "#adult";
    });
    el.adultBack.addEventListener("click", () => { location.hash = ""; });
    el.gateEnter.addEventListener("click", () => {
      adultOk = true;
      const p = pendingAdult;
      hideGate();
      if (p && p.type === "detail") { route(); }
      else if (location.hash === "#adult") { route(); }
      else { location.hash = "#adult"; }
    });
    el.gateCancel.addEventListener("click", () => {
      hideGate();
      if (location.hash) location.hash = ""; else setView("list");
    });
    window.addEventListener("hashchange", route);
    document.addEventListener("keydown", (ev) => {
      const tag = document.activeElement ? document.activeElement.tagName : "";
      if (ev.key === "/" && !/^(INPUT|SELECT|TEXTAREA)$/.test(tag) && !el.listView.hidden) { ev.preventDefault(); el.q.focus(); }
      if (ev.key === "Escape" && document.activeElement === el.q) { el.q.value = ""; state.q = ""; render(); }
    });
  }

  function fillHero(data) {
    const normal = normalSeries();
    const normalBooks = normal.reduce((n, s) => n + s.count, 0);
    const tw = normal.reduce((n, s) => n + s.books.filter((b) => b.region === "tw").length, 0);
    const jp = normal.reduce((n, s) => n + s.books.filter((b) => b.region === "jp").length, 0);
    const pre = normal.reduce((n, s) => n + (s.counts.preorder || 0), 0);
    const sch = normal.reduce((n, s) => n + (s.counts.scheduled || 0) + (s.counts.announced || 0), 0);
    const ts = (data.updated_at || "").replace("T", " ").slice(0, 16);
    el.heroMeta.textContent = "数据更新于 " + (ts || "—") + "（北京时间） ｜ 每 2 小时自动抓取";
    const stats = [["系列", normal.length], ["收录", normalBooks + " 本"], ["台版", tw], ["日版", jp], ["预购中", pre], ["已定档", sch]];
    el.statRow.innerHTML = stats.filter((s) => s[1] !== 0 && s[1] !== "0 本").map((s) => '<li>' + s[0] + '<b>' + s[1] + '</b></li>').join("");
  }

  async function fetchJson(url, fallback) {
    try {
      const res = await fetch(url, { cache: "no-store" });
      if (!res.ok) return fallback;
      return await res.json();
    } catch (e) { return fallback; }
  }

  async function init() {
    el.listView = $("list-view"); el.adultView = $("adult-view"); el.detailView = $("detail-view"); el.detail = $("detail"); el.backBtn = $("back-btn");
    el.adultResults = $("adult-results"); el.adultEntry = $("adult-entry"); el.adultBack = $("adult-back");
    el.gate = $("adult-gate"); el.gateEnter = $("gate-enter"); el.gateCancel = $("gate-cancel");
    el.q = $("q"); el.qClear = $("q-clear"); el.tabs = $("status-tabs"); el.region = $("f-region");
    el.publisher = $("f-publisher"); el.author = $("f-author"); el.sort = $("f-sort"); el.reset = $("reset");
    el.results = $("results"); el.empty = $("empty"); el.emptyReset = $("empty-reset"); el.resultLine = $("result-line");
    el.heroMeta = $("hero-meta"); el.statRow = $("stat-row"); el.error = $("load-error");
    bind();
    try {
      const dataRes = await fetch("data/books.json", { cache: "no-store" });
      if (!dataRes.ok) throw new Error("HTTP " + dataRes.status);
      const data = await dataRes.json();
      zhMap = await fetchJson("data/title_zh.json", {}) || {};
      const ov = await fetchJson("data/overrides.json", null);
      if (ov && typeof ov === "object") overrides = Object.assign({}, overrides, ov);
      books = Object.values(data.books || {});
      buildSeries();
      fillHero(data);
      buildFacets();
      render();
      route();
    } catch (err) {
      el.heroMeta.textContent = "数据加载失败";
      el.error.hidden = false;
      el.error.textContent = "读取数据失败：" + (err && err.message ? err.message : err) + "。请刷新页面重试。";
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
