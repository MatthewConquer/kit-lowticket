# -*- coding: utf-8 -*-
"""Extrai os textos das PAGINAS de um motor em Python (bonus, mapas mentais: modulos com PAGINAS =
[ {id, titulo, subtitulo, rodape, blocos: [(cor, icone, rotulo, tipo, dados), ...]}, ... ]) para um JSON
{segmento PT: ""}. Nao entram: id, slug, cor, hex, formato, grade, ilustracao (instrucoes de layout),
nomes de icone, tokens "bolinha ..." e celulas so numericas.

    python extrair_py.py <pasta_do_motor> <modulos separados por virgula> <saida.json>
    ex.: python extrair_py.py "...\\src\\bonus-exemplo" bb_b1,bb_b2,bb_b3,bb_b4,bb_b5,bb_b6 origem-pt.json
"""
import importlib, io, json, os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
pasta, mods, saida = sys.argv[1], sys.argv[2].split(","), sys.argv[3]
sys.path.insert(0, pasta)
CHAVES = ("bonus", "faixa", "ref", "titulo", "subtitulo", "rodape")
seg = {}
def add(t):
    if isinstance(t, str) and t.strip() and not t.startswith("bolinha ") and not re.fullmatch(r"[\d\s.,%/x×:\-–]+", t):
        seg[t.strip()] = seg.get(t.strip(), 0) + 1
def walk_bloco(b):
    cor, icone, rotulo, tipo, dados = b
    add(rotulo)
    if tipo in ("texto", "destaque"):
        add(dados)
    elif tipo in ("lista", "checklist", "campos"):
        for x in dados: add(x)
    elif tipo == "tabela":
        cols, linhas = dados
        for c in cols: add(c)
        for l in linhas:
            for c in l: add(c)
    elif tipo == "vinhetas":
        for ic, r, t in dados: add(r); add(t)
paginas = 0
for m in mods:
    mod = importlib.import_module(m.strip())
    for p in mod.PAGINAS:
        paginas += 1
        for k in CHAVES:
            if p.get(k): add(p[k])
        for b in p["blocos"]:
            walk_bloco(b)
json.dump({k: "" for k in seg}, io.open(saida, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("%d páginas, %d segmentos únicos -> %s" % (paginas, len(seg), saida))
