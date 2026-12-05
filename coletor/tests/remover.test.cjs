"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const { applyRemoval } = require("../remover.js");

test("applyRemoval removes one ad and records blocked id", () => {
  const report = {
    keywordOrder: ["k"],
    counts: { k: 2 },
    total: 2,
    targetPerKeyword: 10,
    blockedAds: [],
    blockedPages: [],
    history: [],
    data: {
      k: [
        { id: "1", page: "A", dest: "https://alpha.pages.dev" },
        { id: "2", page: "B", dest: "https://beta.pages.dev" },
      ],
    },
  };
  const next = applyRemoval(report, { mode: "ad", id: "1" });
  assert.deepEqual(next.blockedAds, ["1"]);
  assert.equal(next.data.k.length, 1);
});

test("applyRemoval removes by domain and records blocked domain", () => {
  const report = {
    keywordOrder: ["k"],
    counts: { k: 2 },
    total: 2,
    targetPerKeyword: 10,
    blockedAds: [],
    blockedPages: [],
    history: [],
    data: {
      k: [
        { id: "1", page: "A", dest: "https://alpha.pages.dev/oferta" },
        { id: "2", page: "B", dest: "https://beta.pages.dev/oferta" },
      ],
    },
  };
  const next = applyRemoval(report, { mode: "domain", value: "alpha.pages.dev" });
  assert.deepEqual(next.blockedPages, [{ type: "domain", value: "alpha.pages.dev" }]);
  assert.equal(next.data.k.length, 1);
});

test("applyRemoval removes by page name when no domain is provided", () => {
  const report = {
    keywordOrder: ["k"],
    counts: { k: 2 },
    total: 2,
    targetPerKeyword: 10,
    blockedAds: [],
    blockedPages: [],
    history: [],
    data: {
      k: [
        { id: "1", page: "Pagina Ruim", dest: "" },
        { id: "2", page: "Boa", dest: "" },
      ],
    },
  };
  const next = applyRemoval(report, { mode: "page", value: "Pagina Ruim" });
  assert.deepEqual(next.blockedPages, [{ type: "page", value: "pagina ruim" }]);
  assert.equal(next.data.k.length, 1);
});
