# -*- coding: utf-8 -*-
"""Gera os prompts em espanhol de um motor em Python: traduz as folhas de PAGINAS pelo JSON, converte o
separador decimal (1,1 -> 1.1 ; 20.000 -> 20,000), confere que os numeros nao mudaram e grava os
prompts com o BUILD indicado (o build ES e' uma copia do build PT com os textos fixos traduzidos:
legenda, molde, acentos; ver references/builds-es.md).

    python aplicar_py.py <pasta_do_motor> <modulos csv> <build_es> <pt-es.json> <pasta_saida> [--decimal virgula]
    ex.: python aplicar_py.py "...\\src\\bonus-exemplo" bb_b1,bb_b2 _bb_build_es pt-es.json "...\\BONUS - Exemplo ES\\prompts"
"""
import copy, importlib, io, json, os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
pasta, mods, build_nome, js, dest = sys.argv[1:6]
decimal = "virgula" if "--decimal" in sys.argv and sys.argv[sys.argv.index("--decimal") + 1] == "virgula" else "ponto"
sys.path.insert(0, pasta)
T = json.load(io.open(js, encoding="utf-8"))
vazios = [k for k, v in T.items() if not str(v).strip()]
if vazios:
    print("SEM TRADUÇÃO (%d), abortando:" % len(vazios)); [print("  -", k[:90]) for k in vazios[:30]]; sys.exit(1)
build = importlib.import_module(build_nome)
CHAVES = ("bonus", "faixa", "ref", "titulo", "subtitulo", "rodape")

def conv_num(t):
    if decimal != "ponto": return t
    def f(m):
        x = m.group(0)
        if re.fullmatch(r"\d{1,3}(\.\d{3})+", x): return x.replace(".", ",")
        if re.fullmatch(r"\d+,\d+", x): return x.replace(",", ".")
        return x
    return re.sub(r"\d+(?:[.,]\d+)*", f, t)
def num_pt(t): return sorted(float(x.replace(".", "").replace(",", ".")) for x in re.findall(r"\d+(?:[.,]\d+)*", t))
def num_es(t): return sorted(float(x.replace(",", "")) for x in re.findall(r"\d+(?:[.,]\d+)*", t)) if decimal == "ponto" else num_pt(t)

faltam, usados = set(), set()
def tr(t):
    if not isinstance(t, str) or not t.strip() or t.startswith("bolinha "): return t
    k = t.strip()
    if re.fullmatch(r"[\d\s.,%/x×:\-–]+", k): return conv_num(t)
    if k in T:
        usados.add(k); return conv_num(T[k])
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
    es_pages = []
    for p in mod.PAGINAS:
        q = copy.deepcopy(p)
        for k in CHAVES:
            if q.get(k): q[k] = tr(q[k])
        q["blocos"] = [tr_bloco(b) for b in q["blocos"]]
        es_pages.append(q)
        a, b = build.montar(p), build.montar(q)
        # compara so o que e' conteudo: tudo que nao esta no molde comum (pixels, porcentagens) aparece nos dois
        if num_pt(json.dumps(p, ensure_ascii=False)) != num_es(json.dumps(q, ensure_ascii=False)):
            falhas_num.append(p["id"])
    feitos = build.gravar(es_pages, dest)
    total += len(feitos)
    print("%-8s %2d páginas" % (m, len(feitos)))
print("total: %d prompts em %s" % (total, dest))
if faltam:
    print("SEGMENTOS SEM TRADUÇÃO NO JSON: %d" % len(faltam)); [print("  -", k[:90]) for k in sorted(faltam)[:30]]
print("NÚMEROS: %s" % ("iguais em todas as páginas" if not falhas_num else "diferença em " + ", ".join(falhas_num)))
if faltam or falhas_num:
    sys.exit(1)
