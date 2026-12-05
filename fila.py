# -*- coding: utf-8 -*-
"""Estado da fila:  python fila.py"""
import io, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from motor import config
for f in sorted(os.listdir(config.FILA_DIR)):
    if not f.endswith(".json") or f.startswith("_"): continue
    t = json.load(io.open(os.path.join(config.FILA_DIR, f), encoding="utf-8"))
    h = t.get("humano") or {}
    print(u"%-28s %-18s passo %-3s %s %s" % (t["id"], t.get("estado", "pendente"), t.get("passo", 0), t.get("agente", ""),
                                             (u"| pergunta: " + h["pergunta"][:70]) if h.get("pergunta") and not h.get("resposta") else ""))
