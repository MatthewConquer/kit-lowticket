"use strict";

const http = require("node:http");
const fs = require("node:fs");
const {
  REPORT_HTML,
  REPORT_JSON,
  buildHtml,
  loadReport,
  saveReport,
} = require("./relatorio.js");
const { applyRemoval } = require("./remover.js");
const { runCollection } = require("./coletar.js");

const PORT = 3017;
const HOST = "127.0.0.1";
let searchRunning = false;

function sendJson(res, statusCode, payload) {
  res.writeHead(statusCode, { "content-type": "application/json; charset=utf-8" });
  res.end(JSON.stringify(payload));
}

function readJsonBody(req, callback) {
  let body = "";
  req.on("data", (chunk) => { body += chunk; });
  req.on("end", async () => {
    try {
      callback(JSON.parse(body || "{}"));
    } catch (error) {
      callback(null, error);
    }
  });
}

const server = http.createServer((req, res) => {
  if (req.method === "GET" && req.url === "/") {
    res.writeHead(200, { "content-type": "text/html; charset=utf-8" });
    res.end(fs.readFileSync(REPORT_HTML, "utf8"));
    return;
  }

  if (req.method === "GET" && req.url === "/api/report") {
    return sendJson(res, 200, loadReport(REPORT_JSON));
  }

  if (req.method === "POST" && req.url === "/api/remove") {
    readJsonBody(req, (action, parseError) => {
      try {
        if (parseError) throw parseError;
        const next = applyRemoval(loadReport(REPORT_JSON), action);
        saveReport(next, REPORT_JSON);
        fs.writeFileSync(REPORT_HTML, buildHtml(next), "utf8");
        sendJson(res, 200, { ok: true, report: next });
      } catch (error) {
        sendJson(res, 500, { ok: false, error: error.message || String(error) });
      }
    });
    return;
  }

  if (req.method === "POST" && req.url === "/api/search") {
    if (searchRunning) {
      sendJson(res, 409, { ok: false, error: "Ja existe uma coleta em andamento." });
      return;
    }
    readJsonBody(req, async (payload, parseError) => {
      searchRunning = true;
      try {
        if (parseError) throw parseError;
        const result = await runCollection(payload);
        sendJson(res, 200, { ok: true, summary: result.summary, report: result.report });
      } catch (error) {
        sendJson(res, 500, { ok: false, error: error.message || String(error) });
      } finally {
        searchRunning = false;
      }
    });
    return;
  }

  res.writeHead(404, { "content-type": "text/plain; charset=utf-8" });
  res.end("not found");
});

server.listen(PORT, HOST, () => {
  console.log(`Biblioteca review server running at http://${HOST}:${PORT}`);
});
