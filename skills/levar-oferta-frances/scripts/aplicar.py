# -*- coding: utf-8 -*-
"""Aplica a traducao (JSON PT->FR) sobre uma copia da pasta da pagina, insere a tipografia francesa e roda
a lista de risco.
    python aplicar.py <pasta_pt> <pasta_fr> <pt-fr.json> [fr-FR|fr-CA|fr-BE|fr-CH]

O lang escolhe o pais de referencia (fr_comum.PAYS): decide o regionalismo que reprova (quebequismo numa
pagina para a Franca; anglicismo numa pagina para o Quebec). Padrao fr-FR.
Tipografia inserida automaticamente nos textos traduzidos (U+00A0): espaco antes de ; : ! ?, entre numero
e % / EUR, dentro de « », e no milhar (20 000). Corrija no JSON, nunca no HTML gerado.
"""
import io, json, os, re, shutil, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import fr_comum as F

src, dst, js = sys.argv[1], sys.argv[2], sys.argv[3]
lang = sys.argv[4] if len(sys.argv) > 4 else "fr-FR"
pays = F.pays_de(lang)
T = json.load(io.open(js, encoding="utf-8"))
vazios = [k for k, v in T.items() if not v.strip()]
if vazios:
    print("SEM TRADUÇÃO (%d):" % len(vazios)); [print("  -", k[:100]) for k in vazios]; sys.exit(1)

PRESERVAR = ("LEIA-ME-FR.txt", "pt-fr.json")   # vivem na pasta -fr e sobrevivem a regeneracao
guardados = {}
if os.path.isdir(dst):
    for f in PRESERVAR:
        if os.path.exists(os.path.join(dst, f)):
            guardados[f] = io.open(os.path.join(dst, f), "rb").read()
    # imagens-fr/: imagens ja regeradas em frances (mockups, bonus); sobrevivem e sobrepoem images/
    ov = os.path.join(dst, "imagens-fr")
    if os.path.isdir(ov):
        for raiz, _, arqs in os.walk(ov):
            for f in arqs:
                rel = os.path.relpath(os.path.join(raiz, f), ov).replace("\\", "/")
                guardados["imagens-fr/" + rel] = io.open(os.path.join(raiz, f), "rb").read()
    shutil.rmtree(dst)
shutil.copytree(src, dst, ignore=shutil.ignore_patterns("*.bak", "PREVIEW-*", "__pycache__"))
for f, conteudo in guardados.items():
    os.makedirs(os.path.dirname(os.path.join(dst, f)), exist_ok=True)
    io.open(os.path.join(dst, f), "wb").write(conteudo)
    if f.startswith("imagens-fr/"):
        alvo = os.path.join(dst, "images", f.split("/", 1)[1])
        os.makedirs(os.path.dirname(alvo), exist_ok=True); io.open(alvo, "wb").write(conteudo)
if os.path.abspath(js) != os.path.abspath(os.path.join(dst, "pt-fr.json")):
    shutil.copy(js, os.path.join(dst, "pt-fr.json"))
hp = os.path.join(dst, "index.html")
s = io.open(hp, encoding="utf-8").read()
usados, tipografados = {}, 0


def tr(t, ctx):
    global tipografados
    k = t.strip()
    if k in T:
        usados[k] = usados.get(k, 0) + 1
        fr = F.tipografia(F.conv_num(T[k], nbsp=True), nbsp=True)
        if fr != T[k]: tipografados += 1
        return t.replace(k, fr)
    return t

s = re.sub(r"<title>(.*?)</title>", lambda m: "<title>" + tr(m.group(1), "title") + "</title>", s, flags=re.S)
s = re.sub(r'(<meta[^>]+(?:name|property)="(?:description|og:title|og:description|twitter:title|twitter:description)"[^>]+content=")([^"]*)(")',
           lambda m: m.group(1) + tr(m.group(2), "meta") + m.group(3), s)
s = re.sub(r'(content=")([^"]*)("[^>]+(?:name|property)="(?:description|og:title|og:description)")',
           lambda m: m.group(1) + tr(m.group(2), "meta") + m.group(3), s)
s = re.sub(r'<html([^>]*)lang="[^"]*"', lambda m: '<html' + m.group(1) + 'lang="%s"' % F.PAYS[pays]["lang"], s, count=1)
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
print("traduzidos: %d segmentos (%d receberam tipografia francesa); chaves não encontradas no HTML: %d" % (len(usados), tipografados, len(nao_usados)))
for k in nao_usados: print("  ? não usado:", k[:100])

# ---------- lista de risco ----------
corpo = re.sub(r"<script.*?</script>|<style.*?</style>|<!--.*?-->", "", s[s.find("<body"):], flags=re.S)
texto = re.sub(r"<[^>]+>", " ", corpo)
# atributos visiveis (alt, title, placeholder, aria-label), <title> e meta description tambem entram na conferencia
texto += u" " + u" ".join(re.findall(r'\b(?:alt|title|placeholder|aria-label)="([^"]*)"', corpo))
texto += u" " + u" ".join(re.findall(r"<title>(.*?)</title>", head, re.S))
texto += u" " + u" ".join(re.findall(r'<meta[^>]+content="([^"]*)"', head))
riscos = F.riscos(texto, pays)
avisos = F.avisos(texto)
h1 = re.search(r"<h1[^>]*>(.*?)</h1>", corpo, re.S)
if h1:
    h1t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h1.group(1))).strip()
    print("H1 (%d caracteres%s): %s" % (len(h1t), u", acima de 100: encurte" if len(h1t) > 100 else u"", h1t))
print(u"país de referência: %s (%s, %s, %s)" % (F.PAYS[pays]["nom"], F.PAYS[pays]["lang"], F.PAYS[pays]["moeda"], F.PAYS[pays]["tratamento"]))

# ---------- numeros que mudaram, segmento a segmento ----------
# Os entregaveis ja abortavam quando o conjunto de numeros diferia do PT; a PAGINA nao conferia nada,
# e "3.000 alunos" podia virar "4.000" calado. Aqui nao reprova sozinho, porque o ticket MUDA de
# proposito (R$ 97,00 -> 19,90 EUR) e a garantia pode mudar de prazo: a lista aparece para voce olhar
# uma a uma. Com --numeros-iguais ela passa a reprovar (use depois que o ticket ja' estiver certo).
mudou = []
for k, v in T.items():
    a, b = F.valores(k), F.valores(F.conv_num(v))
    if a != b:
        mudou.append((sorted(set(a) - set(b)), sorted(set(b) - set(a)), k, v))
if mudou:
    exigir = "--numeros-iguais" in sys.argv
    print(u"números diferentes do PT: %d segmento(s)%s" % (len(mudou), u"  [REPROVA: --numeros-iguais]" if exigir else u"  (confira um a um)"))
    for so_pt, so_fr, k, v in mudou[:20]:
        print(u"   só no PT %-18s só no FR %-18s | %s" % (so_pt, so_fr, k[:52]))
        print(u"   %52s | %s" % ("", v[:52]))
    if exigir:
        riscos.append((u"número diferente do PT", u"%d segmento(s)" % len(mudou)))

print("riscos:", len(riscos))
for nome, ctx in riscos[:40]: print("   %-26s ...%s..." % (nome, ctx))
if avisos:
    print("avisos (não reprovam):", len(avisos))
    for nome, ctx in avisos[:20]: print("   %-26s ...%s..." % (nome, ctx))
print("->", hp)
sys.exit(1 if riscos else 0)
