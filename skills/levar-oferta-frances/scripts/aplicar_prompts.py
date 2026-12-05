# -*- coding: utf-8 -*-
"""Gera a pasta de prompts em frances a partir da pasta PT + JSON de segmentos + tabela de rotulos,
troca as linhas de idioma e roda as duas conferencias que nao podem falhar:
  1. NUMEROS: cada prompt FR tem exatamente os mesmos numeros do prompt PT (dose, prazo, %, kg),
     depois de normalizar o milhar (PT 20.000 ; FR 20 000). O decimal (1,1) e' o mesmo nos dois.
  2. RISCO: nenhuma palavra em portugues, nenhum R$, nenhum regionalismo errado para o pais.

    python aplicar_prompts.py <pasta_pt> <pasta_fr> <pt-fr.json> <rotulos-fr.json>
                              [--modo aspas|linhas] [--pays FR|QC|BE|CH] [--tudo]

Copia tambem as imagens de referencia (_REF-*, refs/, anexos/) para a pasta FR.
"""
import io, json, os, re, shutil, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import segmentos as sg
import fr_comum as F

src, dst, js, rot = sys.argv[1:5]
modo = sys.argv[sys.argv.index("--modo") + 1] if "--modo" in sys.argv else "aspas"
pays = F.pays_de(sys.argv[sys.argv.index("--pays") + 1] if "--pays" in sys.argv else "FR")
tudo = "--tudo" in sys.argv
T = json.load(io.open(js, encoding="utf-8"))
R = json.load(io.open(rot, encoding="utf-8"))
vazios = [k for k, v in T.items() if not str(v).strip()]
if vazios:
    print("SEM TRADUÇÃO (%d), abortando:" % len(vazios)); [print("  -", k[:90]) for k in vazios[:30]]; sys.exit(1)

IDIOMA = F.linhas_idioma(pays)
conv = lambda t: F.tipografia(F.conv_num(t))

os.makedirs(dst, exist_ok=True)
for f in os.listdir(src):
    p = os.path.join(src, f)
    if os.path.isdir(p) and f in ("refs", "anexos"):
        if os.path.isdir(os.path.join(dst, f)): shutil.rmtree(os.path.join(dst, f))
        shutil.copytree(p, os.path.join(dst, f))
    elif f.startswith("_REF") or f.lower().endswith((".png", ".webp", ".jpg")):
        shutil.copy(p, os.path.join(dst, f))

usados, faltam, falhas_num, riscos, n = {}, set(), [], [], 0
def tr(k):
    if k in T:
        usados[k] = usados.get(k, 0) + 1
        return conv(T[k])
    if k in R:
        return conv(R[k])
    faltam.add(k)
    return k
for f in sorted(os.listdir(src)):
    if not f.endswith(".txt"):
        continue
    pt = io.open(os.path.join(src, f), encoding="utf-8").read()
    fr = sg.aplicar(pt, modo, tr, tudo)
    # segmentos so numericos nao passam pelo JSON, mas o milhar tambem muda neles
    fr = sg.ASPAS.sub(lambda m: '"' + conv(m.group(1)) + '"' if sg.SO_NUMERO.fullmatch(m.group(1).strip()) else m.group(0), fr)
    pre, c_fr, suf = sg.corpo(fr, tudo)
    for a, b in sorted(R.items(), key=lambda kv: -len(kv[0])):   # rotulos sem aspas, depois dos segmentos, so palavra inteira
        c_fr = re.sub(r"(?<!\w)" + re.escape(a) + r"(?!\w)", b, c_fr)
    # o corpo do prompt (antes de CONTEUDO) repete entre aspas os textos desenhados (titulo, subtitulo,
    # cartoes): troca so os que tem traducao, para o modelo nao ver PT na instrucao e FR na lista
    pre = sg.ASPAS.sub(lambda m: '"' + conv(tr(m.group(1).strip())) + '"' if m.group(1).strip() in T else m.group(0), pre)
    fr = pre + c_fr + suf
    for a, b in IDIOMA:
        fr = fr.replace(a, b)
    # 1. numeros do conteudo
    c_pt = sg.corpo(pt, tudo)[1]
    if F.valores(c_pt) != F.valores(c_fr):
        a, b = F.valores(c_pt), F.valores(c_fr)
        falhas_num.append((f, [x for x in a if x not in b][:8], [x for x in b if x not in a][:8]))
    # 2. risco no conteudo (so o texto desenhado)
    for s in sg.extrair(fr, modo, tudo):
        for nome, ctx in F.riscos(s, pays):
            riscos.append((f, nome, s[:80]))
    io.open(os.path.join(dst, f), "w", encoding="utf-8").write(fr)
    n += 1

print("%d prompts gravados em %s" % (n, dst))
if faltam:
    print("SEGMENTOS SEM TRADUÇÃO NO JSON: %d" % len(faltam)); [print("  -", k[:90]) for k in sorted(faltam)[:20]]
nao = [k for k in T if k not in usados and k not in R]
if nao:
    print("chaves do JSON que não bateram com nenhum prompt: %d" % len(nao)); [print("  ?", k[:90]) for k in nao[:20]]
print("NÚMEROS: %s" % ("iguais em todos os prompts" if not falhas_num else "%d prompts com diferença" % len(falhas_num)))
for f, so_pt, so_fr in falhas_num[:15]:
    print("  %s  só no PT: %s  só no FR: %s" % (f, so_pt, so_fr))
print("RISCO: %d" % len(riscos))
for f, nome, q in riscos[:30]:
    print("  %s  [%s]  %s" % (f, nome, q))
if faltam or falhas_num or riscos:
    sys.exit(1)
