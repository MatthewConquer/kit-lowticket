# -*- coding: utf-8 -*-
"""Aplica a traducao (JSON PT->ES) sobre uma copia da pasta da pagina e roda a lista de risco.
    python loc_aplicar.py <pasta_pt> <pasta_es> <es.json> [lang=es-MX]
"""
import io, json, os, re, shutil, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
src, dst, js = sys.argv[1], sys.argv[2], sys.argv[3]
lang = sys.argv[4] if len(sys.argv) > 4 else "es-MX"
T = json.load(io.open(js, encoding="utf-8"))
vazios = [k for k, v in T.items() if not v.strip()]
if vazios:
    print("SEM TRADUÇÃO (%d):" % len(vazios)); [print("  -", k[:100]) for k in vazios]; sys.exit(1)

PRESERVAR = ("LEIA-ME-ES.txt", "pt-es.json")   # vivem na pasta -es e sobrevivem a regeneracao
guardados = {}
if os.path.isdir(dst):
    for f in PRESERVAR:
        if os.path.exists(os.path.join(dst, f)):
            guardados[f] = io.open(os.path.join(dst, f), "rb").read()
    # imagens-es/: imagens ja regeradas em espanhol (mockups, bonus); sobrevivem e sobrepoem images/
    ov = os.path.join(dst, "imagens-es")
    if os.path.isdir(ov):
        for raiz, _, arqs in os.walk(ov):
            for f in arqs:
                rel = os.path.relpath(os.path.join(raiz, f), ov).replace("\\", "/")
                guardados["imagens-es/" + rel] = io.open(os.path.join(raiz, f), "rb").read()
    shutil.rmtree(dst)
shutil.copytree(src, dst, ignore=shutil.ignore_patterns("*.bak", "PREVIEW-*", "__pycache__"))
for f, conteudo in guardados.items():
    os.makedirs(os.path.dirname(os.path.join(dst, f)), exist_ok=True)
    io.open(os.path.join(dst, f), "wb").write(conteudo)
    if f.startswith("imagens-es/"):
        alvo = os.path.join(dst, "images", f.split("/", 1)[1])
        os.makedirs(os.path.dirname(alvo), exist_ok=True); io.open(alvo, "wb").write(conteudo)
if os.path.abspath(js) != os.path.abspath(os.path.join(dst, "pt-es.json")):
    shutil.copy(js, os.path.join(dst, "pt-es.json"))
hp = os.path.join(dst, "index.html")
s = io.open(hp, encoding="utf-8").read()
usados = {}

def tr(t, ctx):
    k = t.strip()
    if k in T:
        usados[k] = usados.get(k, 0) + 1
        return t.replace(k, T[k])
    return t

s = re.sub(r"<title>(.*?)</title>", lambda m: "<title>" + tr(m.group(1), "title") + "</title>", s, flags=re.S)
s = re.sub(r'(<meta[^>]+(?:name|property)="(?:description|og:title|og:description|twitter:title|twitter:description)"[^>]+content=")([^"]*)(")',
           lambda m: m.group(1) + tr(m.group(2), "meta") + m.group(3), s)
s = re.sub(r'(content=")([^"]*)("[^>]+(?:name|property)="(?:description|og:title|og:description)")',
           lambda m: m.group(1) + tr(m.group(2), "meta") + m.group(3), s)
s = re.sub(r'<html([^>]*)lang="[^"]*"', lambda m: '<html' + m.group(1) + 'lang="%s"' % lang, s, count=1)
i = s.find("<body")
head, body = s[:i], s[i:]
# nao traduzir dentro de <script>/<style>/comentarios: substitui so nos trechos fora deles
partes = re.split(r"(<script.*?</script>|<style.*?</style>|<!--.*?-->)", body, flags=re.S)
for j, p in enumerate(partes):
    if p.startswith(("<script", "<style", "<!--")):
        continue
    p = re.sub(r">([^<>]+)<", lambda m: ">" + tr(m.group(1), "text") + "<", p)
    p = re.sub(r'\b(alt|title|placeholder|aria-label)="([^"]*)"', lambda m: '%s="%s"' % (m.group(1), tr(m.group(2), "attr")), p)
    partes[j] = p
s = head + "".join(partes)
io.open(hp, "w", encoding="utf-8", newline="").write(s)

nao_usados = [k for k in T if k not in usados]
print("traduzidos: %d segmentos; chaves não encontradas no HTML: %d" % (len(usados), len(nao_usados)))
for k in nao_usados: print("  ? não usado:", k[:100])

# ---------- lista de risco ----------
corpo = re.sub(r"<script.*?</script>|<style.*?</style>|<!--.*?-->", "", s[s.find("<body"):], flags=re.S)
texto = re.sub(r"<[^>]+>", " ", corpo)
# o re.sub acima apaga o CONTEUDO das tags, e "corpo" comeca no <body>: sem as tres linhas abaixo,
# alt/title/placeholder, o <title> e a meta description nunca entram na conferencia. Sao justamente
# os lugares onde "esqueci de traduzir" se esconde, porque nao aparecem na tela.
texto += u" " + u" ".join(re.findall(r'\b(?:alt|title|placeholder|aria-label)="([^"]*)"', corpo))
texto += u" " + u" ".join(re.findall(r"<title>(.*?)</title>", head, re.S))
texto += u" " + u" ".join(re.findall(r'<meta[^>]+content="([^"]*)"', head))
riscos = []
for rx, nome in [(r"R\$", "R$ (real brasileiro)"), (r"—", "travessão"), (r"\bvosotros\b|\bos\b(?=\s+(?:gusta|va|ha))", "vosotros"),
                 (r"\bvocê\b|\bvoce\b|\bnão\b|\bnao\b|\bção\b|ções\b|\bcom\b|\bpra\b|\bmais\b|\bmuito\b|\btambém\b|\bagora\b|\bhoje\b", "palavra em português"),
                 (r"\bordenador\b|\bmóvil\b|\bcoche\b", "termo de Espanha"), (r"\bLei\b|9\.610", "lei brasileira")]:
    for m in re.finditer(rx, texto, flags=re.I):
        ctx = texto[max(0, m.start() - 40): m.end() + 40].replace("\n", " ")
        riscos.append("%-24s ...%s..." % (nome, re.sub(r"\s+", " ", ctx)))
h1 = re.search(r"<h1[^>]*>(.*?)</h1>", corpo, re.S)
if h1:
    h1t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h1.group(1))).strip()
    print("H1 (%d caracteres): %s" % (len(h1t), h1t))

# ---------- numeros que mudaram, segmento a segmento ----------
# Le as duas convencoes: PT e es-ES escrevem 20.000 e 1,1 ; es-MX escreve 20,000 e 1.1. Sem isso a
# conferencia acusaria o mesmo valor escrito na convencao do pais.
NUM = re.compile(r"\d{1,3}(?:[.,]\d{3})+(?:[.,]\d+)?|\d+(?:[.,]\d+)*")
MILHAR_PT = re.compile(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?")     # 1.234,56
MILHAR_MX = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?")     # 1,234.56


def _valor(x):
    if MILHAR_PT.fullmatch(x): return float(x.replace(".", "").replace(",", "."))
    if MILHAR_MX.fullmatch(x): return float(x.replace(",", ""))
    return float(x.replace(",", "."))


def valores(t):
    return sorted(_valor(x) for x in NUM.findall(t))


# Nao reprova sozinho: o ticket MUDA de proposito (R$ 97,00 -> MXN) e a garantia pode mudar de prazo.
# Mas prova social, dose, quantidade de modulos e ano nao mudam, e sem esta lista "3.000 alunos"
# virava "4.000" calado. Com --numeros-iguais a lista passa a reprovar.
mudou = []
for k, v in T.items():
    a, b = valores(k), valores(v)
    if a != b:
        mudou.append((sorted(set(a) - set(b)), sorted(set(b) - set(a)), k, v))
if mudou:
    exigir = "--numeros-iguais" in sys.argv
    print(u"números diferentes do PT: %d segmento(s)%s" % (len(mudou), u"  [REPROVA: --numeros-iguais]" if exigir else u"  (confira um a um)"))
    for so_pt, so_es, k, v in mudou[:20]:
        print(u"   só no PT %-18s só no ES %-18s | %s" % (so_pt, so_es, k[:52]))
        print(u"   %52s | %s" % ("", v[:52]))
    if exigir:
        riscos.append(u"%-24s ...%d segmento(s)..." % (u"número diferente do PT", len(mudou)))

print("riscos:", len(riscos))
for r in riscos[:40]: print("  ", r)
print("->", hp)
# Este script sai sempre 0, de proposito: a lista de risco e' para voce ler, nao para bloquear um
# comando seguinte. (As skills irmas frances/ingles/portugues saem 1 quando ha risco; aqui nao, para
# nao quebrar nada que ja' chame este aplicar.py esperando sucesso.)
