# -*- coding: utf-8 -*-
u"""O que e' proprio do portugues do Brasil COMO DESTINO, e vale para todos os scripts desta skill:
idioma de origem, numeros, tipografia e lista de risco. Importado por capturar.py, aplicar.py,
conversoes.py, inventariar.py e conferir_pt.py.

A DIFERENCA DE FUNDO em relacao as skills irmas (latam, frances, ingles): aqui o portugues e' o
DESTINO, nao a origem. Tudo inverte.
  - o risco nao e' "sobrou portugues", e' "sobrou ingles/espanhol/frances";
  - a conversao de numero vai da convencao da origem para a brasileira, e nao o contrario;
  - e, diferente de todas as outras, esta skill TEM uma fase em que o numero MUDA de proposito
    (unidade imperial -> metrica, ticket em USD -> ticket em BRL). Por isso conversoes.py existe:
    numero que muda sem estar no livro-razao e' erro, numero que muda registrado e' decisao.

Numeros, por origem:
    EN  20,000 e 1.1      -> PT  20.000 e 1,1      (inverte os dois separadores)
    ES-MX  20,000 e 1.1   -> PT  20.000 e 1,1      (o Mexico escreve como o ingles)
    ES-ES  20.000 e 1,1   -> PT  20.000 e 1,1      (ja' e' a convencao brasileira)
    FR  20 000 e 1,1      -> PT  20.000 e 1,1      (so' o milhar muda: espaco -> ponto)
valores() le as tres convencoes e devolve o mesmo conjunto, para a conferencia de igualdade:
    valores("20,000") == valores("20.000") == valores("20 000") == [20000.0]

Tipografia brasileira: "R$ 19,90" (simbolo ANTES, COM espaco, ao contrario do ingles), "20%" colado,
travessao permitido em texto corrido e proibido em texto desenhado, aspas retas aceitas.
"""
import re

# ------------------------------------------------------------------ idiomas de origem
# "sobra" = o que denuncia que aquele trecho nao foi traduzido. Listas curtas e de alta confianca:
# palavra que tambem existe em portugues fica FORA (no, do, da, a, e, as, para, por, que, se, me,
# compra, curso, oferta, real, sem, com, tu, mais, menos, base, data, custo, gosto, total, normal).
# Emprestimo consagrado no Brasil tambem fica fora: online, checkout, download, upsell, login, site,
# link, e-mail, web, design, marketing, feedback, kit, pack, app, PDF, case, lead, copy.
_EN = (r"\b(?:the|you|your|yours|yourself|and|with|without|from|this|that|these|those|will|have|has|"
       r"been|were|they|them|their|there|what|when|where|which|who|whose|why|how|about|into|than|"
       r"then|here|more|most|best|better|every|each|some|any|only|just|also|very|much|many|our|ours|"
       r"over|under|after|before|while|because|should|would|could|must|need|want|get|gets|getting|"
       r"make|makes|take|takes|know|learn|start|click|buy|save|free|now|today|days|week|weeks|month|"
       r"months|year|years|money|price|guarantee|lifetime|instant|limited|access|inside|everything|"
       r"anything|anyone|everyone|sign|join|watch|read|discover|proven|secret|simple|easy|quick|"
       r"first|last|next|step|steps|guide|course|lesson|lessons|bonus|bonuses|refund|"
       r"already|still|even|such|both|other|others|same|own|used|using|use|does|doing|being|"
       r"having|whether|though|although|however|instead|through|without|within|around|"
       r"almost|enough|never|always|maybe|please|thanks|hello|welcome|behind|between)\b")
_ES = (r"\b(?:usted|ustedes|haga|clic|aquí|aqui mismo|ahora|hoy|muy|pero|porque no|desde|hasta|entre|"
       r"sobre|según|también|entonces|siempre|nunca|cada|todos los|todas las|los|las|del|unos|unas|"
       r"su|sus|nuestro|nuestra|precio|acceso|garantía|días|gratis|comprar ahora|descuento|"
       r"ventaja|ventajas|ahorra|aprende|descubre|empieza|regístrate|contenido|pago único|"
       r"reembolso|antes|después)\b")
_FR = (r"\b(?:vous|votre|vos|nous|notre|nos|avec|sans|pour|dans|sur|est|sont|c'est|tout|tous|toute|"
       r"toutes|très|aujourd'hui|maintenant|gratuit|gratuite|achat|acheter|prix|garantie|accès|"
       r"jours|formation|découvrez|apprenez|commencez|inscrivez|contenu|paiement|remboursement|"
       r"avant|après|pendant|chaque|toujours|jamais|ainsi|donc|alors|mais|ou bien)\b")

# Cada entrada descreve UM idioma de origem. As chaves de DESTINO (lang, idioma, moeda, simbolo,
# tratamento) sao iguais nas tres, porque o destino aqui e' sempre o Brasil. Elas existem com esses
# nomes para que os scripts forkados das skills irmas (aplicar.py, orquestrar.py, traduzir_pagina.py,
# inventariar.py, conferir_pt.py) rodem sem alteracao: la' eles leem PAISES[<x>]["lang"], ["moeda"],
# ["tratamento"] e ["idioma"] para montar o manifesto e as linhas de idioma dos prompts.
_BR = {"lang": "pt-BR", "idioma": u"português do Brasil", "moeda": "BRL", "simbolo": u"R$",
       "tratamento": u"você"}
ORIGEM = {
    "EN": dict(_BR, nome=u"inglês", lang_origem="en", sobra=_EN, regional=_EN,
               regional_nome=u"palavra em inglês",
               moeda_estrangeira=u"(?<!R)[$£]",
               orgao=r"(?:FDA|FTC|USDA|EPA|IRS|HIPAA|AVMA|RCVS|VMD|DEFRA|APVMA|NHS|CVM)",
               pagamento=r"(?:Klarna|Afterpay|Affirm|Venmo|Zelle|Interac|ACH|wire transfer)"),
    "ES": dict(_BR, nome=u"espanhol", lang_origem="es", sobra=_ES, regional=_ES,
               regional_nome=u"palavra em espanhol",
               moeda_estrangeira=u"(?<!R)[$€]",
               orgao=r"(?:COFEPRIS|SENASICA|SAGARPA|AEMPS|AEAT|SEPRONA|INVIMA|ANMAT|SAG)",
               pagamento=r"(?:Bizum|OXXO|SPEI|Mercado Pago|PSE|Webpay)"),
    "FR": dict(_BR, nome=u"francês", lang_origem="fr", sobra=_FR, regional=_FR,
               regional_nome=u"palavra em francês",
               moeda_estrangeira=u"[€]|(?<!R)[$]",
               orgao=r"(?:ANSES|ANMV|DGAL|AFSCA|AFMPS|OSAV|ACIA|MAPAQ|OMVQ|CNIL)",
               pagamento=r"(?:Bancontact|TWINT|SEPA|Carte Bleue|CB|Interac)"),
}
# apelidos para os scripts que vieram das irmas escrevendo "PAISES" / "pais_de"
PAISES = ORIGEM
ALIAS = {"EN-US": "EN", "EN-GB": "EN", "US": "EN", "GB": "EN", "UK": "EN", "AU": "EN", "CA": "EN",
         "ES-MX": "ES", "ES-ES": "ES", "MX": "ES", "CO": "ES", "AR": "ES", "LATAM": "ES",
         "FR-FR": "FR", "FR-CA": "FR", "QC": "FR", "BE": "FR", "CH": "FR"}


def pais_de(x):
    u"""Apelido de origem_de, para os scripts vindos das skills irmas."""
    return origem_de(x)


def origem_de(x):
    u"""'EN' | 'en-US' | 'US' | 'LATAM' ... -> 'EN' | 'ES' | 'FR' (ingles se nao reconhecer)."""
    if not x: return "EN"
    x = str(x).strip().upper()
    if x in ORIGEM: return x
    if x in ALIAS: return ALIAS[x]
    return ALIAS.get(x.replace("_", "-"), "EN")


def detectar(texto):
    u"""Chuta o idioma de origem pela contagem de marcas de cada um. Devolve (origem, placar).
    Serve para o capturar.py sugerir; a decisao final e' do usuario e vai para o manifesto."""
    placar = {}
    for k, v in ORIGEM.items():
        placar[k] = len(re.findall(v["sobra"], texto, flags=re.I))
    # diacriticos exclusivos desempatam
    placar["ES"] += 3 * len(re.findall(u"[ñ¿¡]", texto))
    placar["FR"] += 3 * len(re.findall(u"[èœëïûù]", texto))
    return max(placar, key=placar.get), placar


# ------------------------------------------------------------------ numeros
ESP = u"[ \u00a0\u202f]"
# um numero em qualquer das convencoes: 20,000 | 20.000 | 20 000 | 1,234.56 | 1.234,56 | 1 234,56 | 1,1 | 1.1
NUM = re.compile(u"\\d{1,3}(?:[.,%s]\\d{3})+(?:[.,]\\d+)?|\\d+(?:[.,]\\d+)*" % ESP[1:-1])
MILHAR_PT = re.compile(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?")
MILHAR_EN = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?")
MILHAR_FR = re.compile(u"\\d{1,3}(?:%s\\d{3})+(?:,\\d+)?" % ESP)
SO_NUMERO = re.compile(u"[\\d\\s\u00a0\u202f.,%/x\u00d7:\\-\u2013]+")


def valor(x):
    u"""Le as tres convencoes e devolve o mesmo float.
    '20,000'->20000 ; '20.000'->20000 ; '20 000'->20000 ; '1,1'->1.1 ; '1.1'->1.1 ; '1,234.56'->1234.56."""
    if MILHAR_FR.fullmatch(x):
        return float(re.sub(ESP, "", x).replace(",", "."))
    x = re.sub(ESP, "", x)
    if MILHAR_PT.fullmatch(x):
        return float(x.replace(".", "").replace(",", "."))
    if MILHAR_EN.fullmatch(x):
        return float(x.replace(",", ""))
    return float(x.replace(",", "."))


def valores(t):
    u"""Conjunto ordenado dos numeros de um texto (qualquer convencao), para a conferencia."""
    return sorted(valor(x) for x in NUM.findall(t))


def conv_num(t, origem="EN", nbsp=False):
    u"""Convencao da origem -> brasileira. 20,000 -> 20.000 ; 1.1 -> 1,1 ; 20 000 -> 20.000.
    Nao inventa separador: 20000 e 2024 ficam como estao (senao o ano vira 2.024).
    Ja' escrito em portugues (20.000 / 1,1) passa intacto.
    ES-ES ja' e' a convencao brasileira: origem='ES' so' converte o que estiver em formato ingles.
    nbsp nao tem uso no portugues; o parametro existe para a assinatura ser a das skills irmas."""
    o = origem_de(origem)

    def f(m):
        x = m.group(0)
        if MILHAR_FR.fullmatch(x):              # 20 000 -> 20.000 (o decimal ja' e' virgula)
            return re.sub(ESP, u".", x)
        if MILHAR_PT.fullmatch(x):              # ja' brasileiro
            return x
        if MILHAR_EN.fullmatch(x):              # 1,234.56 -> 1.234,56
            inteiro, _, dec = x.partition(".")
            return inteiro.replace(",", ".") + ((u"," + dec) if dec else u"")
        if o in ("EN", "ES") and re.fullmatch(r"\d+\.\d{1,2}", x):   # 1.1 | 19.90 -> 1,1 | 19,90
            return x.replace(".", ",")
        return x
    return NUM.sub(f, t)


# ------------------------------------------------------------------ tipografia
def tipografia(t, nbsp=False):
    u"""Tipografia brasileira: R$ com espaco depois e ANTES do numero, % colado, sem espaco antes de
    ; : ! ? (habito frances), aspas retas. Nao toca em URL (http://) nem em hora (14:30)."""
    t = re.sub(u"%s+([;!?])" % ESP, r"\1", t)                       # tira o espaco frances
    t = re.sub(u"%s+:(?=%s|$)" % (ESP, ESP), u":", t)
    t = re.sub(u"(?<=\\d)%s+%%" % ESP, u"%", t)                     # 20 % -> 20%
    t = re.sub(u"(\\d[\\d.,]*)%s*R\\$" % ESP, lambda m: u"R$ " + m.group(1), t)   # 19,90 R$ -> R$ 19,90
    t = re.sub(u"R\\$%s*(?=\\d)" % ESP, u"R$ ", t)                  # R$19,90 -> R$ 19,90
    t = re.sub(u"[\u201c\u201d]", u'"', t)                          # aspas curvas -> retas
    t = re.sub(u"\u2019", u"'", t)
    t = re.sub(u"[ ]%s" % ESP, u" ", t)
    return t


# ------------------------------------------------------------------ risco
# diacriticos que nao existem no portugues: denunciam espanhol ou frances sobrando
DIACRITICO_ESTRANGEIRO = re.compile(u"[ñ¿¡èœëïûùÿ]")
# medida imperial: o numero PRECISA mudar, e a mudanca precisa estar no livro-razao
IMPERIAL = re.compile(u"(?i)\\b\\d+(?:[.,]\\d+)?\\s?(?:lbs?|pounds?|oz|ounces?|ft|feet|inch|inches|"
                      u"miles?|°F|gal|gallons?|yards?|acres?|stones?)\\b")
DATA_ESTRANGEIRA = re.compile(u"\\b(?:0?[1-9]|1[0-2])/(?:0?[1-9]|[12]\\d|3[01])/(?:19|20)\\d\\d\\b")
# lei, orgao e pagamento que o brasileiro nao reconhece
UNIVERSAL_ORGAO = re.compile(r"\b(?:FDA|FTC|USDA|EPA|IRS|HIPAA|AVMA|RCVS|VMD|DEFRA|APVMA|NHS|CVM|"
                             r"ANSES|ANMV|DGAL|AFSCA|COFEPRIS|SENASICA|INVIMA|ANMAT|GDPR|CCPA)\b")
UNIVERSAL_PAG = re.compile(r"\b(?:Klarna|Afterpay|Affirm|Venmo|Zelle|Interac|Bizum|OXXO|SPEI|"
                           r"Bancontact|TWINT|SEPA|Carte Bleue|wire transfer|ACH)\b")


def riscos(texto, origem="EN", desenhado=False):
    u"""Lista de (nome, trecho) que reprova a peca. Vazia = passou.
    desenhado=True endurece: travessao reprova no texto que vai dentro da imagem."""
    o = ORIGEM[origem_de(origem)]
    out = []
    for m in re.finditer(o["sobra"], texto, flags=re.I):
        out.append((u"palavra em %s" % o["nome"], _ctx(texto, m)))
    for m in DIACRITICO_ESTRANGEIRO.finditer(texto):
        out.append((u"acento que o português não tem", _ctx(texto, m)))
    for m in re.finditer(o["moeda_estrangeira"], texto):
        out.append((u"moeda estrangeira (a oferta é em BRL)", _ctx(texto, m)))
    for m in UNIVERSAL_ORGAO.finditer(texto):
        out.append((u"órgão estrangeiro (o brasileiro não reconhece)", _ctx(texto, m)))
    for m in UNIVERSAL_PAG.finditer(texto):
        out.append((u"pagamento estrangeiro", _ctx(texto, m)))
    for m in IMPERIAL.finditer(texto):
        out.append((u"medida imperial (converta: conversoes.py converter)", _ctx(texto, m)))
    if desenhado:
        for m in re.finditer(u"\u2014", texto):
            out.append((u"travessão em texto desenhado", _ctx(texto, m)))
    return out


def avisos(texto):
    u"""Nao reprova, mas aparece: data ambigua, espaco antes de pontuacao, numero colado em %,
    aspa curva e decimal com ponto (suspeita de numero nao convertido)."""
    out = []
    for m in DATA_ESTRANGEIRA.finditer(texto):
        out.append((u"data no formato estrangeiro (MM/DD?)", _ctx(texto, m)))
    for m in re.finditer(u"[A-Za-zÀ-ÿ]%s[;:!?]" % ESP, texto):
        out.append((u"espaço antes da pontuação (hábito francês)", _ctx(texto, m)))
    for m in re.finditer(u"\\d%s%%" % ESP, texto):
        out.append((u"espaço antes de % (o português cola)", _ctx(texto, m)))
    for m in re.finditer(u"[\u201c\u201d\u2019]", texto):
        out.append((u"aspa/apóstrofo curvo (o português usa reto)", _ctx(texto, m)))
    for m in re.finditer(u"\\b\\d+\\.\\d{1,2}\\b(?!\\d)", texto):
        out.append((u"decimal com ponto (converteu?)", _ctx(texto, m)))
    return out


def _ctx(texto, m, n=40):
    return re.sub(r"\s+", " ", texto[max(0, m.start() - n): m.end() + n])


# ------------------------------------------------------------------ linhas de idioma nos prompts
def linhas_idioma(origem="EN"):
    o = ORIGEM[origem_de(origem)]
    return [
        (u"Idioma: %s." % o["nome"], u"Idioma: português do Brasil. Nenhum texto em %s." % o["nome"]),
        (u"Todo o texto em %s" % o["nome"], u"Todo o texto em português do Brasil"),
        (u"Language: English.", u"Idioma: português do Brasil. Nenhum texto em inglês."),
        (u"All text in English", u"Todo o texto em português do Brasil"),
    ]


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    t = sys.argv[1] if len(sys.argv) > 1 else \
        u"Over 3,000 vets. Dose: 1.1 mg/kg or 20,000 IU. Only $19.90 today. Weight: 12 lbs. FDA approved."
    o, placar = detectar(t)
    print(u"origem    :", o, placar)
    print(u"conv_num  :", conv_num(t, o))
    print(u"tipografia:", tipografia(conv_num(t, o)))
    print(u"valores   :", valores(t), u"==", valores(conv_num(t, o)))
    print(u"riscos    :", len(riscos(conv_num(t, o), o)))
    for n, c in riscos(conv_num(t, o), o)[:6]: print(u"   %-46s %s" % (n, c[:60]))
