# -*- coding: utf-8 -*-
"""Aplica a traducao (JSON ORIGEM->PT) sobre uma copia da pasta da pagina, insere a tipografia brasileira e roda
a lista de risco.
    python aplicar.py <pasta_origem> <pasta_br> <origem-pt.json> [EN|ES|FR]

O ultimo argumento e' o IDIOMA DE ORIGEM (EN | ES | FR): decide que palavra estrangeira reprova
e de que convencao os numeros vem. Padrao EN.
Tipografia inserida automaticamente: "R$ 19,90" (simbolo antes, com espaco), "20%" colado, sem espaco
antes de ; : ! ? (habito frances), aspas retas. Numeros convertidos da convencao da origem para a
brasileira (EN 20,000 -> 20.000 ; EN 1.1 -> 1,1 ; FR 20 000 -> 20.000). Corrija no JSON, nunca no HTML.
O lang da pagina vira pt-BR seja qual for a origem.
"""
import io, json, os, re, shutil, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pt_comum as F

src, dst, js = sys.argv[1], sys.argv[2], sys.argv[3]
lang = sys.argv[4] if len(sys.argv) > 4 else "EN"
origem = F.origem_de(lang)
T = json.load(io.open(js, encoding="utf-8"))
vazios = [k for k, v in T.items() if not v.strip()]
if vazios:
    print("SEM TRADUÇÃO (%d):" % len(vazios)); [print("  -", k[:100]) for k in vazios]; sys.exit(1)

PRESERVAR = ("LEIA-ME-BR.txt", "origem-pt.json")   # vivem na pasta -br e sobrevivem a regeneracao
guardados = {}
if os.path.isdir(dst):
    for f in PRESERVAR:
        if os.path.exists(os.path.join(dst, f)):
            guardados[f] = io.open(os.path.join(dst, f), "rb").read()
    # imagens-br/: imagens ja regeradas em portugues (mockups, bonus); sobrevivem e sobrepoem images/
    ov = os.path.join(dst, "imagens-br")
    if os.path.isdir(ov):
        for raiz, _, arqs in os.walk(ov):
            for f in arqs:
                rel = os.path.relpath(os.path.join(raiz, f), ov).replace("\\", "/")
                guardados["imagens-br/" + rel] = io.open(os.path.join(raiz, f), "rb").read()
    shutil.rmtree(dst)
shutil.copytree(src, dst, ignore=shutil.ignore_patterns("*.bak", "PREVIEW-*", "__pycache__"))
for f, conteudo in guardados.items():
    os.makedirs(os.path.dirname(os.path.join(dst, f)), exist_ok=True)
    io.open(os.path.join(dst, f), "wb").write(conteudo)
    if f.startswith("imagens-br/"):
        alvo = os.path.join(dst, "images", f.split("/", 1)[1])
        os.makedirs(os.path.dirname(alvo), exist_ok=True); io.open(alvo, "wb").write(conteudo)
if os.path.abspath(js) != os.path.abspath(os.path.join(dst, "origem-pt.json")):
    shutil.copy(js, os.path.join(dst, "origem-pt.json"))
hp = os.path.join(dst, "index.html")
s = io.open(hp, encoding="utf-8").read()
usados, tipografados = {}, 0


def tr(t, ctx):
    global tipografados
    k = t.strip()
    if k in T:
        usados[k] = usados.get(k, 0) + 1
        br = F.tipografia(F.conv_num(T[k], origem, nbsp=True), nbsp=True)
        if br != T[k]: tipografados += 1
        return t.replace(k, br)
    return t

s = re.sub(r"<title>(.*?)</title>", lambda m: "<title>" + tr(m.group(1), "title") + "</title>", s, flags=re.S)
s = re.sub(r'(<meta[^>]+(?:name|property)="(?:description|og:title|og:description|twitter:title|twitter:description)"[^>]+content=")([^"]*)(")',
           lambda m: m.group(1) + tr(m.group(2), "meta") + m.group(3), s)
s = re.sub(r'(content=")([^"]*)("[^>]+(?:name|property)="(?:description|og:title|og:description)")',
           lambda m: m.group(1) + tr(m.group(2), "meta") + m.group(3), s)
s = re.sub(r'<html([^>]*)lang="[^"]*"', lambda m: '<html' + m.group(1) + 'lang="%s"' % F.ORIGEM[origem]["lang"], s, count=1)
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
print("traduzidos: %d segmentos (%d receberam tipografia brasileira); chaves não encontradas no HTML: %d" % (len(usados), tipografados, len(nao_usados)))
for k in nao_usados: print("  ? não usado:", k[:100])

# ---------- lista de risco ----------
corpo = re.sub(r"<script.*?</script>|<style.*?</style>|<!--.*?-->", "", s[s.find("<body"):], flags=re.S)
texto = re.sub(r"<[^>]+>", " ", corpo)
# atributos visiveis (alt, title, placeholder, aria-label), <title> e meta description tambem entram na conferencia
texto += u" " + u" ".join(re.findall(r'\b(?:alt|title|placeholder|aria-label)="([^"]*)"', corpo))
texto += u" " + u" ".join(re.findall(r"<title>(.*?)</title>", head, re.S))
texto += u" " + u" ".join(re.findall(r'<meta[^>]+content="([^"]*)"', head))
riscos = F.riscos(texto, origem)
avisos = F.avisos(texto)
h1 = re.search(r"<h1[^>]*>(.*?)</h1>", corpo, re.S)
if h1:
    h1t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h1.group(1))).strip()
    print("H1 (%d caracteres%s): %s" % (len(h1t), u", acima de 100: encurte" if len(h1t) > 100 else u"", h1t))
print(u"origem: %s  ->  destino: %s (%s, %s)" % (F.ORIGEM[origem]["nome"], F.ORIGEM[origem]["idioma"], F.ORIGEM[origem]["lang"], F.ORIGEM[origem]["moeda"]))

# ---------- numeros que mudaram, segmento a segmento ----------
# Nao reprova sozinho: o ticket MUDA de proposito ($27 -> R$ 97) e a garantia pode mudar de prazo.
# Mas prova social, dose, quantidade de modulos e ano nao mudam, e sem esta lista "3.000 alunos" virava
# "4.000 alunos" calado. Com --numeros-iguais a lista passa a reprovar (use quando o ticket ja' estiver certo).
mudou = []
for k, v in T.items():
    a, b = F.valores(k), F.valores(F.conv_num(v, origem))
    if a != b:
        mudou.append((sorted(set(a) - set(b)), sorted(set(b) - set(a)), k, v))
if mudou:
    exigir = "--numeros-iguais" in sys.argv
    print(u"números diferentes da origem: %d segmento(s)%s" % (len(mudou), u"  [REPROVA: --numeros-iguais]" if exigir else u"  (confira um a um)"))
    for so_origem, so_br, k, v in mudou[:20]:
        print(u"   só na origem %-15s só no BR %-15s | %s" % (so_origem, so_br, k[:52]))
        print(u"   %52s | %s" % ("", v[:52]))
    if exigir:
        riscos.append((u"número diferente da origem", u"%d segmento(s)" % len(mudou)))

print("riscos:", len(riscos))
for nome, ctx in riscos[:40]: print("   %-26s ...%s..." % (nome, ctx))
if avisos:
    print("avisos (não reprovam):", len(avisos))
    for nome, ctx in avisos[:20]: print("   %-26s ...%s..." % (nome, ctx))
print("->", hp)
sys.exit(1 if riscos else 0)
