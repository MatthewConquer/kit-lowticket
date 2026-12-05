# -*- coding: utf-8 -*-
u"""O livro-razao dos numeros que MUDAM de proposito.

Nas skills irmas (latam, frances, ingles) a regra e' absoluta: nenhum numero muda. Aqui nao da': trazer
uma oferta gringa para o Brasil obriga a mexer em numero em quatro lugares, e todos os quatro sao
decisao, nao traducao:

    unidade   12 lbs -> 5,4 kg ; 350 °F -> 175 °C ; 6 ft -> 1,83 m
    ticket    $27 -> R$ 97 (NAO e' cambio: e' posicionamento no mercado brasileiro)
    garantia  30-day -> 7 dias (CDC art. 49) ou os 30 que voce escolher manter
    prazo     "ships in 3 business days" -> o prazo do SEU fornecedor

Sem registro, um numero mudado e' indistinguivel de um erro de traducao, e seis meses depois ninguem
sabe se "5,4 kg" veio de 12 lbs ou de um deslize. Com registro, a conferencia final consegue dizer:
estes numeros mudaram, e cada um tem dono e motivo.

    python conversoes.py registrar "<Oferta>" --de "12 lbs" --para "5,4 kg" --tipo unidade --por "conversao exata"
    python conversoes.py listar "<Oferta>"
    python conversoes.py conferir "<Oferta>" <pasta_br>
        le a pagina BR, compara com a pagina de origem numero a numero e diz: (a) quais mudaram e estao
        no livro-razao (ok), (b) quais mudaram e NAO estao (erro), (c) quais estao no livro e nao
        aparecem mais na pagina (registro orfao).
    python conversoes.py converter "12 lbs"
        so' a conta, para voce conferir antes de registrar.
"""
import io, json, os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import pt_comum as F

DL = os.environ.get("OFERTAS_DIR", os.path.join(os.path.expanduser("~"), "Downloads"))
TIPOS = ("unidade", "ticket", "garantia", "prazo", "outro")

# fator para a unidade metrica; (fator, unidade, casas)
UNIDADES = {
    "lb": (0.45359237, "kg", 1), "lbs": (0.45359237, "kg", 1), "pound": (0.45359237, "kg", 1),
    "pounds": (0.45359237, "kg", 1), "oz": (28.349523125, "g", 0), "ounce": (28.349523125, "g", 0),
    "ounces": (28.349523125, "g", 0), "ft": (0.3048, "m", 2), "feet": (0.3048, "m", 2),
    "foot": (0.3048, "m", 2), "inch": (2.54, "cm", 1), "inches": (2.54, "cm", 1), "in": (2.54, "cm", 1),
    "mile": (1.609344, "km", 1), "miles": (1.609344, "km", 1), "yard": (0.9144, "m", 2),
    "yards": (0.9144, "m", 2), "gal": (3.785411784, "L", 1), "gallon": (3.785411784, "L", 1),
    "gallons": (3.785411784, "L", 1), "acre": (0.404686, "ha", 2), "acres": (0.404686, "ha", 2),
    "stone": (6.35029318, "kg", 1), "stones": (6.35029318, "kg", 1),
}
FAHRENHEIT = re.compile(u"(?i)(-?\\d+(?:[.,]\\d+)?)\\s?°?\\s?F\\b")
MEDIDA = re.compile(u"(?i)(\\d+(?:[.,]\\d+)?)\\s?(%s)\\b" % u"|".join(sorted(UNIDADES, key=len, reverse=True)))


def _br(x, casas):
    return (u"%.*f" % (casas, x)).replace(".", ",").rstrip("0").rstrip(",") if casas else u"%d" % round(x)


def converter(texto):
    u"""Troca toda medida imperial pela metrica e devolve (texto_novo, [(de, para), ...])."""
    trocas = []

    def f_temp(m):
        c = (F.valor(m.group(1)) - 32) * 5.0 / 9.0
        novo = u"%s °C" % _br(c, 0)
        trocas.append((m.group(0), novo))
        return novo

    def f_med(m):
        fator, uni, casas = UNIDADES[m.group(2).lower()]
        novo = u"%s %s" % (_br(F.valor(m.group(1)) * fator, casas), uni)
        trocas.append((m.group(0), novo))
        return novo

    t = FAHRENHEIT.sub(f_temp, texto)
    t = MEDIDA.sub(f_med, t)
    return t, trocas


# ------------------------------------------------------------------ livro-razao
def _caminho(oferta):
    return os.path.join(DL, "BR - " + oferta, "CONVERSOES.md")


def _ler(oferta):
    p = _caminho(oferta)
    if not os.path.exists(p):
        return []
    out = []
    for l in io.open(p, encoding="utf-8"):
        m = re.match(r"\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]+?)\s*\|\s*([^|]*?)\s*\|\s*$", l)
        if m and m.group(1) not in ("de", "---", ":---"):
            out.append({"de": m.group(1), "para": m.group(2), "tipo": m.group(3), "por": m.group(4)})
    return out


def _gravar(oferta, linhas):
    p = _caminho(oferta)
    os.makedirs(os.path.dirname(p), exist_ok=True)
    cab = [u"# Números que mudaram de propósito: %s" % oferta, u"",
           u"Toda linha aqui é uma DECISÃO, não uma tradução. Número que mudou e não está nesta tabela",
           u"é erro, e o `conferir` acusa. Número que está aqui e sumiu da página é registro órfão:",
           u"apague a linha ou devolva o número.", u"",
           u"| de | para | tipo | por quê |", u"|---|---|---|---|"]
    for r in linhas:
        cab.append(u"| %s | %s | %s | %s |" % (r["de"], r["para"], r["tipo"], r["por"]))
    cab += [u"", u"Tipos: unidade, ticket, garantia, prazo, outro.", u"",
            u"O ticket brasileiro **não é o gringo convertido pelo câmbio**. É preço de mercado, decidido",
            u"por você, e a linha aqui registra o de-para para a conferência, não a conta.", u""]
    io.open(p, "w", encoding="utf-8", newline="").write(u"\n".join(cab))
    return p


def registrar(oferta, de, para, tipo, por):
    if tipo not in TIPOS:
        print(u"tipo tem que ser um de: %s" % u", ".join(TIPOS)); sys.exit(1)
    linhas = _ler(oferta)
    linhas = [l for l in linhas if l["de"] != de]
    linhas.append({"de": de, "para": para, "tipo": tipo, "por": por})
    print(u"registrado em %s" % _gravar(oferta, linhas))
    listar(oferta)


def listar(oferta):
    linhas = _ler(oferta)
    print(u"\n%d conversão(ões) registrada(s) em %s" % (len(linhas), _caminho(oferta)))
    for l in linhas:
        print(u"  %-22s -> %-22s [%s] %s" % (l["de"][:22], l["para"][:22], l["tipo"], l["por"][:44]))
    return linhas


def _texto(pasta):
    u"""Corpo + atributos visiveis + <title> e <meta>: o numero da headline mora tanto no H1 quanto no
    title, e um ticket esquecido na meta description vai para o Google em dolar."""
    h = io.open(os.path.join(pasta, "index.html"), encoding="utf-8", errors="replace").read()
    i = h.find("<body")
    cabeca, corpo = (h[:i], h[i:]) if i > 0 else (u"", h)
    corpo = re.sub(r"<script.*?</script>|<style.*?</style>|<!--.*?-->", " ", corpo, flags=re.S)
    t = re.sub(r"<[^>]+>", " ", corpo)
    t += u" " + u" ".join(re.findall(r'\b(?:alt|title|placeholder|aria-label)="([^"]*)"', corpo))
    t += u" " + u" ".join(re.findall(r"<title>(.*?)</title>", cabeca, re.S))
    t += u" " + u" ".join(re.findall(r'<meta[^>]+content="([^"]*)"', cabeca))
    return t


def conferir(oferta, pasta_br):
    org = json.load(io.open(os.path.join(DL, "BR - " + oferta, "ORIGEM.json"), encoding="utf-8"))
    a = set(F.valores(_texto(org["pasta_origem"])))
    b = set(F.valores(_texto(pasta_br)))
    livro = _ler(oferta)
    # os numeros que o livro-razao explica, dos dois lados
    exp_de = set(v for l in livro for v in F.valores(l["de"]))
    exp_para = set(v for l in livro for v in F.valores(l["para"]))
    sumiu = sorted(a - b)
    surgiu = sorted(b - a)
    ok_sumiu = [x for x in sumiu if x in exp_de]
    ok_surgiu = [x for x in surgiu if x in exp_para]
    erro_sumiu = [x for x in sumiu if x not in exp_de]
    erro_surgiu = [x for x in surgiu if x not in exp_para]
    orfao = [l for l in livro if not (set(F.valores(l["para"])) & b)]

    print(u"\n%s: %d números na origem, %d na página BR" % (oferta, len(a), len(b)))
    print(u"  explicados pelo livro-razão: %d sumiram, %d surgiram" % (len(ok_sumiu), len(ok_surgiu)))
    if erro_sumiu:
        print(u"  ERRO: sumiram da página BR e não estão em CONVERSOES.md: %s" % erro_sumiu[:25])
    if erro_surgiu:
        print(u"  ERRO: surgiram na página BR e não estão em CONVERSOES.md: %s" % erro_surgiu[:25])
    for l in orfao:
        print(u"  registro órfão: '%s -> %s' não aparece mais na página" % (l["de"], l["para"]))
    if not erro_sumiu and not erro_surgiu and not orfao:
        print(u"  OK: todo número que mudou tem dono.")
    return 1 if (erro_sumiu or erro_surgiu) else 0


if __name__ == "__main__":
    a = sys.argv[1:]
    def opt(k, d=None):
        return a[a.index(k) + 1] if k in a else d
    if not a:
        print(__doc__); sys.exit(0)
    if a[0] == "registrar":
        registrar(a[1], opt("--de"), opt("--para"), opt("--tipo", "outro"), opt("--por", u"(sem motivo registrado)"))
    elif a[0] == "listar":
        listar(a[1])
    elif a[0] == "conferir":
        sys.exit(conferir(a[1], a[2]))
    elif a[0] == "converter":
        novo, trocas = converter(a[1])
        print(novo)
        for de, para in trocas:
            print(u"  %s -> %s" % (de, para))
    else:
        print(__doc__)
