"use strict";

const fs = require("node:fs");
const {
  REPORT_JSON,
  REPORT_HTML,
  loadReport,
  saveReport,
  buildHtml,
  recomputeCounts,
  addBlockedPage,
  getDomainKey,
} = require("./relatorio.js");

function applyRemoval(report, action) {
  const next = JSON.parse(JSON.stringify(report));
  if (!Array.isArray(next.blockedAds)) next.blockedAds = [];
  if (!Array.isArray(next.blockedPages)) next.blockedPages = [];

  if (action.mode === "ad") {
    const id = String(action.id || "");
    if (!id) throw new Error("Missing ad id.");
    if (!next.blockedAds.includes(id)) next.blockedAds.push(id);
    for (const keyword of next.keywordOrder || []) {
      next.data[keyword] = (next.data[keyword] || []).filter((ad) => String(ad.id) !== id);
    }
    return recomputeCounts(next);
  }

  if (action.mode === "domain") {
    const value = String(action.value || "").toLowerCase();
    if (!value) throw new Error("Missing domain value.");
    const withBlock = addBlockedPage(next, { type: "domain", value });
    for (const keyword of withBlock.keywordOrder || []) {
      withBlock.data[keyword] = (withBlock.data[keyword] || []).filter((ad) => getDomainKey(ad.dest || "") !== value);
    }
    return recomputeCounts(withBlock);
  }

  if (action.mode === "page") {
    const value = String(action.value || "").trim().toLowerCase();
    if (!value) throw new Error("Missing page value.");
    const withBlock = addBlockedPage(next, { type: "page", value });
    for (const keyword of withBlock.keywordOrder || []) {
      withBlock.data[keyword] = (withBlock.data[keyword] || []).filter((ad) => String(ad.page || "").trim().toLowerCase() !== value);
    }
    return recomputeCounts(withBlock);
  }

  throw new Error("Unknown removal mode.");
}

function parseArgs(argv) {
  const modeIndex = argv.indexOf("--mode");
  if (modeIndex === -1 || !argv[modeIndex + 1]) {
    throw new Error("Use --mode ad|domain|page");
  }
  const mode = argv[modeIndex + 1];
  if (mode === "ad") {
    const idIndex = argv.indexOf("--id");
    return { mode, id: idIndex === -1 ? "" : argv[idIndex + 1] };
  }
  const valueIndex = argv.indexOf("--value");
  return { mode, value: valueIndex === -1 ? "" : argv[valueIndex + 1] };
}

function main() {
  const action = parseArgs(process.argv);
  const report = loadReport(REPORT_JSON);
  const next = applyRemoval(report, action);
  saveReport(next, REPORT_JSON);
  fs.writeFileSync(REPORT_HTML, buildHtml(next), "utf8");
  console.log(JSON.stringify({ ok: true, total: next.total, action }, null, 2));
}

if (require.main === module) {
  try {
    main();
  } catch (error) {
    console.error(error && error.stack ? error.stack : String(error));
    process.exit(1);
  }
}

module.exports = {
  applyRemoval,
  parseArgs,
};
