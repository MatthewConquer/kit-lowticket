# -*- coding: utf-8 -*-
"""Baixa as imagens da página do concorrente (as que o navegador carregaria), para copiar o estilo do entregável.

    python3 baixar_imagens.py <oferta_dir> [url]

Lê 00-origem/imagens.txt (construção; a URL vem de ORIGEM.md) ou imagens.txt (garimpo; URL no argumento) e grava em
<mesma pasta>/imagens/NN-<nome>.<ext> mais _lista.txt (n, url, bytes, largura x altura). Um GET por imagem,
cabeçalhos de navegador, sem repetição, só jpg/png/webp/jpeg, no máximo 60. Ícones minúsculos são descartados.
"""
import io, os, re, sys, time, urllib.parse, urllib.request
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from garimpo.baixar_pagina import CABECALHOS

MAX = 60
EXT_OK = (".jpg", ".jpeg", ".png", ".webp")


def tamanho(caminho):
    try:
        from PIL import Image
        with Image.open(caminho) as im: return im.size
    except Exception:
        return (0, 0)


def main(oferta_dir, url=""):
    origem = os.path.join(oferta_dir, "00-origem")
    if not os.path.exists(os.path.join(origem, "imagens.txt")): origem = oferta_dir   # pasta do garimpo
    if not url and os.path.exists(os.path.join(oferta_dir, "ORIGEM.md")):
        for l in io.open(os.path.join(oferta_dir, "ORIGEM.md"), encoding="utf-8"):
            if l.startswith("Concorrente:"): url = l.split(":", 1)[1].strip(); break
    srcs = [l.strip() for l in io.open(os.path.join(origem, "imagens.txt"), encoding="utf-8") if l.strip()]
    dest = os.path.join(origem, "imagens"); os.makedirs(dest, exist_ok=True)
    vistos, linhas, n = set(), [], 0
    for src in srcs:
        u = urllib.parse.urljoin(url, src)
        base = urllib.parse.urlparse(u).path
        ext = os.path.splitext(base)[1].lower()
        if u in vistos or ext not in EXT_OK: continue
        vistos.add(u)
        if n >= MAX: break
        nome = "%02d-%s" % (n + 1, re.sub(r"[^a-z0-9.]+", "-", os.path.basename(base).lower())[:60])
        alvo = os.path.join(dest, nome)
        if not os.path.exists(alvo):
            try:
                cab = dict(CABECALHOS); cab["Accept"] = "image/avif,image/webp,image/apng,image/*,*/*;q=0.8"; cab["Referer"] = url
                with urllib.request.urlopen(urllib.request.Request(u, headers=cab), timeout=40) as r:
                    dados = r.read()
                io.open(alvo, "wb").write(dados)
                time.sleep(0.4)
            except Exception as e:
                linhas.append(u"%02d\t%s\tERRO %s" % (n + 1, u, e)); continue
        tam = os.path.getsize(alvo); w, h = tamanho(alvo)
        if tam < 6000 or (w and w < 120):
            os.remove(alvo); continue
        n += 1
        linhas.append(u"%02d\t%s\t%d bytes\t%dx%d" % (n, u, tam, w, h))
    io.open(os.path.join(dest, "_lista.txt"), "w", encoding="utf-8").write(u"\n".join(linhas) + "\n")
    print(u"%d imagens em %s" % (n, dest))
    return 0 if n else 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else ""))
