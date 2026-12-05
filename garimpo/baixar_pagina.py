# -*- coding: utf-8 -*-
"""Uma visita à página do concorrente, como um navegador comum (um GET, cabeçalhos de Chrome, sem repetição).

    python3 baixar_pagina.py <url> <pasta destino>

Grava pagina.html (cru), pagina.txt (texto visível, na ordem da página, com alt das imagens e meta) e
imagens.txt (src das imagens). O extrator lê pagina.txt; nada mais é baixado (nem imagens, nem scripts).
"""
import gzip, io, os, re, sys, urllib.request, zlib
from html.parser import HTMLParser

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/140.0.0.0 Safari/537.36")
CABECALHOS = {"User-Agent": UA, "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
              "Accept-Language": "pt-BR,pt;q=0.9,en;q=0.8", "Accept-Encoding": "gzip, deflate",
              "Upgrade-Insecure-Requests": "1", "Connection": "close"}
IGNORAR = {"script", "style", "noscript", "svg", "head", "template", "iframe"}
BLOCO = {"p", "div", "section", "article", "li", "h1", "h2", "h3", "h4", "h5", "h6", "br", "tr", "header",
         "footer", "main", "nav", "blockquote", "button", "summary", "details", "figcaption", "label"}


class Texto(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.partes, self.imagens, self.pilha, self.titulo, self.meta = [], [], [], "", []
        self._em_title = False

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in IGNORAR: self.pilha.append(tag)
        if tag == "title": self._em_title = True
        if tag == "meta" and a.get("content") and (a.get("name") in ("description", "keywords") or (a.get("property") or "").startswith("og:")):
            self.meta.append(u"[meta %s] %s" % (a.get("name") or a.get("property"), a["content"].strip()))
        if tag == "img":
            src = a.get("src") or a.get("data-src") or ""
            if src and not src.startswith("data:"): self.imagens.append(src)
            if a.get("alt", "").strip(): self.partes.append(u"[imagem: %s]" % a["alt"].strip())
        if tag in BLOCO: self.partes.append("\n")
        if tag in ("h1", "h2", "h3"): self.partes.append("\n" + "#" * int(tag[1]) + " ")

    def handle_endtag(self, tag):
        if tag in IGNORAR and self.pilha and self.pilha[-1] == tag: self.pilha.pop()
        if tag == "title": self._em_title = False
        if tag in BLOCO: self.partes.append("\n")

    def handle_data(self, data):
        if self._em_title: self.titulo += data
        if self.pilha: return
        t = re.sub(r"\s+", " ", data)
        if t.strip(): self.partes.append(t)


def baixar(url):
    req = urllib.request.Request(url, headers=CABECALHOS)
    with urllib.request.urlopen(req, timeout=40) as r:
        raw = r.read()
        enc = (r.headers.get("Content-Encoding") or "").lower()
        if "gzip" in enc: raw = gzip.decompress(raw)
        elif "deflate" in enc: raw = zlib.decompress(raw, -zlib.MAX_WBITS)
        ct = r.headers.get("Content-Type") or ""
    m = re.search(r"charset=([\w-]+)", ct) or re.search(rb'charset=["\']?([\w-]+)', raw[:4000])
    cs = (m.group(1) if isinstance(m.group(1), str) else m.group(1).decode()) if m else "utf-8"
    try: return raw.decode(cs, "replace")
    except LookupError: return raw.decode("utf-8", "replace")


def main(url, dest):
    os.makedirs(dest, exist_ok=True)
    html = baixar(url)
    io.open(os.path.join(dest, "pagina.html"), "w", encoding="utf-8").write(html)
    p = Texto(); p.feed(html)
    texto = "".join(p.partes)
    texto = re.sub(r"[ \t]+\n", "\n", texto); texto = re.sub(r"\n{3,}", "\n\n", texto).strip()
    cab = u"URL: %s\nTÍTULO: %s\n%s\n\n" % (url, p.titulo.strip(), "\n".join(p.meta))
    io.open(os.path.join(dest, "pagina.txt"), "w", encoding="utf-8").write(cab + texto + "\n")
    io.open(os.path.join(dest, "imagens.txt"), "w", encoding="utf-8").write("\n".join(p.imagens) + "\n")
    print(u"%s: %d caracteres de texto, %d imagens" % (url, len(texto), len(p.imagens)))
    if len(texto) < 400:
        print(u"AVISO: pouco texto; a página pode ser montada por script (copy não visível no HTML)")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2]))
