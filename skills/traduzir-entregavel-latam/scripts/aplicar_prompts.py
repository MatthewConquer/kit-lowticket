# -*- coding: utf-8 -*-
"""Gera a pasta de prompts em espanhol a partir da pasta PT + JSON de segmentos + tabela de rotulos,
troca as linhas de idioma e roda as duas conferencias que nao podem falhar:
  1. NUMEROS: cada prompt ES tem exatamente os mesmos numeros do prompt PT (dose, prazo, %, kg),
     depois de normalizar o separador decimal (PT 1,1 e 20.000 ; ES-MX 1.1 e 20,000).
  2. RISCO: nenhuma palavra em portugues, nenhum R$, nenhum termo de Espanha no conteudo.

    python aplicar_prompts.py <pasta_pt> <pasta_es> <pt-es.json> <rotulos-es.json>
                              [--modo aspas|linhas] [--decimal ponto|virgula] [--tudo]

Copia tambem as imagens de referencia (_REF-*, refs/, anexos/) para a pasta ES.
"""
import io, json, os, re, shutil, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import segmentos as sg

src, dst, js, rot = sys.argv[1:5]
modo = sys.argv[sys.argv.index("--modo") + 1] if "--modo" in sys.argv else "aspas"
decimal = sys.argv[sys.argv.index("--decimal") + 1] if "--decimal" in sys.argv else "ponto"
tudo = "--tudo" in sys.argv
T = json.load(io.open(js, encoding="utf-8"))
R = json.load(io.open(rot, encoding="utf-8"))
vazios = [k for k, v in T.items() if not str(v).strip()]
if vazios:
    print("SEM TRADUÇÃO (%d), abortando:" % len(vazios)); [print("  -", k[:90]) for k in vazios[:30]]; sys.exit(1)

IDIOMA = [
    (u"Idioma: português do Brasil.", u"Idioma: español neutro latinoamericano (referencia: México). Ningún texto en portugués ni en inglés."),
    (u"Todo o texto em português do Brasil, escrito exatamente como especificado acima", u"Todo el texto en español, escrito exactamente como se especifica arriba"),
    (u"Nenhum texto em inglês.", u"Ningún texto en inglés ni en portugués."),
    (u"Todo o texto em português do Brasil", u"Todo el texto en español"),
    (u"português do Brasil", u"español (México)"),
]
NUM = re.compile(r"\d+(?:[.,]\d+)*")

def conv_num(t):
    if decimal != "ponto":
        return t
    def f(m):
        x = m.group(0)
        if re.fullmatch(r"\d{1,3}(\.\d{3})+", x): return x.replace(".", ",")   # 20.000 -> 20,000
        if re.fullmatch(r"\d+,\d+", x): return x.replace(",", ".")            # 1,1 -> 1.1
        return x
    return NUM.sub(f, t)
def num_pt(t): return sorted(float(x.replace(".", "").replace(",", ".")) for x in NUM.findall(t))
def num_es(t): return sorted(float(x.replace(",", "")) for x in NUM.findall(t)) if decimal == "ponto" else num_pt(t)

os.makedirs(dst, exist_ok=True)
for f in os.listdir(src):
    p = os.path.join(src, f)
    if os.path.isdir(p) and f in ("refs", "anexos"):
        if os.path.isdir(os.path.join(dst, f)): shutil.rmtree(os.path.join(dst, f))
        shutil.copytree(p, os.path.join(dst, f))
    elif f.startswith("_REF") or f.lower().endswith((".png", ".webp", ".jpg")):
        shutil.copy(p, os.path.join(dst, f))

usados, faltam, falhas_num, riscos, n = {}, set(), [], [], 0
# palavras que so existem em portugues (as que tambem existem em espanhol, como "para", "no", "sempre", ficam fora)
PT = ("você", "voce", "não", "nao", "também", "tambem", "apresentação", "árvore", "folha", "mais", "muito", "com", "até", "ou", "do", "das", "um", "uma", "são", "tem", "ção", "ções", "é", "às", "ao", "aos", "pela", "quem", "onde", "dias", "bônus", "bonus", "prova")
def tr(k):
    if k in T:
        usados[k] = usados.get(k, 0) + 1
        return conv_num(T[k])
    if k in R:
        return conv_num(R[k])
    faltam.add(k)
    return k
for f in sorted(os.listdir(src)):
    if not f.endswith(".txt"):
        continue
    pt = io.open(os.path.join(src, f), encoding="utf-8").read()
    es = sg.aplicar(pt, modo, tr, tudo)
    # segmentos so numericos nao passam pelo JSON, mas o separador decimal tambem muda neles
    es = sg.ASPAS.sub(lambda m: '"' + conv_num(m.group(1)) + '"' if sg.SO_NUMERO.fullmatch(m.group(1).strip()) else m.group(0), es)
    pre, c_es, suf = sg.corpo(es, tudo)
    for a, b in sorted(R.items(), key=lambda kv: -len(kv[0])):   # rotulos sem aspas, depois dos segmentos, so palavra inteira
        c_es = re.sub(r"(?<!\w)" + re.escape(a) + r"(?!\w)", b, c_es)
    # o corpo do prompt (antes de CONTEUDO) repete entre aspas os textos desenhados (titulo, subtitulo,
    # cartoes): troca so os que tem traducao, para o modelo nao ver PT na instrucao e ES na lista
    pre = sg.ASPAS.sub(lambda m: '"' + conv_num(tr(m.group(1).strip())) + '"' if m.group(1).strip() in T else m.group(0), pre)
    es = pre + c_es + suf
    for a, b in IDIOMA:
        es = es.replace(a, b)
    # 1. numeros do conteudo
    c_pt = sg.corpo(pt, tudo)[1]
    if num_pt(c_pt) != num_es(c_es):
        a, b = num_pt(c_pt), num_es(c_es)
        falhas_num.append((f, [x for x in a if x not in b][:8], [x for x in b if x not in a][:8]))
    # 2. risco no conteudo
    for s in sg.extrair(es, modo, tudo):
        if "R$" in s or u"—" in s or re.search(r"\bvosotros\b|\bordenador\b|\bmóvil\b", s, re.I):
            riscos.append((f, s[:80]))
        elif any(w in PT for w in re.findall(r"[a-záéíóúâêôãõçñü]+", s.lower())):
            riscos.append((f, s[:80]))
    io.open(os.path.join(dst, f), "w", encoding="utf-8").write(es)
    n += 1

print("%d prompts gravados em %s" % (n, dst))
if faltam:
    print("SEGMENTOS SEM TRADUÇÃO NO JSON: %d" % len(faltam)); [print("  -", k[:90]) for k in sorted(faltam)[:20]]
nao = [k for k in T if k not in usados and k not in R]
if nao:
    print("chaves do JSON que não bateram com nenhum prompt: %d" % len(nao)); [print("  ?", k[:90]) for k in nao[:20]]
print("NÚMEROS: %s" % ("iguais em todos os prompts" if not falhas_num else "%d prompts com diferença" % len(falhas_num)))
for f, so_pt, so_es in falhas_num[:15]:
    print("  %s  só no PT: %s  só no ES: %s" % (f, so_pt, so_es))
print("RISCO: %d" % len(riscos))
for f, q in riscos[:30]:
    print("  %s  %s" % (f, q))
if faltam or falhas_num or riscos:
    sys.exit(1)
