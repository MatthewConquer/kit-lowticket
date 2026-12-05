# -*- coding: utf-8 -*-
"""Mostra o andamento de um pacote em geracao: quantas pecas existem em saida/ por pasta, a ultima gerada e ha
quanto tempo, e a ultima acao registrada no _codex.log.
Uso:  python progresso.py "<pasta do pacote>" [outra pasta ...]"""
import glob, io, json, os, re, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

def progresso(base):
    prompts = sorted(glob.glob(os.path.join(base, "prompts", "*.txt")))
    esperadas = []
    for p in prompts:
        cab = io.open(p, encoding="utf-8").read().split("\n", 6)
        for l in cab:
            if l.startswith("SALVE COMO: "): esperadas.append(l[len("SALVE COMO: "):].strip())
    feitas = [e for e in esperadas if os.path.exists(os.path.join(base, e))]
    print(u"%s: %d de %d peças" % (os.path.basename(base), len(feitas), len(esperadas)))
    if feitas:
        ult = max((os.path.getmtime(os.path.join(base, e)), e) for e in feitas)
        print(u"  última: %s, há %.0f min" % (ult[1], (time.time() - ult[0]) / 60))
    log = os.path.join(base, "saida", "_codex.log")
    if os.path.exists(log):
        linhas = io.open(log, encoding="utf-8", errors="replace").read().splitlines()[-40:]
        for l in reversed(linhas):
            if '"type":"item.started"' in l or '"type":"item.completed"' in l:
                try:
                    it = json.loads(l).get("item", {})
                    txt = it.get("command") or it.get("text") or it.get("type")
                    print(u"  agora: %s" % str(txt)[:140]); break
                except Exception: pass
    faltam = [e for e in esperadas if e not in feitas]
    if faltam: print(u"  próximas: %s" % u", ".join(f.split("/")[-1] for f in faltam[:3]))

if __name__ == "__main__":
    for b in sys.argv[1:]: progresso(os.path.abspath(b))
