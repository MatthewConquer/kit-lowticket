# -*- coding: utf-8 -*-
"""Extrai os textos desenhados das PAGINAS de um motor de vitrine (_vb_build: bonus e order bumps
com vitrine de produtos) para um JSON {segmento PT: ""}. Preserva o que ja estiver traduzido.

    python extrair_vb.py <pasta_do_motor> <modulos csv> <saida.json>
"""
import importlib, io, json, os, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import vb_comum as V
pasta, mods, saida = sys.argv[1], sys.argv[2].split(","), sys.argv[3]
sys.path.insert(0, pasta)
antigo = json.load(io.open(saida, encoding="utf-8")) if os.path.exists(saida) else {}
seg, paginas = {}, 0
for m in mods:
    mod = importlib.import_module(m.strip())
    paginas += len(mod.PAGINAS)
    for t in V.segmentos_mod(mod):
        seg[t] = seg.get(t, 0) + 1
    for g in ("GRUPO",):
        if getattr(mod, g, None): seg[getattr(mod, g)] = seg.get(getattr(mod, g), 0) + 1
out = {k: antigo.get(k, "") for k in seg}
json.dump(out, io.open(saida, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
print("%d páginas, %d segmentos únicos (%d pendentes, %d caracteres) -> %s"
      % (paginas, len(seg), sum(1 for v in out.values() if not str(v).strip()), sum(len(k) for k in seg), saida))
