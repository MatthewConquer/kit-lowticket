"use strict";

// Coletor da Biblioteca de Anuncios da Meta (coleta direta, sem servico de terceiro).
//
//   node coletor/coletar.js --keywords "emagrecimento, receita fit" --target 25
//
// Flags: --keywords (lista separada por virgula), --target (anuncios por palavra-chave),
// --min-days / --max-days (janela de dias no ar), --dominio (dominio conhecido entra sem passar
// pela heuristica de infoproduto), --max-per-domain, --max-per-page, --dedupe-identical.
//
// Dependencia: playwright-core (rode "npm install" dentro de coletor/) e um Chrome/Chromium no
// sistema (ou CHROME_PATH apontando para o executavel).
//
// Saida: o consolidado do coletor em coletor/saida/biblioteca.{json,html}, ou na pasta de
// BIBLIOTECA_OUTPUT_DIR. Quem transforma isso no payload do garimpo e o garimpo/fonte_meta.py.

const fs = require("node:fs");
const path = require("node:path");
const {
  REPORT_JSON,
  REPORT_HTML,
  loadReport,
  saveReport,
  buildHtml,
  normalizeKeywordsInput,
  getDomainKey,
  setTargetPerKeyword,
  upsertKeywordResults,
  isBlockedAd,
  isBlockedPage,
} = require("./relatorio.js");

function resolvePlaywright() {
  // 1) variavel de ambiente apontando pra um node_modules especifico
  // 2) playwright-core / playwright instalados no proprio projeto ou globalmente (require padrao)
  // 3) caminhos relativos ao projeto
  const candidates = [
    process.env.PLAYWRIGHT_CORE_PATH,
    "playwright-core",
    "playwright",
    path.join(process.cwd(), "node_modules", "playwright-core"),
    path.join(__dirname, "node_modules", "playwright-core"),
  ].filter(Boolean);
  for (const candidate of candidates) {
    try {
      return require(candidate);
    } catch {}
  }
  throw new Error(
    'playwright-core nao encontrado. Rode "npm install playwright-core" dentro da pasta da skill.'
  );
}

// Carregamento preguicoso: o Playwright so e exigido na hora de coletar.
// Assim os testes, o app de revisao e a importacao do modulo nao quebram sem ele.
let _chromium = null;
function getChromium() {
  if (!_chromium) {
    _chromium = resolvePlaywright().chromium;
  }
  return _chromium;
}

// Localiza o Chrome instalado automaticamente.
// Prioridade: env CHROME_PATH -> locais comuns do Windows -> Chromium do proprio Playwright (null).
function resolveChromePath() {
  if (process.env.CHROME_PATH && fs.existsSync(process.env.CHROME_PATH)) {
    return process.env.CHROME_PATH;
  }
  const home = process.env.USERPROFILE || process.env.HOME || "";
  const winCandidates = [
    "C:/Program Files/Google/Chrome/Application/chrome.exe",
    "C:/Program Files (x86)/Google/Chrome/Application/chrome.exe",
    home ? path.join(home, "AppData/Local/Google/Chrome/Application/chrome.exe") : "",
    // Edge tambem e Chromium e funciona como fallback
    "C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe",
    "C:/Program Files/Microsoft/Edge/Application/msedge.exe",
  ].filter(Boolean);
  for (const candidate of winCandidates) {
    try {
      if (fs.existsSync(candidate)) return candidate;
    } catch {}
  }
  // Se nada for achado, retorna null -> usa o Chromium embutido do Playwright
  return null;
}

const CHROME = resolveChromePath();

// Forca a Biblioteca pelo IPv4. Em maquina dual-stack o Chrome prefere IPv6, e a Meta limita o
// IPv6 pelo /64 inteiro: a busca trava ou volta "0 anuncios". Resolver o A-record e cravar o
// host nele (--host-resolver-rules) faz a conexao sair pela pilha v4; SNI e certificado seguem
// pelo nome, entao o HTTPS valida normal. Desligar: BIBLIOTECA_IPV6=1.
const IPV4_HOSTS = ["www.facebook.com", "facebook.com", "web.facebook.com", "m.facebook.com"];

async function resolveIpv4Rules(hosts = IPV4_HOSTS, resolve4 = require("node:dns").promises.resolve4) {
  if (process.env.BIBLIOTECA_IPV6 === "1") return "";
  const rules = [];
  for (const host of hosts) {
    try {
      const ips = await resolve4(host);
      if (ips && ips[0]) rules.push(`MAP ${host} ${ips[0]}`);
    } catch {}
  }
  return rules.join(",");
}
const DEFAULT_MAX_DAYS = 30;
const MAX_SCROLLS = 170;

function getArg(argv, flag, fallback = "") {
  const index = argv.indexOf(flag);
  return index >= 0 && argv[index + 1] ? argv[index + 1] : fallback;
}

function parseInteger(value, fallback) {
  const parsed = Number(value);
  return Number.isInteger(parsed) ? parsed : fallback;
}

function parseArgs(argv) {
  const keywordsRaw = getArg(argv, "--keywords");
  const targetRaw = getArg(argv, "--target");
  if (!keywordsRaw) {
    throw new Error('Use --keywords "kw1, kw2"');
  }
  if (!targetRaw) {
    throw new Error('Use --target "10"');
  }
  return normalizeSearchOptions({
    keywords: keywordsRaw,
    target: targetRaw,
    minDays: getArg(argv, "--min-days", "0"),
    maxDays: getArg(argv, "--max-days", String(DEFAULT_MAX_DAYS)),
    // Dominio conhecido: o anuncio que aponta para ele entra sem passar pela heuristica de
    // infoproduto, que e feita para garimpo e derruba coleta dirigida.
    dominio: getArg(argv, "--dominio", ""),
    maxPerDomain: getArg(argv, "--max-per-domain", "0"),
    maxPerPage: getArg(argv, "--max-per-page", "0"),
    dedupeIdentical: getArg(argv, "--dedupe-identical", "true") !== "false",
  });
}

function normalizeSearchOptions(raw) {
  const keywords = Array.isArray(raw.keywords)
    ? raw.keywords.map((keyword) => String(keyword).trim()).filter(Boolean)
    : normalizeKeywordsInput(String(raw.keywords || "").replace(/\n/g, ","));
  const dominio = String(raw.dominio || "").trim().toLowerCase();
  const target = parseInteger(raw.target, 10);
  const minDays = Math.max(0, parseInteger(raw.minDays, 0));
  const maxDays = Math.max(minDays, parseInteger(raw.maxDays, DEFAULT_MAX_DAYS));
  const maxPerDomain = Math.max(0, parseInteger(raw.maxPerDomain, 0));
  const maxPerPage = Math.max(0, parseInteger(raw.maxPerPage, 0));
  if (!keywords.length) throw new Error("Nenhuma keyword valida recebida.");
  if (!Number.isInteger(target) || target <= 0) {
    throw new Error("O target precisa ser um inteiro positivo.");
  }
  return {
    keywords,
    target,
    dominio,
    minDays,
    maxDays,
    maxPerDomain,
    maxPerPage,
    dedupeIdentical: raw.dedupeIdentical !== false && raw.dedupeIdentical !== "false",
  };
}

function normalizeText(text) {
  return String(text || "")
    .normalize("NFD")
    .replace(/[̀-ͯ]/g, "")
    .toLowerCase();
}

function includesAny(text, list) {
  const normalized = normalizeText(text);
  return list.some((item) => normalized.includes(normalizeText(item)));
}

function decodeDest(rawHref) {
  if (!rawHref) return "";
  try {
    const url = new URL(rawHref);
    if (url.hostname.includes("facebook.com") && url.pathname.includes("/l.php")) {
      return decodeURIComponent(url.searchParams.get("u") || rawHref);
    }
    return rawHref;
  } catch {
    return rawHref;
  }
}

function isMetaOrChatDestination(dest) {
  const normalized = normalizeText(dest);
  return [
    "facebook.com/",
    "m.facebook.com/",
    "instagram.com",
    "api.whatsapp.com",
    "whatsapp.com",
    "wa.me",
  ].some((item) => normalized.includes(item));
}

function parsePtDate(text) {
  const match = String(text || "").match(/(\d{1,2}) de ([a-zç]+) de (\d{4})/i);
  if (!match) return null;
  const months = {
    jan: 0, janeiro: 0,
    fev: 1, fevereiro: 1,
    mar: 2, marco: 2, "março": 2,
    abr: 3, abril: 3,
    mai: 4, maio: 4,
    jun: 5, junho: 5,
    jul: 6, julho: 6,
    ago: 7, agosto: 7,
    set: 8, setembro: 8,
    out: 9, outubro: 9,
    nov: 10, novembro: 10,
    dez: 11, dezembro: 11,
  };
  const month = months[normalizeText(match[2])];
  if (month === undefined) return null;
  return new Date(Number(match[3]), month, Number(match[1]));
}

function diffDays(date) {
  return Math.floor((Date.now() - date.getTime()) / 86400000);
}

function normalizeMedia(media) {
  if (!media || !media.url || !/^https?:\/\//.test(String(media.url))) return null;
  const type = media.type === "video" ? "video" : "image";
  return {
    type,
    url: String(media.url),
    poster: media.poster && /^https?:\/\//.test(String(media.poster)) ? String(media.poster) : "",
    thumbnail: media.thumbnail && /^https?:\/\//.test(String(media.thumbnail)) ? String(media.thumbnail) : "",
    source: media.source || "ads-library",
  };
}

function normalizeAd(raw, keyword) {
  const lines = String(raw.text || "")
    .split("\n")
    .map((line) => line.trim())
    .filter(Boolean);
  const startLine = lines.find((line) => line.includes("Veiculação iniciada em")) || "";
  const startDateText = startLine.replace("Veiculação iniciada em", "").trim();
  const parsedDate = parsePtDate(startDateText);
  const days = parsedDate ? diffDays(parsedDate) : 9999;
  const sponsoredIndex = lines.indexOf("Patrocinado");
  const page = sponsoredIndex > 0 ? lines[sponsoredIndex - 1] : "Anunciante";
  const links = Array.isArray(raw.links) ? raw.links : [];
  const resolved = links
    .map((link) => ({ text: String(link.text || "").trim(), dest: decodeDest(link.href || "") }))
    .find((link) => /^https?:\/\//.test(link.dest) && !isMetaOrChatDestination(link.dest));
  const text = (sponsoredIndex >= 0 ? lines.slice(sponsoredIndex + 1) : lines)
    .join("\n")
    .replace(/Abrir menu suspenso/g, "")
    .replace(/Ver detalhes do anúncio/g, "")
    .replace(/Ver resumo/g, "")
    .trim();
  return {
    keyword,
    id: String(raw.id || ""),
    page,
    startDateText,
    days,
    text,
    dest: resolved ? resolved.dest : "",
    destText: resolved ? resolved.text : "",
    library: `https://www.facebook.com/ads/library/?id=${raw.id}`,
    media: normalizeMedia(raw.media),
  };
}

const BAD_DEST = [
  "instagram.com", "wa.me", "whatsapp.com", "api.whatsapp.com", "linktr.ee", "bio.link",
  "facebook.com/", "m.facebook.com/",
  "beacons.ai", "play.google.com", "apps.apple.com", "itunes.apple.com", "amazon.", "mercadolivre.",
  "shopee.", "magalu.", "magazineluiza.", "shein.", "temu", "aliexpress", "nuvemshop", "shopify.com",
  "/products/", "ifood.", "uber.com", "rappi.", "fb.com/business", "facebook.com/business", "meta.com", ".go.link"
];
const BAD_TEXT = [
  "revenda", "revendedor", "revendedora", "seja consultora", "consignado", "emprestimo", "financiamento",
  "consorcio", "produto físico", "produto fisico", "loja oficial", "baixar app", "baixe o app",
  "com este app", "app para aprender", "supermercado", "concessionaria", "passaporte", "cidadania",
  "seguro viagem", "universidade", "graduação", "graduacao", "pós-graduação", "pos-graduacao",
  "automoveis", "carro", "hotel", "hospedagem", "streaming", "incorporadora", "imóvel", "imovel",
  "banco digital", "investimentos", "apple tv", "posto petrobras", "mercado pago", "whatsapp",
  "api.whatsapp", "enviar mensagem", "link da bio", "clique no link da bio", "me chame no whatsapp",
  "me chama no whatsapp", "chama no whatsapp", "comente eu quero", "comenta eu quero"
];
// O host da CDN da Meta, que e a plataforma que este coletor le. Fica NOMEADO porque o
// conferente colhe a permissao de host de quem FALA com ele, e um host solto no meio de
// uma comparacao nao se distingue de um host de oferta de terceiro.
const CDN_META_HOST = "static.xx.fbcdn.net";

const STRONG_SIGNALS = [
  "hotmart", "kiwify", "monetizze", "eduzz", "perfectpay", "pagtrust", "pay.hotmart", "pay.kiwify",
  "pay.cakto", "cakto", "vercel.app", "lovable", "pages.dev", "inlead", "typebot", "checkout", "vsl",
  "aula gratuita", "aula exclusiva", "garanta seu acesso", "acesso imediato", "curso", "mini curso",
  "minicurso", "treinamento", "masterclass", "workshop", "mentoria", "ebook", "e-book", "apostila",
  "método", "metodo", "protocolo", "pdf", "material completo", "arquivos prontos", "pronto para imprimir"
];
const WEAK_SIGNALS = [
  "planilha", "checklist", "templates", "template", "pack", "receitas", "desafio", "mapa mental",
  "mapas mentais", "áudio guia", "audio guia", "guia completo", "passo a passo", "material pronto para imprimir"
];
const COMMERCIAL_SIGNALS = [
  "aprenda", "descubra como", "por apenas", "preço especial", "preco especial", "garantia", "alunos",
  "alunas", "do zero", "para iniciantes", "renda extra", "aula", "acesso", "método", "metodo",
  "download", "baixar", "imprimir", "resultado", "vitalicio", "vitalício"
];

function isCandidateInfoproduct(ad) {
  const joined = `${ad.page} ${ad.text} ${ad.destText} ${ad.dest}`;
  if (!/^https?:\/\//.test(ad.dest || "")) return false;
  if (BAD_DEST.some((item) => normalizeText(ad.dest).includes(normalizeText(item)))) return false;
  if (includesAny(joined, BAD_TEXT)) return false;
  if (includesAny(joined, STRONG_SIGNALS)) return true;
  return includesAny(joined, WEAK_SIGNALS) && includesAny(joined, COMMERCIAL_SIGNALS);
}

function parseGraphqlChunks(text) {
  const out = [];
  for (const line of String(text || "").split("\n")) {
    const trimmed = line.trim();
    if (!trimmed.startsWith("{")) continue;
    try {
      out.push(JSON.parse(trimmed));
    } catch {}
  }
  if (!out.length) {
    try {
      out.push(JSON.parse(text));
    } catch {}
  }
  return out;
}

function deepFindAds(obj, acc) {
  if (!obj || typeof obj !== "object") return;
  if (Array.isArray(obj)) {
    for (const item of obj) deepFindAds(item, acc);
    return;
  }
  const hasSnapshot = obj.snapshot && typeof obj.snapshot === "object";
  const hasId = obj.ad_archive_id || obj.adArchiveID;
  if (hasSnapshot && hasId) acc.push(obj);
  for (const key of Object.keys(obj)) deepFindAds(obj[key], acc);
}

function extractGraphqlMedia(ad) {
  const snapshot = ad && ad.snapshot ? ad.snapshot : {};
  const video = snapshot.videos && snapshot.videos[0] ? snapshot.videos[0] : {};
  const videoUrl = video.video_hd_url || video.video_sd_url || snapshot.video_hd_url || snapshot.video_sd_url || "";
  const poster = video.video_preview_image_url || snapshot.video_preview_image_url || "";
  const image =
    snapshot.images?.[0]?.original_image_url ||
    snapshot.cards?.[0]?.original_image_url ||
    ad.image_url ||
    "";
  if (videoUrl) {
    return {
      type: "video",
      url: videoUrl,
      poster: poster || image,
      thumbnail: poster || image,
      source: "graphql",
    };
  }
  if (image) {
    return {
      type: "image",
      url: image,
      poster: "",
      thumbnail: image,
      source: "graphql",
    };
  }
  return null;
}

function installMediaIndexer(page, mediaById) {
  const onResponse = async (response) => {
    try {
      if (!/graphql/i.test(response.url())) return;
      const text = await response.text();
      if (!text.includes("snapshot")) return;
      const found = [];
      for (const chunk of parseGraphqlChunks(text)) deepFindAds(chunk, found);
      for (const ad of found) {
        const id = String(ad.ad_archive_id || ad.adArchiveID || "");
        if (!id || mediaById.has(id)) continue;
        const media = normalizeMedia(extractGraphqlMedia(ad));
        if (media) mediaById.set(id, media);
      }
    } catch {}
  };
  page.on("response", onResponse);
  return () => page.off("response", onResponse);
}

async function extractBatch(page) {
  return page.evaluate(() => {
    function cleanMediaUrl(url) {
      const value = String(url || "");
      if (!value || value.startsWith("data:") || value.startsWith("blob:")) return "";
      if (!/^https?:\/\//.test(value)) return "";
      if (value.includes(CDN_META_HOST + "/rsrc.php")) return "";
      return value;
    }

    function readDomMedia(root) {
      const videos = [...root.querySelectorAll("video")]
        .map((video) => ({
          type: "video",
          url: cleanMediaUrl(video.currentSrc || video.src),
          poster: cleanMediaUrl(video.poster),
          thumbnail: cleanMediaUrl(video.poster),
          source: "dom",
        }))
        .filter((item) => item.url || item.poster);
      if (videos.length) {
        const video = videos[0];
        return video.url ? video : { ...video, type: "image", url: video.poster };
      }

      const images = [...root.querySelectorAll("img")]
        .map((img) => ({
          type: "image",
          url: cleanMediaUrl(img.currentSrc || img.src),
          width: img.naturalWidth || img.width || 0,
          height: img.naturalHeight || img.height || 0,
          source: "dom",
        }))
        .filter((img) => img.url && img.width >= 140 && img.height >= 90)
        .sort((a, b) => (b.width * b.height) - (a.width * a.height));
      if (!images.length) return null;
      const image = images[0];
      return { type: "image", url: image.url, poster: "", thumbnail: image.url, source: "dom" };
    }

    const nodes = [...document.querySelectorAll("div")]
      .map((el) => ({ el, text: (el.innerText || "").trim() }))
      .filter((entry) =>
        entry.text.includes("Identificação da biblioteca:") &&
        entry.text.includes("Patrocinado") &&
        entry.text.length > 220 &&
        entry.text.length < 4200
      );
    const dedup = new Map();
    for (const entry of nodes) {
      const id = entry.text.match(/Identificação da biblioteca:\s*(\d+)/)?.[1];
      if (!id) continue;
      const links = [...entry.el.querySelectorAll("a")]
        .map((anchor) => ({ text: (anchor.innerText || "").trim(), href: anchor.href }))
        .filter((anchor) => anchor.href);
      const current = dedup.get(id);
      if (!current || current.text.length < entry.text.length) {
        dedup.set(id, { id, text: entry.text, links, media: readDomMedia(entry.el) });
      }
    }
    return [...dedup.values()];
  });
}

function createLimitState() {
  return {
    domains: new Map(),
    pages: new Map(),
    texts: new Set(),
  };
}

function passesLocalLimits(ad, options, state) {
  if (ad.days < options.minDays) return false;
  if (ad.days > options.maxDays) return false;
  const textKey = normalizeText(`${ad.page}|${ad.text}`).replace(/\s+/g, " ").slice(0, 900);
  const domain = getDomainKey(ad.dest || "");
  const pageKey = normalizeText(ad.page || "");
  if (options.dedupeIdentical) {
    if (state.texts.has(textKey)) return false;
  }
  if (options.maxPerDomain > 0) {
    if (domain) {
      const count = state.domains.get(domain) || 0;
      if (count >= options.maxPerDomain) return false;
    }
  }
  if (options.maxPerPage > 0) {
    if (pageKey) {
      const count = state.pages.get(pageKey) || 0;
      if (count >= options.maxPerPage) return false;
    }
  }
  if (options.dedupeIdentical) state.texts.add(textKey);
  if (options.maxPerDomain > 0 && domain) state.domains.set(domain, (state.domains.get(domain) || 0) + 1);
  if (options.maxPerPage > 0 && pageKey) state.pages.set(pageKey, (state.pages.get(pageKey) || 0) + 1);
  return true;
}

async function collectKeyword(page, keyword, report, searchOptions) {
  const options = typeof searchOptions === "number"
    ? normalizeSearchOptions({ keywords: [keyword], target: searchOptions })
    : normalizeSearchOptions({ ...(searchOptions || {}), keywords: [keyword] });
  const url = `https://www.facebook.com/ads/library/?active_status=active&ad_type=all&country=BR&is_targeted_country=false&media_type=all&q=${encodeURIComponent(keyword)}&search_type=keyword_unordered`;
  const mediaById = new Map();
  const stopIndexingMedia = installMediaIndexer(page, mediaById);
  await page.goto(url, { waitUntil: "domcontentloaded", timeout: 60000 });
  await page.waitForTimeout(6500);
  const approved = new Map();
  const limits = createLimitState();
  for (let i = 0; i < MAX_SCROLLS && approved.size < options.target; i += 1) {
    const batch = await extractBatch(page);
    for (const raw of batch) {
      if (approved.has(String(raw.id))) continue;
      const ad = normalizeAd({ ...raw, media: mediaById.get(String(raw.id)) || raw.media }, keyword);
      if (!ad.id) continue;
      if (isBlockedAd(ad, report.blockedAds)) continue;
      if (isBlockedPage(ad, report.blockedPages)) continue;
      const doDominio = options.dominio
        && String(ad.dest || "").toLowerCase().includes(options.dominio);
      if (!doDominio && !isCandidateInfoproduct(ad)) continue;
      if (!passesLocalLimits(ad, options, limits)) continue;
      approved.set(ad.id, ad);
      if (approved.size >= options.target) break;
    }
    if (approved.size >= options.target) break;
    // JS em vez de mouse.wheel: o pipeline de input do Chrome derruba o renderer nesta
    // pagina, e a rolagem programada nao precisa dele.
    await page.evaluate(() => window.scrollBy(0, 3000));
    await page.waitForTimeout(1300);
  }
  stopIndexingMedia();
  return [...approved.values()].slice(0, options.target);
}

async function runCollection(rawOptions) {
  const options = normalizeSearchOptions(rawOptions);
  let report = loadReport(REPORT_JSON);
  report = setTargetPerKeyword(report, options.target);
  report.searchOptions = {
    minDays: options.minDays,
    maxDays: options.maxDays,
    maxPerDomain: options.maxPerDomain,
    maxPerPage: options.maxPerPage,
    dedupeIdentical: options.dedupeIdentical,
  };
  if (!Array.isArray(report.sourceFiles) || !report.sourceFiles.length) {
    report.sourceFiles = ["biblioteca.json"];
  }
  // A Biblioteca monta um player por card: sem estes argumentos o renderer estoura na
  // rolagem e o Playwright devolve "Target crashed" sem coletar nada.
  const launchOptions = {
    headless: true,
    args: [
      "--disable-gpu",
      "--disable-dev-shm-usage",
      "--disable-background-timer-throttling",
      "--disable-backgrounding-occluded-windows",
      "--disable-renderer-backgrounding",
      "--disable-features=AudioServiceOutOfProcess,MediaRouter",
      "--mute-audio",
    ],
  };
  const ipv4Rules = await resolveIpv4Rules();
  if (ipv4Rules) {
    launchOptions.args.push(`--host-resolver-rules=${ipv4Rules}`);
    console.error(`[biblioteca] rede: IPv4 (${ipv4Rules})`);
  } else {
    console.error("[biblioteca] rede: padrao do sistema (IPv4 nao resolvido ou BIBLIOTECA_IPV6=1)");
  }
  if (CHROME) launchOptions.executablePath = CHROME;
  const browser = await getChromium().launch(launchOptions);
  const page = await browser.newPage({ viewport: { width: 1280, height: 900 }, locale: "pt-BR" });
  // A URL da midia vem do payload do GraphQL, nao do elemento tocando na tela. Baixar video e
  // fonte durante a rolagem so serve para estourar a aba, entao nao se baixa.
  await page.route("**/*", (route) => {
    const tipo = route.request().resourceType();
    if (tipo === "media" || tipo === "font") return route.abort();
    return route.continue();
  });
  const summary = [];
  let next = report;
  for (const keyword of options.keywords) {
    const ads = await collectKeyword(page, keyword, next, options);
    next = upsertKeywordResults(next, keyword, ads);
    summary.push({
      keyword,
      found: ads.length,
      target: options.target,
      withMedia: ads.filter((ad) => ad.media && ad.media.url).length,
    });
  }
  await browser.close();
  saveReport(next, REPORT_JSON);
  fs.writeFileSync(REPORT_HTML, buildHtml(next), "utf8");
  return { reportJson: REPORT_JSON, reportHtml: REPORT_HTML, summary, report: next };
}

async function main() {
  const result = await runCollection(parseArgs(process.argv));
  console.log(JSON.stringify(result, null, 2));
}

if (require.main === module) {
  main().catch((error) => {
    console.error(error && error.stack ? error.stack : String(error));
    process.exit(1);
  });
}

module.exports = {
  parseArgs,
  normalizeSearchOptions,
  normalizeAd,
  normalizeMedia,
  isCandidateInfoproduct,
  collectKeyword,
  runCollection,
  resolveIpv4Rules,
};
