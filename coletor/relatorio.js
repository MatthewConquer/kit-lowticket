"use strict";

const fs = require("node:fs");
const path = require("node:path");

// Pasta de saida portavel, para o consolidado do proprio coletor (o garimpo le o payload que o
// adaptador grava a partir dele, nao estes arquivos).
// Prioridade: 1) BIBLIOTECA_OUTPUT_DIR  2) coletor/saida (ao lado deste script)
function resolveOutputDir() {
  if (process.env.BIBLIOTECA_OUTPUT_DIR) {
    return process.env.BIBLIOTECA_OUTPUT_DIR;
  }
  return path.join(__dirname, "saida");
}

const OUTPUT_DIR = resolveOutputDir();
const REPORT_JSON = path.join(OUTPUT_DIR, "biblioteca.json");
const REPORT_HTML = path.join(OUTPUT_DIR, "biblioteca.html");

function normalizeKeywordsInput(raw) {
  return String(raw || "")
    .split(",")
    .map((part) => part.trim())
    .filter(Boolean);
}

function getDomainKey(dest) {
  try {
    const url = new URL(dest);
    return url.hostname.toLowerCase();
  } catch {
    return "";
  }
}

function normalizeBlockedPageEntry(entry) {
  if (!entry || !entry.type || !entry.value) return null;
  if (entry.type === "domain") return { type: "domain", value: String(entry.value).toLowerCase() };
  if (entry.type === "page") return { type: "page", value: String(entry.value).trim().toLowerCase() };
  return null;
}

function escapeHtml(value) {
  return String(value ?? "").replace(/[&<>"']/g, (char) => {
    return {
      "&": "&amp;",
      "<": "&lt;",
      ">": "&gt;",
      '"': "&quot;",
      "'": "&#39;",
    }[char];
  });
}

function createEmptyReport() {
  return {
    generatedAt: new Date().toISOString(),
    sourceFiles: [],
    keywordOrder: [],
    counts: {},
    total: 0,
    targetPerKeyword: 10,
    blockedAds: [],
    blockedPages: [],
    history: [],
    data: {},
  };
}

function ensureReportShape(report) {
  const base = createEmptyReport();
  const next = Object.assign(base, report || {});
  next.keywordOrder = Array.isArray(next.keywordOrder) ? next.keywordOrder : [];
  next.counts = next.counts && typeof next.counts === "object" ? next.counts : {};
  next.blockedAds = Array.isArray(next.blockedAds) ? next.blockedAds.map(String) : [];
  next.blockedPages = Array.isArray(next.blockedPages)
    ? next.blockedPages
        .map(normalizeBlockedPageEntry)
        .filter(Boolean)
    : [];
  next.history = Array.isArray(next.history) ? next.history : [];
  next.data = next.data && typeof next.data === "object" ? next.data : {};
  next.total = Number(next.total || 0);
  next.targetPerKeyword = Number(next.targetPerKeyword || 10);
  next.sourceFiles = Array.isArray(next.sourceFiles) ? next.sourceFiles : [];
  return next;
}

function loadReport(reportPath = REPORT_JSON) {
  if (!fs.existsSync(reportPath)) return createEmptyReport();
  return ensureReportShape(JSON.parse(fs.readFileSync(reportPath, "utf8")));
}

function saveReport(report, reportPath = REPORT_JSON) {
  fs.mkdirSync(path.dirname(reportPath), { recursive: true });
  fs.writeFileSync(reportPath, JSON.stringify(report, null, 2), "utf8");
}

function isBlockedAd(ad, blockedAds) {
  const ids = Array.isArray(blockedAds) ? blockedAds.map(String) : [];
  return ids.includes(String(ad.id || ""));
}

function isBlockedPage(ad, blockedPages) {
  const blocks = Array.isArray(blockedPages) ? blockedPages : [];
  const domain = getDomainKey(ad.dest || "");
  const page = String(ad.page || "").trim().toLowerCase();
  return blocks.some((entry) => {
    if (entry.type === "domain") return Boolean(domain) && entry.value === domain;
    if (entry.type === "page") return Boolean(page) && entry.value === page;
    return false;
  });
}

function addBlockedPage(report, entry) {
  const next = ensureReportShape(report);
  const normalized = normalizeBlockedPageEntry(entry);
  if (!normalized) return next;
  const exists = next.blockedPages.some(
    (current) => current.type === normalized.type && current.value === normalized.value,
  );
  if (!exists) next.blockedPages.push(normalized);
  return next;
}

function setTargetPerKeyword(report, value) {
  const next = ensureReportShape(report);
  next.targetPerKeyword = Number(value);
  return next;
}

function recomputeCounts(report) {
  const next = ensureReportShape(report);
  next.counts = Object.fromEntries(
    next.keywordOrder.map((keyword) => [keyword, (next.data[keyword] || []).length]),
  );
  next.total = next.keywordOrder.reduce((sum, keyword) => sum + (next.data[keyword] || []).length, 0);
  next.generatedAt = new Date().toISOString();
  return next;
}

function upsertKeywordResults(report, keyword, ads) {
  const next = ensureReportShape(report);
  if (!next.keywordOrder.includes(keyword)) next.keywordOrder.push(keyword);
  next.data[keyword] = Array.isArray(ads) ? ads : [];
  next.history = next.history.filter((entry) => entry.keyword !== keyword);
  next.history.push({
    keyword,
    updatedAt: new Date().toISOString(),
    found: next.data[keyword].length,
    target: next.targetPerKeyword,
  });
  return recomputeCounts(next);
}

function countAdsWithMedia(report) {
  const safeReport = ensureReportShape(report);
  return safeReport.keywordOrder.reduce((sum, keyword) => {
    return sum + (safeReport.data[keyword] || []).filter((ad) => ad.media && ad.media.url).length;
  }, 0);
}

function buildHtml(report) {
  const safeReport = ensureReportShape(report);
  const mediaCount = countAdsWithMedia(safeReport);
  const blockedCount = safeReport.blockedAds.length + safeReport.blockedPages.length;
  const searchOptions = Object.assign(
    { minDays: 0, maxDays: 30, maxPerDomain: 0, maxPerPage: 0, dedupeIdentical: true },
    safeReport.searchOptions || {},
  );
  const embedded = JSON.stringify(safeReport).replace(/</g, "\\u003c");
  return `<!doctype html>
<html lang="pt-BR">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Radar da Biblioteca - Infoprodutos</title>
  <style>
    :root{color-scheme:dark;--bg:#070a0f;--rail:#0d1118;--panel:#121821;--panel2:#171f2b;--panel3:#0b1017;--line:#2b3545;--muted:#8f9bab;--text:#edf2f7;--soft:#cbd5df;--paper:#f7d77d;--mint:#42d392;--coral:#f2644a;--blue:#80bfff;--danger:#ff746c;--radius:8px;--shadow:0 24px 70px rgba(0,0,0,.36);font-family:Aptos,"Segoe UI",ui-sans-serif,system-ui,sans-serif}
    *{box-sizing:border-box}html{background:var(--bg)}body{margin:0;background:radial-gradient(circle at 72% 0%,rgba(247,215,125,.13),transparent 31%),linear-gradient(180deg,#070a0f 0%,#0b1017 46%,#090b10 100%);color:var(--text)}a{color:inherit}.shell{min-height:100vh;display:grid;grid-template-columns:336px minmax(0,1fr)}aside{border-right:1px solid var(--line);background:linear-gradient(180deg,rgba(13,17,24,.98),rgba(8,11,16,.98));height:100vh;position:sticky;top:0;display:flex;flex-direction:column}.brand{padding:22px 20px 18px;border-bottom:1px solid var(--line)}.brand-kicker{display:inline-flex;align-items:center;gap:8px;color:var(--paper);font:700 11px/1 "Cascadia Mono","Consolas",monospace;text-transform:uppercase;letter-spacing:.08em}.brand-kicker:before{content:"";width:9px;height:9px;border-radius:99px;background:var(--mint);box-shadow:0 0 18px rgba(66,211,146,.8)}h1{margin:10px 0 10px;font-family:Bahnschrift,Aptos,"Segoe UI",sans-serif;font-size:24px;line-height:1.05;letter-spacing:0}.brand p{margin:0;color:var(--muted);font-size:13px;line-height:1.45}.stats{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:16px}.stat{border:1px solid var(--line);border-radius:var(--radius);background:linear-gradient(180deg,#141c27,#0d131c);padding:11px}.stat strong{display:block;font:700 23px/1 Bahnschrift,Aptos,sans-serif}.stat span{display:block;color:var(--muted);font-size:11px;margin-top:7px}.tools{padding:12px;border-bottom:1px solid var(--line);display:grid;gap:8px}.search{width:100%;height:40px;border-radius:var(--radius);border:1px solid var(--line);background:#080d14;color:var(--text);padding:0 12px;outline:0}.search:focus{border-color:var(--paper);box-shadow:0 0 0 3px rgba(247,215,125,.12)}.mode{font-size:12px;color:var(--muted);line-height:1.35}.tabs{padding:10px;overflow:auto;display:grid;gap:4px}.tab{width:100%;border:1px solid transparent;border-radius:var(--radius);background:transparent;color:var(--soft);display:flex;justify-content:space-between;align-items:center;gap:12px;padding:9px 10px;cursor:pointer;text-align:left;font-size:13px}.tab:hover{background:#151c27}.tab.active{background:#1f2a37;border-color:rgba(247,215,125,.35);color:white}.badge{min-width:28px;height:22px;display:inline-flex;align-items:center;justify-content:center;border-radius:999px;background:rgba(247,215,125,.12);color:var(--paper);font:700 12px/1 "Cascadia Mono","Consolas",monospace}main{min-width:0}.hero{position:relative;border-bottom:1px solid var(--line);padding:24px 26px 18px;background:linear-gradient(135deg,rgba(18,24,33,.96),rgba(11,16,23,.96));overflow:hidden}.hero:before{content:"";position:absolute;inset:0;background:repeating-linear-gradient(115deg,transparent 0 18px,rgba(247,215,125,.05) 18px 19px);pointer-events:none}.hero-grid{position:relative;display:grid;grid-template-columns:minmax(0,1fr) 400px;gap:22px;align-items:stretch}.hero h2{margin:0;font-family:Bahnschrift,Aptos,sans-serif;font-size:clamp(2rem,3vw,3.2rem);line-height:.95;letter-spacing:0}.hero-copy{margin:12px 0 0;max-width:760px;color:#b9c5d1;font-size:14px;line-height:1.55}.hero-metrics{display:flex;gap:8px;flex-wrap:wrap;margin-top:16px}.metric{border:1px solid rgba(247,215,125,.24);border-radius:999px;background:rgba(7,10,15,.52);padding:8px 10px;color:#f9e8aa;font:700 12px/1 "Cascadia Mono","Consolas",monospace}.command{border:1px solid rgba(247,215,125,.22);border-radius:var(--radius);background:rgba(8,13,20,.82);box-shadow:var(--shadow);padding:14px}.command-title{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-bottom:10px}.command-title strong{font-size:13px}.status-pill{border:1px solid rgba(66,211,146,.35);border-radius:999px;color:#b9f8dc;padding:5px 8px;font:700 11px/1 "Cascadia Mono","Consolas",monospace}.field{display:grid;gap:5px}.field label,.toggle{color:var(--muted);font-size:11px;text-transform:uppercase;letter-spacing:.08em}.field textarea,.field input{width:100%;border:1px solid var(--line);border-radius:var(--radius);background:#080d14;color:var(--text);outline:0;padding:10px 11px;font:13px/1.35 Aptos,"Segoe UI",sans-serif}.field textarea{min-height:78px;resize:vertical}.field textarea:focus,.field input:focus{border-color:var(--paper);box-shadow:0 0 0 3px rgba(247,215,125,.11)}.form-grid{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:8px;margin-top:8px}.toggle-row{display:flex;align-items:center;justify-content:space-between;gap:10px;margin-top:10px}.toggle input{accent-color:var(--paper)}.run-row{display:flex;align-items:center;gap:10px;margin-top:12px}.btn{display:inline-flex;align-items:center;justify-content:center;min-height:36px;border:1px solid var(--line);border-radius:var(--radius);background:var(--panel2);color:var(--text);text-decoration:none;font-size:12px;font-weight:800;padding:0 11px;cursor:pointer;white-space:nowrap}.btn.primary{background:linear-gradient(135deg,#f7d77d,#e59f35);border-color:#f7d77d;color:#1a1206}.btn.danger{background:#2b1416;border-color:#7f2721;color:#ffd2ce}.btn[disabled]{opacity:.58;cursor:not-allowed}.job{min-height:18px;color:var(--muted);font-size:12px;line-height:1.35}.topbar{min-height:78px;border-bottom:1px solid var(--line);background:rgba(7,10,15,.9);position:sticky;top:0;z-index:2;backdrop-filter:blur(10px);display:flex;align-items:center;justify-content:space-between;gap:20px;padding:16px 24px}.title h3{margin:0;font-family:Bahnschrift,Aptos,sans-serif;font-size:24px;line-height:1.05;letter-spacing:0}.title p{margin:7px 0 0;color:var(--muted);font-size:13px}.filters{display:flex;align-items:center;gap:8px;flex-wrap:wrap;justify-content:flex-end}.chip{border:1px solid var(--line);border-radius:999px;color:var(--soft);background:var(--panel);padding:7px 10px;font-size:12px}.chip.good{border-color:rgba(66,211,146,.45);color:#b9f8dc}.chip.warn{border-color:rgba(247,215,125,.5);color:#ffe8a2}.content{padding:22px 24px 44px}.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:16px;align-items:start}.card{border:1px solid var(--line);border-radius:var(--radius);background:linear-gradient(180deg,#131a24,#0c1118);min-width:0;overflow:hidden;box-shadow:0 18px 40px rgba(0,0,0,.22)}.media-frame{aspect-ratio:9/16;height:auto;background:#000;border-bottom:1px solid var(--line);display:flex;align-items:center;justify-content:center;overflow:hidden;position:relative}.media-frame img,.media-frame video{width:100%;height:100%;object-fit:contain;display:block;background:#000}.media-frame video{background:#000}.media-empty{background:linear-gradient(135deg,rgba(247,215,125,.08),rgba(128,191,255,.06));color:var(--muted);text-align:center;padding:18px}.media-empty strong{display:block;color:var(--soft);font-size:13px;margin-bottom:5px}.media-empty span{font-size:12px}.media-tag{position:absolute;left:10px;top:10px;border-radius:999px;background:rgba(7,10,15,.82);border:1px solid rgba(247,215,125,.35);color:#ffe8a2;padding:6px 8px;font:800 11px/1 "Cascadia Mono","Consolas",monospace}.card-head{display:flex;align-items:flex-start;justify-content:space-between;gap:14px;padding:14px 14px 10px;border-bottom:1px solid rgba(43,53,69,.75)}.page{min-width:0}.page strong{display:block;font-size:15px;line-height:1.25;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.page span{display:block;margin-top:5px;color:var(--muted);font-size:12px}.age{white-space:nowrap;border-radius:999px;background:rgba(66,211,146,.11);color:#b9f8dc;border:1px solid rgba(66,211,146,.34);padding:5px 8px;font:800 12px/1 "Cascadia Mono","Consolas",monospace}.copy{padding:12px 14px 0;color:var(--soft);font-size:13px;line-height:1.5;max-height:154px;overflow:auto;white-space:pre-wrap}.dest{margin:12px 14px;border:1px solid var(--line);border-radius:var(--radius);background:#080d14;padding:10px;min-height:55px}.dest span{display:block;color:var(--muted);font-size:11px;text-transform:uppercase;letter-spacing:.08em;margin-bottom:6px}.dest a{display:block;color:#a9d4ff;font-size:13px;line-height:1.35;overflow-wrap:anywhere;text-decoration:none}.actions{display:flex;gap:8px;flex-wrap:wrap;padding:0 14px 14px}.empty{grid-column:1/-1;border:1px dashed var(--line);border-radius:var(--radius);padding:36px;color:var(--muted);text-align:center;background:rgba(18,24,33,.45)}.notice{position:fixed;right:16px;bottom:16px;padding:10px 14px;border-radius:8px;background:#132235;border:1px solid #2b4d77;color:#dbeafe;font-size:12px;max-width:340px;z-index:20}.notice.error{background:#2a1317;border-color:#7f1d1d;color:#fecaca}@media(max-width:1160px){.hero-grid{grid-template-columns:1fr}}@media(max-width:820px){.shell{grid-template-columns:1fr}aside{position:relative;height:auto}.tabs{max-height:280px}.topbar{position:relative;align-items:flex-start;flex-direction:column}.hero{padding:20px 16px}.content{padding:16px}.form-grid{grid-template-columns:1fr 1fr}.grid{grid-template-columns:1fr}}@media(max-width:520px){.form-grid{grid-template-columns:1fr}.run-row{align-items:stretch;flex-direction:column}.btn{width:100%}}
  </style>
</head>
<body>
  <div class="shell">
    <aside>
      <div class="brand">
        <div class="brand-kicker">Ads Library</div>
        <h1>Radar de Infoprodutos</h1>
        <p>Coleta direta da Meta Ads Library, filtrada para ofertas digitais com destino em site ou checkout.</p>
        <div class="stats">
          <div class="stat"><strong>${safeReport.keywordOrder.length}</strong><span>palavras-chave</span></div>
          <div class="stat"><strong>${safeReport.total}</strong><span>anuncios</span></div>
          <div class="stat"><strong>${mediaCount}</strong><span>com midia</span></div>
          <div class="stat"><strong>${blockedCount}</strong><span>bloqueios</span></div>
        </div>
      </div>
      <div class="tools">
        <input id="search" class="search" placeholder="Filtrar palavra-chave">
        <div id="mode" class="mode"></div>
      </div>
      <nav id="tabs" class="tabs"></nav>
    </aside>
    <main>
      <section class="hero">
        <div class="hero-grid">
          <div>
            <div class="brand-kicker">Painel de coleta local</div>
            <h2>Biblioteca de anuncios, sem API e com midia no card.</h2>
            <p class="hero-copy">Digite uma ou mais palavras-chave, defina quantidade e filtros. O servidor local abre a Biblioteca, coleta anuncios ativos no Brasil, salva no JSON e atualiza este HTML.</p>
            <div class="hero-metrics">
              <span class="metric">Target ${safeReport.targetPerKeyword}/keyword</span>
              <span class="metric">Janela ${searchOptions.minDays}-${searchOptions.maxDays}d</span>
              <span class="metric">${mediaCount}/${safeReport.total} com midia</span>
            </div>
          </div>
          <form id="searchForm" class="command">
            <div class="command-title"><strong>Nova coleta</strong><span id="serverPill" class="status-pill">local</span></div>
            <div class="field">
              <label for="keywordsInput">Palavras-chave</label>
              <textarea id="keywordsInput" placeholder="Ex: pdf para imprimir, material pronto para imprimir"></textarea>
            </div>
            <div class="form-grid">
              <div class="field"><label for="targetInput">Anuncios</label><input id="targetInput" type="number" min="1" max="100" value="${safeReport.targetPerKeyword}"></div>
              <div class="field"><label for="minDaysInput">Dias min.</label><input id="minDaysInput" type="number" min="0" value="${searchOptions.minDays}"></div>
              <div class="field"><label for="maxDaysInput">Dias max.</label><input id="maxDaysInput" type="number" min="1" value="${searchOptions.maxDays}"></div>
              <div class="field"><label for="maxDomainInput">Max/domain</label><input id="maxDomainInput" type="number" min="0" value="${searchOptions.maxPerDomain}"></div>
              <div class="field"><label for="maxPageInput">Max/pagina</label><input id="maxPageInput" type="number" min="0" value="${searchOptions.maxPerPage}"></div>
            </div>
            <div class="toggle-row">
              <label class="toggle"><input id="dedupeInput" type="checkbox" ${searchOptions.dedupeIdentical ? "checked" : ""}> remover copies identicas</label>
            </div>
            <div class="run-row">
              <button id="runButton" class="btn primary" type="submit">Buscar anuncios</button>
              <div id="jobStatus" class="job"></div>
            </div>
          </form>
        </div>
      </section>
      <header class="topbar">
        <div class="title"><h3 id="currentTitle"></h3><p id="currentMeta"></p></div>
        <div class="filters">
          <span class="chip good">Ativos</span>
          <span class="chip good">BR</span>
          <span class="chip good">${searchOptions.maxDays} dias max.</span>
          <span class="chip">Destino site/checkout</span>
          <span class="chip warn">Midia em novas coletas</span>
        </div>
      </header>
      <section class="content"><div id="cards" class="grid"></div></section>
    </main>
  </div>
  <script>
    const REPORT = ${embedded};
    const REVIEW_MODE = location.protocol !== "file:";
    const tabsEl = document.getElementById("tabs");
    const cardsEl = document.getElementById("cards");
    const searchEl = document.getElementById("search");
    const formEl = document.getElementById("searchForm");
    const keywordsInput = document.getElementById("keywordsInput");
    const targetInput = document.getElementById("targetInput");
    const minDaysInput = document.getElementById("minDaysInput");
    const maxDaysInput = document.getElementById("maxDaysInput");
    const maxDomainInput = document.getElementById("maxDomainInput");
    const maxPageInput = document.getElementById("maxPageInput");
    const dedupeInput = document.getElementById("dedupeInput");
    const runButton = document.getElementById("runButton");
    const jobStatus = document.getElementById("jobStatus");
    const serverPill = document.getElementById("serverPill");
    const titleEl = document.getElementById("currentTitle");
    const metaEl = document.getElementById("currentMeta");
    const modeEl = document.getElementById("mode");
    let current = REPORT.keywordOrder.find((keyword) => {
      return (REPORT.data[keyword] || []).some((ad) => ad.media && ad.media.url);
    }) || REPORT.keywordOrder[0] || "";

    function esc(value) {
      return String(value ?? "").replace(/[&<>"']/g, (char) => ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;"
      }[char]));
    }

    modeEl.textContent = REVIEW_MODE
      ? "Servidor ativo: buscar e excluir persistem no JSON"
      : "Modo arquivo: abra em http://127.0.0.1:3017 para buscar/excluir";
    serverPill.textContent = REVIEW_MODE ? "servidor ativo" : "somente leitura";
    if (!REVIEW_MODE) runButton.disabled = true;

    function toast(message, isError) {
      const el = document.createElement("div");
      el.className = "notice" + (isError ? " error" : "");
      el.textContent = message;
      document.body.appendChild(el);
      setTimeout(() => el.remove(), 3200);
    }

    function countMedia(ads) {
      return ads.filter((ad) => ad.media && ad.media.url).length;
    }

    async function requestRemoval(action) {
      if (!REVIEW_MODE) {
        toast("Abra o HTML pelo servidor local de revisao para excluir.", true);
        return;
      }
      const response = await fetch("/api/remove", {
        method: "POST",
        headers: { "content-type": "application/json" },
        body: JSON.stringify(action)
      });
      if (!response.ok) {
        const text = await response.text();
        throw new Error(text || "Falha ao remover");
      }
      const payload = await response.json();
      window.location.reload();
      return payload;
    }

    function renderTabs() {
      const q = searchEl.value.trim().toLowerCase();
      tabsEl.innerHTML = REPORT.keywordOrder
        .filter((keyword) => !q || keyword.toLowerCase().includes(q))
        .map((keyword) => '<button class="tab ' + (keyword === current ? 'active' : '') + '" data-keyword="' + esc(keyword) + '"><span>' + esc(keyword) + '</span><span class="badge">' + (REPORT.counts[keyword] || 0) + '</span></button>')
        .join("");
      tabsEl.querySelectorAll(".tab").forEach((button) => {
        button.addEventListener("click", () => {
          current = button.dataset.keyword;
          render();
        });
      });
    }

    function renderMedia(ad) {
      const media = ad.media || {};
      if (!media.url) {
        return '<div class="media-frame media-empty"><div><strong>Midia ainda nao indexada</strong><span>Recole este termo para preencher imagem ou video.</span></div></div>';
      }
      const tag = '<span class="media-tag">' + esc(media.type === 'video' ? 'VIDEO' : 'IMAGEM') + '</span>';
      if (media.type === 'video') {
        const poster = media.poster ? ' poster="' + esc(media.poster) + '"' : '';
        return '<div class="media-frame">' + tag + '<video src="' + esc(media.url) + '"' + poster + ' controls muted preload="metadata" referrerpolicy="no-referrer"></video></div>';
      }
      return '<div class="media-frame">' + tag + '<img src="' + esc(media.url) + '" alt="Midia do anuncio" loading="lazy" referrerpolicy="no-referrer"></div>';
    }

    function renderCards() {
      const ads = REPORT.data[current] || [];
      titleEl.textContent = current || "Sem abas";
      metaEl.textContent = ads.length + " anuncios salvos. " + countMedia(ads) + " com midia indexada. Target: " + REPORT.targetPerKeyword + ".";
      if (!ads.length) {
        cardsEl.innerHTML = '<div class="empty">Nenhum anuncio salvo para esta aba.</div>';
        return;
      }
      cardsEl.innerHTML = ads.map((ad) => {
        const dest = ad.dest || "";
        const label = ad.destText || dest || "Destino nao extraido";
        const reviewButtons =
          '<button class="btn danger" data-remove-ad="' + esc(ad.id) + '">Excluir anuncio</button>' +
          '<button class="btn danger" data-remove-page="' + esc(ad.page || "") + '" data-remove-domain="' + esc(dest) + '">Excluir pagina</button>';
        return '<article class="card">' +
          renderMedia(ad) +
          '<div class="card-head"><div class="page"><strong>' + esc(ad.page || "Pagina sem nome") + '</strong><span>ID ' + esc(ad.id || "-") + ' | ' + esc(ad.startDateText || "-") + '</span></div><div class="age">' + esc(ad.days ?? "-") + 'd</div></div>' +
          '<div class="copy">' + esc(ad.text || "") + '</div>' +
          '<div class="dest"><span>Destino</span>' + (dest ? '<a href="' + esc(dest) + '" target="_blank" rel="noopener">' + esc(label) + '</a>' : '<a>' + esc(label) + '</a>') + '</div>' +
          '<div class="actions"><a class="btn primary" href="' + esc(ad.library || "#") + '" target="_blank" rel="noopener">Abrir anuncio</a>' +
          (dest ? '<a class="btn" href="' + esc(dest) + '" target="_blank" rel="noopener">Abrir destino</a>' : "") +
          reviewButtons +
          '</div></article>';
      }).join("");

      cardsEl.querySelectorAll("[data-remove-ad]").forEach((button) => {
        button.addEventListener("click", async () => {
          button.disabled = true;
          try {
            await requestRemoval({ mode: "ad", id: button.dataset.removeAd });
          } catch (error) {
            button.disabled = false;
            toast(error.message || "Falha ao remover anuncio.", true);
          }
        });
      });

      cardsEl.querySelectorAll("[data-remove-page]").forEach((button) => {
        button.addEventListener("click", async () => {
          button.disabled = true;
          const rawDomain = button.dataset.removeDomain || "";
          let domain = "";
          if (rawDomain) {
            try { domain = new URL(rawDomain).hostname.toLowerCase(); } catch {}
          }
          const action = domain
            ? { mode: "domain", value: domain }
            : { mode: "page", value: button.dataset.removePage };
          try {
            await requestRemoval(action);
          } catch (error) {
            button.disabled = false;
            toast(error.message || "Falha ao remover pagina.", true);
          }
        });
      });
    }

    function render() {
      renderTabs();
      renderCards();
    }

    searchEl.addEventListener("input", renderTabs);
    formEl.addEventListener("submit", async (event) => {
      event.preventDefault();
      if (!REVIEW_MODE) {
        toast("Busca local precisa do servidor em http://127.0.0.1:3017.", true);
        return;
      }
      const keywords = keywordsInput.value.trim();
      if (!keywords) {
        toast("Digite pelo menos uma palavra-chave.", true);
        return;
      }
      runButton.disabled = true;
      jobStatus.textContent = "Coletando na Biblioteca. Pode demorar alguns minutos.";
      try {
        const response = await fetch("/api/search", {
          method: "POST",
          headers: { "content-type": "application/json" },
          body: JSON.stringify({
            keywords,
            target: Number(targetInput.value || 10),
            minDays: Number(minDaysInput.value || 0),
            maxDays: Number(maxDaysInput.value || 30),
            maxPerDomain: Number(maxDomainInput.value || 0),
            maxPerPage: Number(maxPageInput.value || 0),
            dedupeIdentical: dedupeInput.checked
          })
        });
        const payload = await response.json();
        if (!response.ok || !payload.ok) throw new Error(payload.error || "Falha na coleta");
        jobStatus.textContent = "Coleta finalizada. Recarregando...";
        window.location.reload();
      } catch (error) {
        runButton.disabled = false;
        jobStatus.textContent = "";
        toast(error.message || "Falha ao buscar anuncios.", true);
      }
    });
    render();
  </script>
</body>
</html>`;
}

module.exports = {
  OUTPUT_DIR,
  REPORT_JSON,
  REPORT_HTML,
  normalizeKeywordsInput,
  getDomainKey,
  createEmptyReport,
  ensureReportShape,
  loadReport,
  saveReport,
  isBlockedAd,
  isBlockedPage,
  setTargetPerKeyword,
  recomputeCounts,
  upsertKeywordResults,
  addBlockedPage,
  countAdsWithMedia,
  buildHtml,
  escapeHtml,
};
