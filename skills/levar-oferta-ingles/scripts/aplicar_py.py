# -*- coding: utf-8 -*-
"""Gera os prompts em ingles de um motor em Python: traduz as folhas de PAGINAS pelo JSON, converte o
milhar (20.000 -> 20 000), insere a tipografia inglesa, confere que os numeros nao mudaram e grava os
prompts com o BUILD indicado (o build EN e' uma copia do build PT com os textos fixos traduzidos:
legenda, molde, acentos; ver references/builds-en.md).

    python aplicar_py.py <pasta_do_motor> <modulos csv> <build_en> <pt-en.json> <pasta_saida> [--pais US|GB|AU|CA]
    ex.: python aplicar_py.py "...\\src\\bonus-exemplo" bb_b1,bb_b2 _bb_build_en pt-en.json "...\\BONUS - Exemplo EN\\prompts"
"""
import copy, importlib, io, json, os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import en_comum as F
pasta, mods, build_nome, js, dest = sys.argv[1:6]
pais = F.pais_de(sys.argv[sys.argv.index("--pais") + 1] if "--pais" in sys.argv else "US")
sys.path.insert(0, pasta)
T = json.load(io.open(js, encoding="utf-8"))
vazios = [k for k, v in T.items() if not str(v).strip()]
if vazios:
    print("SEM TRADUÇÃO (%d), abortando:" % len(vazios)); [print("  -", k[:90]) for k in vazios[:30]]; sys.exit(1)
build = importlib.import_module(build_nome)
CHAVES = ("bonus", "faixa", "ref", "titulo", "subtitulo", "rodape")
conv = lambda t: F.tipografia(F.conv_num(t))

faltam, usados, riscos = set(), set(), []
def tr(t):
    if not isinstance(t, str) or not t.strip() or t.startswith("bolinha "): return t
    k = t.strip()
    if F.SO_NUMERO.fullmatch(k): return conv(t)
    if k in T:
        usados.add(k)
        en = conv(T[k])
        for nome, ctx in F.riscos(en, pais, desenhado=True): riscos.append((nome, en[:80]))
        return en
    faltam.add(k); return t
def tr_bloco(b):
    cor, icone, rotulo, tipo, dados = b
    if tipo in ("texto", "destaque"): d = tr(dados)
    elif tipo in ("lista", "checklist", "campos"): d = [tr(x) for x in dados]
    elif tipo == "tabela": d = ([tr(c) for c in dados[0]], [[tr(c) for c in l] for l in dados[1]])
    elif tipo == "vinhetas": d = [(ic, tr(r), tr(t)) for ic, r, t in dados]
    else: d = dados
    return (cor, icone, tr(rotulo), tipo, d)

os.makedirs(dest, exist_ok=True)
total, falhas_num = 0, []
for m in mods.split(","):
    mod = importlib.import_module(m.strip())
    fr_pages = []
    for p in mod.PAGINAS:
        q = copy.deepcopy(p)
        for k in CHAVES:
            if q.get(k): q[k] = tr(q[k])
        q["blocos"] = [tr_bloco(b) for b in q["blocos"]]
        fr_pages.append(q)
        # compara so o que e' conteudo: tudo que nao esta no molde comum (pixels, porcentagens) aparece nos dois
        if F.valores(json.dumps(p, ensure_ascii=False)) != F.valores(json.dumps(q, ensure_ascii=False)):
            falhas_num.append(p["id"])
    feitos = build.gravar(fr_pages, dest)
    total += len(feitos)
    print("%-8s %2d páginas" % (m, len(feitos)))
print("total: %d prompts em %s" % (total, dest))
if faltam:
    print("SEGMENTOS SEM TRADUÇÃO NO JSON: %d" % len(faltam)); [print("  -", k[:90]) for k in sorted(faltam)[:30]]
print("NÚMEROS: %s" % ("iguais em todas as páginas" if not falhas_num else "diferença em " + ", ".join(falhas_num)))
print("RISCO: %d" % len(set(riscos)))
for nome, s in sorted(set(riscos))[:30]: print("  [%s]  %s" % (nome, s))
if faltam or falhas_num or riscos:
    sys.exit(1)
