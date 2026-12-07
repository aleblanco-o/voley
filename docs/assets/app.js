/* ==========================================================================
   Voley DE · Spec v2.0 — Static Reference Hub Controller (English + Flexoki)
   ========================================================================== */
(() => {
  "use strict";

  const THEME_KEY = "voley_ref_theme";
  const PROGRESS_KEY = "voley_ref_progress_v2";
  const VIEWS = ["overview", "phase-1", "catalog", "prioritization", "integrations", "dsgvo", "market", "sources"];

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  const normalize = (s) =>
    (s || "")
      .toLowerCase()
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "");

  /* ---------- Toast ---------- */
  let toastTimer = null;
  function showToast(msg) {
    const el = $("#toast");
    if (!el) return;
    el.textContent = msg;
    el.hidden = false;
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => { el.hidden = true; }, 2600);
  }

  /* ---------- Theme + Flexoki Mermaid ---------- */
  let mermaidMod = null;
  const MERMAID_THEMES = {
    light: {
      theme: "base",
      themeVariables: {
        fontFamily: '"Helvetica Neue", Helvetica, Arial, sans-serif',
        fontSize: "13px",
        background: "#FFFCF0",
        primaryColor: "#F2F0E5",
        primaryTextColor: "#100F0F",
        primaryBorderColor: "#CECDC3",
        lineColor: "#6F6E69",
        clusterBkg: "#FFFDF6",
        clusterBorder: "#DAD8CE",
        edgeLabelBackground: "#FFFCF0"
      }
    },
    dark: {
      theme: "base",
      themeVariables: {
        fontFamily: '"Helvetica Neue", Helvetica, Arial, sans-serif',
        fontSize: "13px",
        background: "#1C1B1A",
        primaryColor: "#282726",
        primaryTextColor: "#CECDC3",
        primaryBorderColor: "#403E3C",
        lineColor: "#878580",
        clusterBkg: "#161514",
        clusterBorder: "#343331",
        edgeLabelBackground: "#1C1B1A"
      }
    }
  };

  async function renderMermaidForVisible() {
    const nodes = $$(".view-panel.is-active .mermaid[data-src]");
    const visible = nodes.filter((n) => n.offsetParent !== null);
    if (!visible.length) return;
    try {
      if (!mermaidMod) {
        const mod = await import("https://cdn.jsdelivr.net/npm/mermaid@11/dist/mermaid.esm.min.mjs");
        mermaidMod = mod.default || mod;
      }
      const theme = document.documentElement.getAttribute("data-theme") === "dark" ? "dark" : "light";
      mermaidMod.initialize({ startOnLoad: false, securityLevel: "loose", ...MERMAID_THEMES[theme] });
      for (const el of visible) {
        if (el.dataset.renderedTheme === theme && el.querySelector("svg")) continue;
        const id = "mmd-" + Math.random().toString(36).slice(2, 9);
        const { svg } = await mermaidMod.render(id, el.dataset.src);
        el.innerHTML = svg;
        el.dataset.renderedTheme = theme;
      }
    } catch (_err) {
      for (const el of visible) {
        if (!el.querySelector("svg") && !el.querySelector("pre")) {
          const pre = document.createElement("pre");
          pre.textContent = el.dataset.src;
          el.innerHTML = "";
          el.appendChild(pre);
        }
      }
    }
  }

  function applyTheme(theme) {
    document.documentElement.setAttribute("data-theme", theme);
    localStorage.setItem(THEME_KEY, theme);
    $$("[data-theme-toggle]").forEach((btn) => {
      btn.textContent = theme === "dark" ? "☀ Light" : "☾ Dark";
      btn.setAttribute("aria-label", theme === "dark" ? "Switch to light mode" : "Switch to dark mode");
    });
    renderMermaidForVisible();
  }

  function initTheme() {
    const saved = localStorage.getItem(THEME_KEY);
    const current = saved || document.documentElement.getAttribute("data-theme") || "light";
    applyTheme(current);
    $$("[data-theme-toggle]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const next = document.documentElement.getAttribute("data-theme") === "dark" ? "light" : "dark";
        applyTheme(next);
      });
    });
  }

  /* ---------- Mobile Drawer ---------- */
  function setDrawer(open) {
    $("#sidebar")?.setAttribute("data-open", String(open));
    $("#drawer-backdrop")?.setAttribute("data-open", String(open));
  }

  /* ---------- Tabs ---------- */
  function activateTab(tabGroup, tabId) {
    const bar = document.querySelector(`[data-tab-group="${tabGroup}"]`);
    if (!bar) return;
    $$("[role='tab']", bar).forEach((btn) => {
      btn.setAttribute("aria-selected", String(btn.dataset.tab === tabId));
    });
    $$(`[data-tab-panel="${tabGroup}"]`).forEach((panel) => {
      panel.hidden = panel.dataset.tab !== tabId;
    });
    renderMermaidForVisible();
  }

  function initTabs() {
    $$("[data-tab-group]").forEach((bar) => {
      const group = bar.dataset.tabGroup;
      $$("[role='tab']", bar).forEach((btn) => {
        btn.addEventListener("click", () => activateTab(group, btn.dataset.tab));
      });
    });
  }

  /* ---------- Routing & Smart Jump ---------- */
  function setView(viewId, updateHash = true) {
    const target = VIEWS.includes(viewId) ? viewId : "overview";
    $$(".view-panel").forEach((p) => p.classList.toggle("is-active", p.id === `view-${target}`));
    $$(".nav-link").forEach((a) => {
      if (a.dataset.view === target) a.setAttribute("aria-current", "page");
      else a.removeAttribute("aria-current");
    });
    const activeLink = $(`.nav-link[data-view="${target}"]`);
    if (activeLink && $("#mobile-view-title")) {
      $("#mobile-view-title").textContent = activeLink.dataset.label || "Voley Spec v2.0";
    }
    if (updateHash && location.hash !== `#${target}`) {
      history.pushState(null, "", `#${target}`);
    }
    setDrawer(false);
    window.scrollTo({ top: 0, behavior: "instant" });
    renderMermaidForVisible();
  }

  function jumpToElement(anchorId) {
    const el = document.getElementById(anchorId);
    if (!el) return false;

    const viewPanel = el.closest(".view-panel");
    if (viewPanel) {
      setView(viewPanel.id.replace(/^view-/, ""), false);
    }

    const tabPanel = el.closest("[data-tab-panel]");
    if (tabPanel && tabPanel.hidden) {
      activateTab(tabPanel.dataset.tabPanel, tabPanel.dataset.tab);
    }

    let parent = el.parentElement;
    while (parent) {
      if (parent.tagName === "DETAILS" && !parent.open) parent.open = true;
      parent = parent.parentElement;
    }

    if (el.hidden) {
      if (el.closest("#catalog-table")) {
        resetCatalogFilters();
        showToast(`Filters cleared to show ${anchorId.replace("feat-", "")}`);
      } else if (el.closest("#view-phase-1")) {
        resetPhase1Filters();
        showToast("Phase 1 filters cleared");
      }
    }

    requestAnimationFrame(() => {
      el.scrollIntoView({ behavior: "smooth", block: "center" });
      el.classList.remove("flash-highlight");
      void el.offsetWidth;
      el.classList.add("flash-highlight");
    });
    return true;
  }

  function handleHash() {
    const raw = decodeURIComponent((location.hash || "#overview").slice(1));
    if (VIEWS.includes(raw)) {
      setView(raw, false);
    } else if (raw) {
      if (!jumpToElement(raw)) setView("overview", false);
    } else {
      setView("overview", false);
    }
  }

  /* ---------- Catalog Multi-Filter (254 Features) ---------- */
  function applyCatalogFilters() {
    const q = normalize($("#cat-q")?.value || "");
    const cat = $("#cat-cat")?.value || "";
    const phase = $("#cat-phase")?.value || "";
    const worker = $("#cat-worker")?.value || "";
    const dsgvo = $("#cat-dsgvo")?.value || "";
    const onlyPhase1 = $("#preset-phase1")?.getAttribute("aria-pressed") === "true";
    const onlyZeroPii = $("#preset-zero-pii")?.getAttribute("aria-pressed") === "true";
    const hideStop = $("#preset-hide-stop")?.getAttribute("aria-pressed") === "true";

    const rows = $$("#catalog-table tbody tr[data-id]");
    const visibleByCat = new Map();
    let count = 0;

    for (const tr of rows) {
      let ok = true;
      const phases = (tr.dataset.phase || "").split(",");
      if (q && !normalize(tr.textContent).includes(q)) ok = false;
      if (ok && cat && tr.dataset.cat !== cat) ok = false;
      if (ok && phase && !phases.includes(phase)) ok = false;
      if (ok && worker && !(tr.dataset.worker || "").includes(worker)) ok = false;
      if (ok && dsgvo && tr.dataset.dsgvo !== dsgvo) ok = false;
      if (ok && onlyPhase1 && !phases.some((p) => p === "0" || p === "1a" || p === "1b")) ok = false;
      if (ok && onlyZeroPii && tr.dataset.dsgvo !== "none") ok = false;
      if (ok && hideStop && tr.dataset.stopDoing === "true") ok = false;

      tr.hidden = !ok;
      if (ok) {
        count++;
        visibleByCat.set(tr.dataset.cat, (visibleByCat.get(tr.dataset.cat) || 0) + 1);
      }
    }

    $$("#catalog-table tbody tr.group-row").forEach((gr) => {
      gr.hidden = !visibleByCat.get(gr.dataset.catGroup);
    });

    const counter = $("#cat-counter");
    if (counter) counter.textContent = `${count} / ${rows.length} features`;
  }

  function resetCatalogFilters() {
    if ($("#cat-q")) $("#cat-q").value = "";
    ["#cat-cat", "#cat-phase", "#cat-worker", "#cat-dsgvo"].forEach((s) => {
      if ($(s)) $(s).value = "";
    });
    ["#preset-phase1", "#preset-zero-pii", "#preset-hide-stop"].forEach((s) => {
      $(s)?.setAttribute("aria-pressed", "false");
    });
    applyCatalogFilters();
  }

  function initCatalogFilters() {
    ["#cat-cat", "#cat-phase", "#cat-worker", "#cat-dsgvo"].forEach((s) => {
      $(s)?.addEventListener("change", applyCatalogFilters);
    });
    let t = null;
    $("#cat-q")?.addEventListener("input", () => {
      clearTimeout(t);
      t = setTimeout(applyCatalogFilters, 70);
    });
    ["#preset-phase1", "#preset-zero-pii", "#preset-hide-stop"].forEach((s) => {
      $(s)?.addEventListener("click", (e) => {
        const cur = e.currentTarget.getAttribute("aria-pressed") === "true";
        e.currentTarget.setAttribute("aria-pressed", String(!cur));
        applyCatalogFilters();
      });
    });
    $("#cat-reset")?.addEventListener("click", resetCatalogFilters);
    applyCatalogFilters();
  }

  /* ---------- Quick Table Filters ---------- */
  function bindQuickTableFilter(inputSel, tableSel, counterSel) {
    const input = $(inputSel);
    const table = $(tableSel);
    if (!input || !table) return;
    const rows = $$("tbody tr:not(.group-row)", table);
    const run = () => {
      const q = normalize(input.value);
      let vis = 0;
      for (const r of rows) {
        const ok = !q || normalize(r.textContent).includes(q);
        r.hidden = !ok;
        if (ok) vis++;
      }
      if (counterSel && $(counterSel)) $(counterSel).textContent = `${vis} / ${rows.length}`;
    };
    input.addEventListener("input", run);
    run();
  }

  /* ---------- Phase 0 & Phase 1 Progress (localStorage) ---------- */
  function loadProgress() {
    try { return JSON.parse(localStorage.getItem(PROGRESS_KEY) || "{}"); }
    catch { return {}; }
  }
  function saveProgress(data) {
    localStorage.setItem(PROGRESS_KEY, JSON.stringify(data));
  }

  function syncProgressUI() {
    const state = loadProgress();

    const p0Checks = $$("input[data-p0-check]");
    let p0Done = 0;
    for (const cb of p0Checks) {
      const done = Boolean(state[cb.dataset.p0Check]);
      cb.checked = done;
      cb.closest(".check-item")?.setAttribute("data-done", String(done));
      if (done) p0Done++;
    }
    if ($("#p0-counter")) $("#p0-counter").textContent = `${p0Done} / ${p0Checks.length}`;

    const issueIds = new Set();
    let doneIssues = 0;
    for (const cb of $$("input[data-issue-check]")) {
      const id = cb.dataset.issueCheck;
      const done = Boolean(state[id]);
      cb.checked = done;
      const tr = cb.closest("tr");
      if (tr) {
        tr.classList.toggle("is-done", done);
        tr.dataset.done = String(done);
      }
      const card = cb.closest(".issue-card");
      if (card) card.dataset.done = String(done);
      if (!issueIds.has(id)) {
        issueIds.add(id);
        if (done) doneIssues++;
      }
    }

    const total = issueIds.size || 38;
    const pct = Math.round((doneIssues / total) * 100);
    $$("[data-p1-progress-text]").forEach((el) => { el.textContent = `${doneIssues}/${total} (${pct}%)`; });
    $$("[data-p1-progress-bar]").forEach((el) => { el.style.width = `${pct}%`; });
    applyPhase1Filters();
  }

  function applyPhase1Filters() {
    const sub = $("#p1-sub")?.value || "";
    const lane = $("#p1-lane")?.value || "";
    const size = $("#p1-size")?.value || "";
    const status = $("#p1-status")?.value || "";
    const q = normalize($("#p1-q")?.value || "");

    let vis = 0;
    const rows = $$("#p1-issues-table tbody tr[data-issue]");
    for (const tr of rows) {
      let ok = true;
      if (sub && tr.dataset.subphase !== sub) ok = false;
      if (ok && lane && !tr.dataset.lane.includes(lane)) ok = false;
      if (ok && size && tr.dataset.size !== size) ok = false;
      if (ok && status === "todo" && tr.dataset.done === "true") ok = false;
      if (ok && status === "done" && tr.dataset.done !== "true") ok = false;
      if (ok && q && !normalize(tr.textContent).includes(q)) ok = false;
      tr.hidden = !ok;
      if (ok) vis++;
    }
    if ($("#p1-counter")) $("#p1-counter").textContent = `${vis} / ${rows.length} issues`;

    $$("#p1-lane-board .issue-card").forEach((card) => {
      let ok = true;
      if (sub && card.dataset.subphase !== sub) ok = false;
      if (ok && lane && !card.dataset.lane.includes(lane)) ok = false;
      if (ok && size && card.dataset.size !== size) ok = false;
      if (ok && status === "todo" && card.dataset.done === "true") ok = false;
      if (ok && status === "done" && card.dataset.done !== "true") ok = false;
      if (ok && q && !normalize(card.textContent).includes(q)) ok = false;
      card.hidden = !ok;
    });
  }

  function resetPhase1Filters() {
    ["#p1-sub", "#p1-lane", "#p1-size", "#p1-status"].forEach((s) => { if ($(s)) $(s).value = ""; });
    if ($("#p1-q")) $("#p1-q").value = "";
    applyPhase1Filters();
  }

  function initProgress() {
    document.addEventListener("change", (e) => {
      const t = e.target;
      if (t.matches("input[data-p0-check]")) {
        const st = loadProgress();
        st[t.dataset.p0Check] = t.checked;
        saveProgress(st);
        syncProgressUI();
      } else if (t.matches("input[data-issue-check]")) {
        const st = loadProgress();
        st[t.dataset.issueCheck] = t.checked;
        saveProgress(st);
        syncProgressUI();
      }
    });

    ["#p1-sub", "#p1-lane", "#p1-size", "#p1-status"].forEach((s) => {
      $(s)?.addEventListener("change", applyPhase1Filters);
    });
    $("#p1-q")?.addEventListener("input", applyPhase1Filters);
    $("#p1-reset-filters")?.addEventListener("click", resetPhase1Filters);

    $("#p1-mode-list")?.addEventListener("click", () => {
      $("#p1-mode-list").setAttribute("aria-pressed", "true");
      $("#p1-mode-board").setAttribute("aria-pressed", "false");
      $("#p1-list-wrap").hidden = false;
      $("#p1-lane-board").hidden = true;
    });
    $("#p1-mode-board")?.addEventListener("click", () => {
      $("#p1-mode-board").setAttribute("aria-pressed", "true");
      $("#p1-mode-list").setAttribute("aria-pressed", "false");
      $("#p1-list-wrap").hidden = true;
      $("#p1-lane-board").hidden = false;
    });

    $("#p1-export")?.addEventListener("click", () => {
      const blob = new Blob([JSON.stringify(loadProgress(), null, 2)], { type: "application/json" });
      const url = URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = "voley-phase1-progress.json";
      a.click();
      URL.revokeObjectURL(url);
      showToast("Progress exported as JSON");
    });
    $("#p1-clear-progress")?.addEventListener("click", () => {
      if (!confirm("Reset all Phase 0 and Phase 1 checkboxes?")) return;
      saveProgress({});
      syncProgressUI();
      showToast("Progress reset");
    });

    syncProgressUI();
  }

  /* ---------- Global Cmd/Ctrl+K Search ---------- */
  let searchIndex = [];
  let selectedIdx = 0;
  let currentMatches = [];

  function openCmdK() {
    const modal = $("#cmdk-modal");
    if (!modal) return;
    modal.hidden = false;
    const input = $("#cmdk-input");
    input.value = "";
    renderSearchResults("");
    requestAnimationFrame(() => input.focus());
  }

  function closeCmdK() {
    const modal = $("#cmdk-modal");
    if (modal) modal.hidden = true;
  }

  function scoreItem(item, q) {
    if (!q) return 1;
    const idNorm = item._id || "";
    const titleNorm = item._t || "";
    const textNorm = item._x || "";
    if (idNorm === q) return 100;
    if (idNorm.startsWith(q)) return 82;
    if (titleNorm.includes(q)) return 52;
    if (textNorm.includes(q)) return 20;
    const tokens = q.split(/\s+/).filter(Boolean);
    if (tokens.length > 1 && tokens.every((tk) => textNorm.includes(tk))) return 18;
    return 0;
  }

  function renderSearchResults(rawQ) {
    const q = normalize(rawQ.trim());
    const box = $("#cmdk-results");
    if (!box) return;

    const scored = [];
    for (const item of searchIndex) {
      const s = scoreItem(item, q);
      if (s > 0) scored.push({ item, s });
    }
    scored.sort((a, b) => b.s - a.s);
    currentMatches = scored.slice(0, 30).map((x) => x.item);
    selectedIdx = 0;

    if (!currentMatches.length) {
      box.innerHTML = `<div class="cmdk-empty">No results for "${rawQ.replace(/</g, "&lt;")}"</div>`;
      return;
    }

    box.innerHTML = currentMatches
      .map(
        (m, i) => `
      <button type="button" class="cmdk-item" data-idx="${i}" aria-selected="${i === 0}">
        <span class="id-tag">${m.badge}</span>
        <span style="min-width:0">
          <span style="display:block;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis">${m.title}</span>
          <span class="cmdk-item-sub">${m.subtitle}</span>
        </span>
        <span class="pill">${m.kind}</span>
      </button>`
      )
      .join("");

    $$(".cmdk-item", box).forEach((btn) => {
      btn.addEventListener("click", () => selectMatch(Number(btn.dataset.idx)));
    });
  }

  function selectMatch(idx) {
    const m = currentMatches[idx];
    if (!m) return;
    closeCmdK();
    if (m.anchor) {
      history.pushState(null, "", `#${m.anchor}`);
      jumpToElement(m.anchor);
    } else if (m.view) {
      setView(m.view, true);
    }
  }

  function initSearch() {
    try {
      const raw = JSON.parse($("#search-index")?.textContent || "[]");
      searchIndex = raw.map((it) => ({
        ...it,
        _id: normalize(it.badge),
        _t: normalize(it.title),
        _x: normalize(`${it.badge} ${it.title} ${it.subtitle} ${it.keywords || ""}`)
      }));
    } catch {
      searchIndex = [];
    }

    $$("[data-open-search]").forEach((b) => b.addEventListener("click", openCmdK));
    $("#cmdk-modal")?.addEventListener("click", (e) => {
      if (e.target.id === "cmdk-modal") closeCmdK();
    });
    $("#cmdk-input")?.addEventListener("input", (e) => renderSearchResults(e.target.value));

    document.addEventListener("keydown", (e) => {
      const modalOpen = !$("#cmdk-modal")?.hidden;
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        modalOpen ? closeCmdK() : openCmdK();
        return;
      }
      if (!modalOpen && e.key === "/" && !["INPUT", "TEXTAREA", "SELECT"].includes(document.activeElement?.tagName)) {
        e.preventDefault();
        openCmdK();
        return;
      }
      if (!modalOpen) return;

      if (e.key === "Escape") {
        e.preventDefault();
        closeCmdK();
      } else if (e.key === "ArrowDown" && currentMatches.length) {
        e.preventDefault();
        selectedIdx = (selectedIdx + 1) % currentMatches.length;
        updateSelectedCmdK();
      } else if (e.key === "ArrowUp" && currentMatches.length) {
        e.preventDefault();
        selectedIdx = (selectedIdx - 1 + currentMatches.length) % currentMatches.length;
        updateSelectedCmdK();
      } else if (e.key === "Enter" && currentMatches.length) {
        e.preventDefault();
        selectMatch(selectedIdx);
      }
    });
  }

  function updateSelectedCmdK() {
    $$("#cmdk-results .cmdk-item").forEach((el, i) => {
      const active = i === selectedIdx;
      el.setAttribute("aria-selected", String(active));
      if (active) el.scrollIntoView({ block: "nearest" });
    });
  }

  /* ---------- Boot (supports both direct and post-decrypt init) ---------- */
  let booted = false;
  function bootApp() {
    if (booted) return;
    booted = true;
    initTheme();
    initTabs();
    initCatalogFilters();
    initProgress();
    initSearch();

    bindQuickTableFilter("#pains-q", "#pains-table", "#pains-counter");
    bindQuickTableFilter("#pricing-q", "#pricing-table", "#pricing-counter");
    bindQuickTableFilter("#prio-orig-q", "#prio-orig-table", "#prio-orig-counter");

    $("#sources-q")?.addEventListener("input", (e) => {
      const q = normalize(e.target.value);
      $$("#sources-list li").forEach((li) => {
        li.hidden = Boolean(q) && !normalize(li.textContent).includes(q);
      });
    });

    $("#drawer-open")?.addEventListener("click", () => setDrawer(true));
    $("#drawer-backdrop")?.addEventListener("click", () => setDrawer(false));

    $$(".nav-link").forEach((a) => {
      a.addEventListener("click", (e) => {
        e.preventDefault();
        setView(a.dataset.view, true);
      });
    });

    document.addEventListener("click", (e) => {
      const ref = e.target.closest("a.id-ref");
      if (!ref) return;
      const targetId = (ref.getAttribute("href") || "").replace(/^#/, "");
      if (targetId && document.getElementById(targetId)) {
        e.preventDefault();
        history.pushState(null, "", `#${targetId}`);
        jumpToElement(targetId);
      }
    });

    $("#lock-now-btn")?.addEventListener("click", () => {
      sessionStorage.removeItem("voley_unlock_pw");
      location.reload();
    });

    window.addEventListener("hashchange", handleHash);
    handleHash();
  }

  window.initVoleyApp = bootApp;

  document.addEventListener("DOMContentLoaded", () => {
    if (!document.getElementById("encrypted-payload")) {
      bootApp();
    }
  });
})();
