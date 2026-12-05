"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const {
  normalizeKeywordsInput,
  getDomainKey,
  isBlockedAd,
  isBlockedPage,
  upsertKeywordResults,
  recomputeCounts,
  buildHtml,
  setTargetPerKeyword,
  countAdsWithMedia,
} = require("../relatorio.js");

test("normalizeKeywordsInput splits comma-separated values and trims empties", () => {
  assert.deepEqual(
    normalizeKeywordsInput(" pages.dev, lovable ,, pay.hotmart "),
    ["pages.dev", "lovable", "pay.hotmart"],
  );
});

test("getDomainKey returns hostname without protocol noise", () => {
  assert.equal(getDomainKey("https://sub.example.pages.dev/path?a=1"), "sub.example.pages.dev");
  assert.equal(getDomainKey("not-a-url"), "");
});

test("isBlockedAd matches exact ids", () => {
  assert.equal(isBlockedAd({ id: "123" }, ["123"]), true);
  assert.equal(isBlockedAd({ id: "999" }, ["123"]), false);
});

test("isBlockedPage matches blocked domain before page fallback", () => {
  const blocked = [
    { type: "domain", value: "alpha.pages.dev" },
    { type: "page", value: "pagina ruim" },
  ];
  assert.equal(isBlockedPage({ page: "Outra", dest: "https://alpha.pages.dev/oferta" }, blocked), true);
  assert.equal(isBlockedPage({ page: "Pagina Ruim", dest: "" }, blocked), true);
  assert.equal(isBlockedPage({ page: "Boa", dest: "https://beta.pages.dev/oferta" }, blocked), false);
});

test("upsertKeywordResults replaces one keyword and preserves the rest", () => {
  const report = {
    keywordOrder: ["pages.dev", "lovable"],
    counts: { "pages.dev": 2, lovable: 1 },
    total: 3,
    targetPerKeyword: 10,
    blockedAds: [],
    blockedPages: [],
    history: [],
    data: {
      "pages.dev": [{ id: "1" }, { id: "2" }],
      lovable: [{ id: "3" }],
    },
  };
  const next = upsertKeywordResults(report, "pages.dev", [{ id: "9" }]);
  assert.deepEqual(next.data["pages.dev"], [{ id: "9" }]);
  assert.deepEqual(next.data.lovable, [{ id: "3" }]);
});

test("recomputeCounts updates counts and total without dropping target", () => {
  const report = {
    keywordOrder: ["a", "b"],
    targetPerKeyword: 12,
    blockedAds: [],
    blockedPages: [],
    history: [],
    data: { a: [{ id: "1" }], b: [{ id: "2" }, { id: "3" }] },
  };
  const next = recomputeCounts(report);
  assert.deepEqual(next.counts, { a: 1, b: 2 });
  assert.equal(next.total, 3);
  assert.equal(next.targetPerKeyword, 12);
});

test("setTargetPerKeyword persists configured target", () => {
  const next = setTargetPerKeyword({ keywordOrder: [], data: {} }, 7);
  assert.equal(next.targetPerKeyword, 7);
});

test("buildHtml embeds blocked fields and keyword counts", () => {
  const html = buildHtml({
    keywordOrder: ["pages.dev"],
    counts: { "pages.dev": 1 },
    total: 1,
    targetPerKeyword: 10,
    blockedAds: ["123"],
    blockedPages: [{ type: "domain", value: "alpha.pages.dev" }],
    history: [],
    data: { "pages.dev": [{ id: "123", page: "A", dest: "https://alpha.pages.dev" }] },
  });
  assert.match(html, /REPORT/);
  assert.match(html, /pages\.dev/);
  assert.match(html, /blockedAds/);
});

test("countAdsWithMedia counts only ads with media url", () => {
  const count = countAdsWithMedia({
    keywordOrder: ["k"],
    data: {
      k: [
        { id: "1", media: { type: "image", url: "https://cdn.example/image.jpg" } },
        { id: "2", media: null },
      ],
    },
  });
  assert.equal(count, 1);
});

test("buildHtml renders media-aware card markup", () => {
  const html = buildHtml({
    keywordOrder: ["k"],
    counts: { k: 1 },
    total: 1,
    targetPerKeyword: 10,
    blockedAds: [],
    blockedPages: [],
    history: [],
    data: {
      k: [{
        id: "1",
        page: "Pagina",
        dest: "https://example.com",
        media: { type: "image", url: "https://cdn.example/image.jpg" },
      }],
    },
  });
  assert.match(html, /media-frame/);
  assert.match(html, /Buscar anuncios/);
});
