"use strict";

// The pages of the web shop. They are static, but for the few values that server.js writes into window.SHOP.
const fs = require("node:fs");
const http = require("node:http");
const path = require("node:path");
const { warnAbove, readable } = require("./limits.js");

const PUBLIC = path.join(__dirname, "public");
const LANGUAGES = (process.env.SHOP_LANGUAGES || "en").split(",");
const TYPES = { ".js": "text/javascript", ".css": "text/css", ".svg": "image/svg+xml", ".html": "text/html" };

const TEXTS = {
  en: { title: "Your photos", choose: "Choose photos", large: "More than {size}. It may not get through." },
  de: { title: "Deine Fotos", choose: "Fotos auswählen", large: "Mehr als {size}. Es kommt vielleicht nicht an." },
  da: { title: "Dine fotos", choose: "Vælg fotos", large: "Mere end {size}. Det når måske ikke frem." },
};

function languageOf(request) {
  const wanted = (request.headers["accept-language"] || "").slice(0, 2).toLowerCase();
  return LANGUAGES.includes(wanted) ? wanted : LANGUAGES[0];
}

function uploadPage(language) {
  const texts = TEXTS[language];
  const above = warnAbove();
  const shop = { language, warnAbove: above, large: texts.large.replace("{size}", readable(above, language)) };
  return `<!doctype html>
<html lang="${language}">
<head><meta charset="utf-8"><title>${texts.title}</title>
<script>window.SHOP = ${JSON.stringify(shop).replace(/</g, "\\u003c")};</script>
<script src="/static/upload.js" defer></script></head>
<body><h1>${texts.title}</h1>
<label>${texts.choose} <input type="file" id="photos" multiple accept="image/*"></label>
<ul id="list"></ul></body></html>`;
}

function send(response, status, type, body) {
  response.writeHead(status, { "Content-Type": `${type}; charset=utf-8`, "Content-Length": Buffer.byteLength(body) });
  response.end(body);
}

const server = http.createServer((request, response) => {
  const url = new URL(request.url, "http://shop");
  if (url.pathname === "/" || url.pathname === "/photos") {
    return send(response, 200, "text/html", uploadPage(languageOf(request)));
  }
  if (url.pathname.startsWith("/static/")) {
    const file = path.join(PUBLIC, path.basename(url.pathname));
    if (fs.existsSync(file)) return send(response, 200, TYPES[path.extname(file)] || "text/plain", fs.readFileSync(file));
  }
  return send(response, 404, "text/plain", "Not found");
});

if (require.main === module) server.listen(Number(process.env.PORT || 3000));

module.exports = { uploadPage, languageOf };
