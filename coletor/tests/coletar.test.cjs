"use strict";

const test = require("node:test");
const assert = require("node:assert/strict");
const {
  normalizeAd,
  isCandidateInfoproduct,
} = require("../coletar.js");

test("normalizeAd prefers external CTA over Facebook page links", () => {
  const ad = normalizeAd({
    id: "123",
    text: [
      "Identificação da biblioteca: 123",
      "Anunciante",
      "Patrocinado",
      "Veiculação iniciada em 1 de jun de 2026",
      "Material em PDF com acesso imediato",
    ].join("\n"),
    links: [
      { text: "Pagina", href: "https://www.facebook.com/123" },
      { text: "Saiba mais", href: "https://oferta.example.com/pdf" },
    ],
  }, "pdf");

  assert.equal(ad.dest, "https://oferta.example.com/pdf");
});

test("isCandidateInfoproduct rejects WhatsApp-only destinations", () => {
  const ad = normalizeAd({
    id: "123",
    text: [
      "Identificação da biblioteca: 123",
      "Anunciante",
      "Patrocinado",
      "Veiculação iniciada em 1 de jun de 2026",
      "Arquivo digital em PDF. Me chame no WhatsApp.",
    ].join("\n"),
    links: [
      { text: "WhatsApp", href: "https://api.whatsapp.com/send?phone=5500000000000" },
    ],
  }, "pdf");

  assert.equal(ad.dest, "");
  assert.equal(isCandidateInfoproduct(ad), false);
});

test("resolveIpv4Rules crava cada host no primeiro IPv4 e pula o que nao resolve", async () => {
  const { resolveIpv4Rules } = require("../coletar.js");
  const fake = async (host) => {
    if (host === "falha.com") throw new Error("ENOTFOUND");
    return ["31.13.91.35", "31.13.91.36"];
  };
  const rules = await resolveIpv4Rules(["www.facebook.com", "falha.com", "facebook.com"], fake);
  assert.equal(rules, "MAP www.facebook.com 31.13.91.35,MAP facebook.com 31.13.91.35");
});

test("resolveIpv4Rules desliga com BIBLIOTECA_IPV6=1", async () => {
  const { resolveIpv4Rules } = require("../coletar.js");
  process.env.BIBLIOTECA_IPV6 = "1";
  try {
    assert.equal(await resolveIpv4Rules(["www.facebook.com"], async () => ["1.2.3.4"]), "");
  } finally {
    delete process.env.BIBLIOTECA_IPV6;
  }
});
