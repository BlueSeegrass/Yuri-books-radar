(() => {
  "use strict";

  const STATUS_LABELS = { preorder: "预购中", scheduled: "已定档", announced: "预告", on_sale: "已发售" };
  const STATUS_TABS = ["preorder", "scheduled", "announced", "on_sale"];
  const STATUS_RANK = { preorder: 0, scheduled: 1, announced: 2, on_sale: 3 };
  const REGION_LABELS = { tw: "台版", jp: "日版" };
  const REGION_ORDER = [["", "全部地区"], ["tw", "台版"], ["jp", "日版"]];

  const state = { q: "", region: "", status: "all", publisher: "", author: "", sort: "date_desc" };
  let books = [];
  const el = {};
  const $ = (id) => document.getElementById(id);

  const norm = (s) => (s == null ? "" : String(s)).normalize("NFKC").toLowerCase();
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const authorParts = (b) => (b.author || "").split(/[／/]/).map((s) => s.trim()).filter(Boolean);
  const bookText = (b) => norm([b.display_name, b.title, b.volume, b.edition, b.author, b.publisher, b.imprint].filter(Boolean).join(" "));

  function metricCounts() {
    const c = { all: books.length, tw: 0, jp: 0, preorder: 0, scheduled: 0, announced: 0, on_sale: 0 };
    for (const b of books) {
      if (b.region === "tw") c.tw += 1;
      else if (b.region === "jp") c.jp += 1;
      if (c[b.status] != null) c[b.status] += 1;
    }
    return c;
  }

  function fillSelect(node, options) {
    node.innerHTML = options.map((o) => '<option value="' + esc(o[0]) + '">' + esc(o[1]) + '</option>').join("");
  }

  function buildFacets() {
    fillSelect(el.region, REGION_ORDER);
    const pub = new Map();
    const auth = new Map();
    for (const b of books) {
      if (b.publisher) pub.set(b.publisher, (pub.get(b.publisher) || 0) + 1);
      for (const a of new Set(authorParts(b))) auth.set(a, (auth.get(a) || 0) + 1);
    }
    const byCount = (m) => Array.from(m.entries()).sort((x, y) => (y[1] - x[1]) || x[0].localeCompare(y[0], "zh-Hans-CN"));
    fillSelect(el.publisher, [["", "全部出版社"]].concat(byCount(pub).map(([k, n]) => [k, k + "（" + n + "）"])));
    fillSelect(el.author, [["", "全部作者"]].concat(byCount(auth).map(([k, n]) => [k, k + "（" + n + "）"])));
  }

  function buildTabs(c) {
    const tabs = [["all", "全部", c.all]];
    for (const s of STATUS_TABS) if (c[s]) tabs.push([s, STATUS_LABELS[s], c[s]]);
    el.tabs.innerHTML = tabs.map(([v, label, n]) =>
      '<button type="button" class="tab" role="tab" data-status="' + v + '" aria-selected="' + (state.status === v) + '">' + esc(label) + '<span class="count">' + n + '</span></button>'
    ).join("");
  }

  function sortList(list) {
    const copy = list.slice();
    if (state.sort === "status") {
      copy.sort((a, b) => ((STATUS_RANK[a.status] == null ? 9 : STATUS_RANK[a.status]) - (STATUS_RANK[b.status] == null ? 9 : STATUS_RANK[b.status]))
        || ((a.release_date || "9999").localeCompare(b.release_date || "9999")));
      return copy;
    }
    if (state.sort === "title") {
      copy.sort((a, b) => (a.display_name || "").localeCompare(b.display_name || "", "zh-Hans-CN"));
      return copy;
    }
    const dir = state.sort === "date_asc" ? 1 : -1;
    copy.sort((a, b) => {
      const an = !a.release_date, bn = !b.release_date;
      if (an !== bn) return an ? 1 : -1;
      return (a.release_date || "").localeCompare(b.release_date || "") * dir;
    });
    return copy;
  }

  function filtered() {
    const terms = norm(state.q).split(/\s+/).filter(Boolean);
    const out = books.filter((b) => {
      if (state.status !== "all" && b.status !== state.status) return false;
      if (state.region && b.region !== state.region) return false;
      if (state.publisher && b.publisher !== state.publisher) return false;
      if (state.author && !(b.author || "").includes(state.author)) return false;
      if (terms.length) {
        const hay = bookText(b);
        for (const t of terms) if (!hay.includes(t)) return false;
      }
      return true;
    });
    return sortList(out);
  }

  function fmtDate(d) { return d ? d.replace(/-/g, ".") : ""; }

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

  function cardHtml(b) {
    const status = b.status || "announced";
    const region = b.region || "";
    const authors = authorParts(b).join(" · ");
    const date = fmtDate(b.release_date);
    const dateHtml = date
      ? '<span class="date">' + esc(date) + (b.date_provisional ? '<em class="prov">暂定</em>' : '') + '</span>'
      : '<span class="date none">出版日未定</span>';
    const linkHtml = b.url
      ? '<a class="src" href="' + esc(b.url) + '" target="_blank" rel="noopener noreferrer">' + esc(sourceLabel(b.url)) + '</a>'
      : '';
    const metaBits = [];
    if (authors) metaBits.push('<span class="author">' + esc(authors) + '</span>');
    if (b.publisher) metaBits.push('<span class="pub">' + esc(b.publisher) + '</span>');
    if (b.imprint) metaBits.push('<span class="imprint">' + esc(b.imprint) + '</span>');
    return '<article class="card" data-status="' + esc(status) + '">'
      + '<div class="card-pills">'
      + '<span class="pill region-' + esc(region) + '">' + esc(REGION_LABELS[region] || region) + '</span>'
      + '<span class="pill status-' + esc(status) + '">' + esc(STATUS_LABELS[status] || status) + '</span>'
      + '</div>'
      + '<h3 class="card-title">' + esc(b.display_name || b.title || "") + '</h3>'
      + (metaBits.length ? '<p class="card-meta">' + metaBits.join('<span class="dot">·</span>') + '</p>' : '')
      + '<div class="card-foot">' + dateHtml + linkHtml + '</div>'
      + '</article>';
  }

  function hasActiveFilter() {
    return !!(state.q || state.region || state.publisher || state.author || (state.status && state.status !== "all"));
  }

  function render() {
    const list = filtered();
    el.results.innerHTML = list.map(cardHtml).join("");
    el.results.hidden = list.length === 0;
    el.empty.hidden = list.length !== 0;
    el.resultLine.innerHTML = '找到 <b>' + list.length + '</b> 本'
      + (list.length !== books.length ? ' <span class="of">/ 共 ' + books.length + ' 本</span>' : '');
    el.reset.hidden = !hasActiveFilter();
    el.qClear.hidden = !state.q;
    const tabs = el.tabs.querySelectorAll(".tab");
    for (const t of tabs) t.setAttribute("aria-selected", String(t.getAttribute("data-status") === state.status));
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
    document.addEventListener("keydown", (ev) => {
      const tag = document.activeElement ? document.activeElement.tagName : "";
      if (ev.key === "/" && !/^(INPUT|SELECT|TEXTAREA)$/.test(tag)) { ev.preventDefault(); el.q.focus(); }
      if (ev.key === "Escape" && document.activeElement === el.q) { el.q.value = ""; state.q = ""; render(); }
    });
  }

  async function init() {
    el.q = $("q"); el.qClear = $("q-clear"); el.tabs = $("status-tabs"); el.region = $("f-region");
    el.publisher = $("f-publisher"); el.author = $("f-author"); el.sort = $("f-sort"); el.reset = $("reset");
    el.results = $("results"); el.empty = $("empty"); el.emptyReset = $("empty-reset"); el.resultLine = $("result-line");
    el.heroMeta = $("hero-meta"); el.statRow = $("stat-row"); el.error = $("load-error");
    bind();
    try {
      const res = await fetch("data/books.json", { cache: "no-store" });
      if (!res.ok) throw new Error("HTTP " + res.status);
      const data = await res.json();
      books = Object.values(data.books || {});
      books.sort((a, b) => (a.display_name || "").localeCompare(b.display_name || "", "zh-Hans-CN"));
      const c = metricCounts();
      const ts = (data.updated_at || "").replace("T", " ").slice(0, 16);
      el.heroMeta.textContent = "数据更新于 " + (ts || "—") + "（北京时间） ｜ 每 2 小时自动抓取";
      const stats = [["全部", c.all], ["台版", c.tw], ["日版", c.jp], ["预购中", c.preorder], ["已定档", c.scheduled + c.announced], ["已发售", c.on_sale]];
      el.statRow.innerHTML = stats.filter((s) => s[1] > 0).map((s) => '<li>' + s[0] + '<b>' + s[1] + '</b></li>').join("");
      buildFacets();
      buildTabs(c);
      render();
    } catch (err) {
      el.heroMeta.textContent = "数据加载失败";
      el.error.hidden = false;
      el.error.textContent = "读取 data/books.json 失败：" + (err && err.message ? err.message : err) + "。请刷新页面重试。";
    }
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
