# -*- coding: utf-8 -*-
u"""O que e' proprio do ingles e vale para todos os scripts desta skill: pais de referencia, numeros,
tipografia e lista de risco. Importado por aplicar.py (pagina), aplicar_prompts.py, aplicar_py.py,
aplicar_vb.py, traduzir_pagina.py, empacotar_prompts.py, inventariar.py e conferir_en.py.

A DIFERENCA QUE MAIS PEGA, e que o pipeline frances nao tinha: o ingles INVERTE os dois separadores.
    PT  20.000 e 1,1      ->  EN  20,000 e 1.1
No frances so' o milhar mudava (a virgula decimal era a mesma), entao la' bastava trocar o ponto por
espaco. Aqui os dois papeis se invertem, e "1,1" lido com regra inglesa vira mil e cem. Por isso
valores() le AS DUAS convencoes e devolve o mesmo conjunto:
    valores("20.000") == valores("20,000") == [20000.0]
    valores("1,1")    == valores("1.1")    == [1.1]
    conv_num("20.000 IU and 1,1 mg/kg")    -> "20,000 IU and 1.1 mg/kg"
Ambiguidade assumida: "1,500" e' lido como milhar ingles (1500), nao como decimal portugues de tres
casas. Se a peca tiver mesmo 1,500 kg no PT, escreva 1.5 no JSON.

Tipografia: sem espaco antes de ; : ! ? (o inverso do frances), simbolo de moeda ANTES do numero e
colado ($19.90), 20% colado, aspas curvas e apostrofo tipografico.

Risco: acento (o ingles praticamente nao tem: ver ACENTO_OK), palavra portuguesa, R$, travessao,
lei/pagamento do Brasil, sobra de espanhol/frances (n~, ¿, «), moeda fora do pais e grafia do pais
errado (color numa pagina para o Reino Unido, colour numa pagina para os EUA).
"""
import re

# ------------------------------------------------------------------ paises
# "regional" = a grafia do OUTRO padrao, a que reprova nesta pagina. Listas curtas e de alta confianca:
# -ize/-ise ficam de fora do Reino Unido de proposito (Oxford escreve -ize; so' a Australia prefere -ise).
_UK_SO = (r"colour\w*|\bfavour\w*|\bbehaviour\w*|\blabour\w*|\bhonour\w*|"
          r"\bflavour\w*|\bneighbour\w*|\bhumour\w*|\brumour\w*|\bodour\w*|\barmour\w*|\bharbour\w*|"
          r"\bcentres?\b|\btheatres?\b|\blitres?\b|\bmetres?\b|\bfibres?\b|\bcalibres?\b|"
          r"\bcatalogues?\b|\bdefence\b|\boffence\b|\blicence\b|\bpractis\w+|\benrolment\b|\bfulfilment\b|"
          r"\binstalments?\b|\bskilful\b|\btravell\w+|\bcancell\w+|\blabell\w+|\bmodelling\b|\bcounsellors?\b|"
          r"\bjewellery\b|\bageing\b|\bgrey\b|\bwhilst\b|\bamongst\b|\bmaths\b|\baluminium\b|\bsceptic\w*|"
          r"\bmoulds?\b|\bcheques?\b|\btyres?\b|\bstoreys?\b|\bprogrammes?\b|\bplough\w*")
_US_SO = (r"\bcolors?\b|\bcolored\b|\bfavorite?s?\b|\bfavored\b|\bbehaviors?\b|\blabor\b|\bhonors?\b|"
          r"\bflavors?\b|\bneighbors?\b|\bhumor\b|\brumors?\b|\bodors?\b|\barmor\b|\bharbor\b|"
          r"\bcenters?\b|\btheaters?\b|\bliters?\b|\bmeters?\b|\bfibers?\b|\bcalibers?\b|"
          r"\bcatalogs?\b|\bdefense\b|\boffense\b|\benrollment\b|\bfulfillment\b|\binstallments?\b|"
          r"\bskillful\b|\btraveled\b|\btraveling\b|\bcanceled\b|\blabeled\b|\bmodeling\b|"
          r"\bcounselors?\b|\bjewelry\b|\baging\b|\bgray\b|\bmath\b|\baluminum\b|\bskeptic\w*|\bmolds?\b|\bplow\w*")
_ISE = (r"\borganis\w+|\brealis\w+|\brecognis\w+|\bspecialis\w+|\banalys(?:e|ed|ing)\b|\bmaximis\w+|"
        r"\bminimis\w+|\boptimis\w+|\bpersonalis\w+|\bcustomis\w+|\butilis\w+|\bprioritis\w+|"
        r"\bsummaris\w+|\bmemoris\w+|\bapologis\w+|\bcategoris\w+|\bemphasis(?:e|ed|ing)\b|\bstandardis\w+|"
        r"\bvisualis\w+|\bmonetis\w+|\bcapitalis\w+|\bauthoris\w+|\bfamiliaris\w+")

PAISES = {
    "US": {"lang": "en-US", "nome": u"Estados Unidos", "idioma": u"inglês (EUA)", "moeda": "USD", "simbolo": u"$",
           "tratamento": u"you (contrações obrigatórias)", "regional_nome": u"grafia britânica",
           "regional": _UK_SO + "|" + _ISE, "moeda_errada": u"[£€]", "data": u"MM/DD/YYYY"},
    "GB": {"lang": "en-GB", "nome": u"Reino Unido", "idioma": u"inglês (Reino Unido)", "moeda": "GBP", "simbolo": u"£",
           "tratamento": u"you (contrações, registro um pouco mais contido)", "regional_nome": u"grafia americana",
           "regional": _US_SO, "moeda_errada": u"[$€]", "data": u"DD/MM/YYYY"},
    "AU": {"lang": "en-AU", "nome": u"Austrália", "idioma": u"inglês (Austrália)", "moeda": "AUD", "simbolo": u"A$",
           "tratamento": u"you (contrações obrigatórias)", "regional_nome": u"grafia americana",
           "regional": _US_SO, "moeda_errada": u"[£€]", "data": u"DD/MM/YYYY"},
    "CA": {"lang": "en-CA", "nome": u"Canadá", "idioma": u"inglês (Canadá)", "moeda": "CAD", "simbolo": u"C$",
           "tratamento": u"you (contrações obrigatórias)", "regional_nome": u"grafia fora do padrão canadense",
           # o Canada escreve colour/centre (britanico) MAS organize/aluminum/tire (americano)
           "regional": (r"\bcolors?\b|\bcolored\b|\bfavorite?s?\b|\bbehaviors?\b|\bhonors?\b|\bflavors?\b|"
                        r"\bneighbors?\b|\bcenters?\b|\btheaters?\b|\blitres?\b|\bmeters?\b|\bfibers?\b|"
                        r"\bdefense\b|\boffense\b|\bjewelry\b|\bgray\b|\bmaths\b|\baluminium\b|") + _ISE,
           "moeda_errada": u"[£€]", "data": u"YYYY-MM-DD"},
}
LANG2PAIS = {v["lang"]: k for k, v in PAISES.items()}
# apelidos aceitos na linha de comando
APELIDO = {"EUA": "US", "USA": "US", "UK": "GB", "INGLATERRA": "GB", "AUS": "AU", "CAN": "CA", "EN": "US"}


def pais_de(x):
    u"""'US' | 'en-US' | 'UK' | 'en-GB' ... -> 'US' | 'GB' | 'AU' | 'CA' (EUA se nao reconhecer)."""
    if not x: return "US"
    x = str(x).strip()
    if x.upper() in PAISES: return x.upper()
    if x.upper() in APELIDO: return APELIDO[x.upper()]
    return LANG2PAIS.get(x, LANG2PAIS.get(x.lower(), "US"))


# ------------------------------------------------------------------ numeros
ESP = u"[ \u00a0\u202f]"
# um numero, em PT ou em EN: 20.000 | 20,000 | 1.234,56 | 1,234.56 | 1,1 | 1.1 | 2024
NUM = re.compile(u"\\d{1,3}(?:[.,]\\d{3})+(?:[.,]\\d+)?|\\d+(?:[.,]\\d+)*")
MILHAR_PT = re.compile(r"\d{1,3}(?:\.\d{3})+(?:,\d+)?")
MILHAR_EN = re.compile(r"\d{1,3}(?:,\d{3})+(?:\.\d+)?")
SO_NUMERO = re.compile(u"[\\d\\s\u00a0\u202f.,%/x\u00d7:\\-\u2013]+")


def valor(x):
    u"""'20.000'->20000 ; '20,000'->20000 ; '1,1'->1.1 ; '1.1'->1.1 ; '1.234,56'->1234.56 ; '1,234.56'->1234.56."""
    x = re.sub(ESP, "", x)
    if MILHAR_PT.fullmatch(x):    # 1.234,56 (portugues)
        return float(x.replace(".", "").replace(",", "."))
    if MILHAR_EN.fullmatch(x):    # 1,234.56 (ingles)
        return float(x.replace(",", ""))
    return float(x.replace(",", "."))   # 1,1 | 1.1 | 2024 | 1.3 (numero de secao)


def valores(t):
    u"""Conjunto ordenado dos numeros de um texto (PT ou EN), para a conferencia de igualdade."""
    return sorted(valor(x) for x in NUM.findall(t))


def conv_num(t, nbsp=False):
    u"""Separadores PT -> EN. 20.000 -> 20,000 ; 1,1 -> 1.1 ; 1.234,56 -> 1,234.56.
    Nao inventa separador: 20000 e 2024 ficam como estao (senao o ano vira 2,024).
    Ja' escrito em ingles (20,000 / 1,234.56) passa intacto.
    nbsp nao e' usado no ingles (o milhar leva virgula, nao espaco); o parametro existe so' para a
    assinatura ser a mesma dos outros idiomas."""
    def f(m):
        x = m.group(0)
        if MILHAR_EN.fullmatch(x):          # ja' ingles
            return x
        if MILHAR_PT.fullmatch(x):          # 1.234,56 -> 1,234.56
            inteiro, _, dec = x.partition(",")
            return inteiro.replace(".", ",") + ((u"." + dec) if dec else u"")
        if re.fullmatch(r"\d+,\d{3}", x):   # 1,500 -> milhar ingles, ja' esta' certo
            return x
        if re.fullmatch(r"\d+,\d+", x):     # 1,1 -> 1.1
            return x.replace(",", ".")
        return x
    return NUM.sub(f, t)


# ------------------------------------------------------------------ tipografia
MOEDAS = u"$£€"


def tipografia(t, nbsp=False):
    u"""Pontuacao colada (o inverso do frances), moeda antes do numero e colada, % colado, aspas curvas
    e apostrofo tipografico. Nao toca em URL (http://) nem em hora (14:30)."""
    # 1) tira o espaco antes de ; : ! ? que o tradutor possa ter herdado do frances/da diagramacao
    t = re.sub(u"%s+([;!?])" % ESP, r"\1", t)
    t = re.sub(u"%s+:(?=%s|$)" % (ESP, ESP), u":", t)
    # 2) porcentagem colada: "20 %" -> "20%"
    t = re.sub(u"(?<=\\d)%s+%%" % ESP, u"%", t)
    # 3) moeda antes do numero e colada: "19.90 $" / "$ 19.90" -> "$19.90" ; preserva A$ e C$
    t = re.sub(u"(\\d[\\d.,]*)%s*([%s])" % (ESP, MOEDAS), lambda m: m.group(2) + m.group(1), t)
    t = re.sub(u"([%s])%s+(?=\\d)" % (MOEDAS, ESP), lambda m: m.group(1), t)
    t = re.sub(u"(?<=[AC])\\$%s+(?=\\d)" % ESP, u"$", t)
    # 4) aspas retas -> curvas (e o delimitador " do texto desenhado deixa de quebrar o prompt)
    t = re.sub(u'"([^"\\n]*)"', lambda m: u"\u201c" + m.group(1) + u"\u201d", t)
    # 5) apostrofo tipografico: don't -> don’t ; clients' -> clients’
    t = re.sub(u"(?<=[A-Za-z])'(?=[A-Za-z])", u"\u2019", t)
    t = re.sub(u"(?<=s)'(?![A-Za-z])", u"\u2019", t)
    t = re.sub(u"[ ]%s" % ESP, u" ", t)
    return t


# ------------------------------------------------------------------ risco
# O ingles quase nao tem acento: um acento e' sinal de portugues sobrando. Estas sao as excecoes
# legitimas; nome proprio de pessoa ou lugar da oferta entra aqui.
ACENTO_OK = (u"café", u"cafés", u"résumé", u"resumé", u"naïve", u"cliché", u"clichés", u"fiancé",
             u"fiancée", u"déjà", u"vu", u"exposé", u"protégé", u"décor", u"entrée", u"entrées",
             u"façade", u"jalapeño", u"piñata", u"señor", u"über", u"crème", u"brûlée", u"soufflé",
             u"touché", u"voilà", u"née", u"purée", u"sauté", u"sautéed", u"flambé", u"attaché",
             u"communiqué", u"blasé", u"passé", u"risqué", u"maté", u"à", u"la", u"carte",
             u"Pokémon", u"Beyoncé", u"Citroën", u"Nestlé", u"Zoë", u"Chloé", u"Renée", u"André")
ACENTO_OK_L = set(w.lower() for w in ACENTO_OK)
ACENTO = re.compile(u"[A-Za-zÀ-ÖØ-öø-ÿ]*[À-ÖØ-öø-ÿ][A-Za-zÀ-ÖØ-öø-ÿ]*")

# palavras que existem em portugues e NAO em ingles. Ficam de fora as que tambem sao inglesas, que no
# ingles sao muitas e traicoeiras: no, do, a, me, na, data, via, real, tempo, solo, so, ate, bonus,
# gratis, piano, mole, come, same, sale, pace, made, mano, tom, rio, cone, item, foi(nao), are.
PT_SO = (u"voce", u"voces", u"nao", u"tambem", u"entao", u"porem", u"agora", u"hoje", u"ontem",
         u"amanha", u"pra", u"muito", u"muita", u"muitos", u"muitas", u"semana", u"semanas",
         u"meses", u"dias", u"tudo", u"todo", u"toda", u"todos", u"todas", u"cada", u"sempre",
         u"nunca", u"aqui", u"ali", u"antes", u"depois", u"porque", u"quando", u"onde", u"quem",
         u"qual", u"quais", u"mas", u"mais", u"menos", u"ou", u"sem", u"para", u"pelo", u"pela",
         u"pelos", u"pelas", u"seu", u"sua", u"seus", u"suas", u"meu", u"minha", u"nosso", u"nossa",
         u"isso", u"esse", u"essa", u"este", u"esta", u"isto", u"aquele", u"aquela", u"ele", u"ela",
         u"eles", u"elas", u"dos", u"das", u"aos", u"uma", u"uns", u"umas", u"ser", u"ter", u"tem",
         u"fazer", u"faz", u"saber", u"sabe", u"quer", u"querer", u"pode", u"poder", u"vai", u"vou",
         u"era", u"sim", u"bem", u"acesso", u"oferta", u"garantia", u"aula", u"aulas", u"aluno",
         u"alunos", u"dinheiro", u"comprar", u"compra", u"clique", u"receber", u"receba", u"baixar",
         u"gratuito", u"gratuita", u"desconto", u"entrega", u"conteudo", u"material", u"passo",
         u"nivel", u"como", u"assim", u"ainda", u"apenas", u"melhor", u"maior", u"menor", u"novo",
         u"nova", u"primeiro", u"primeira", u"ultimo", u"ultima", u"proximo", u"casos", u"caso")
PT_RX = re.compile(u"(?i)\\b(?:%s)\\b" % u"|".join(re.escape(w) for w in PT_SO))
# sufixos e digrafos de portugues sem acento
PT_SUF = re.compile(u"(?i)\\b\\w+(?:dade|agem|inho|inha|mente)\\b")
DIGRAFO = re.compile(u"(?i)\\b\\w*(?:lh|nh)\\w*\\b")
# sobra de espanhol ou de frances (a oferta pode ter passado pelo LATAM ou pelo FR antes)
OUTRO_IDIOMA = re.compile(u"[ñ¿¡«»œ]|\\b(?:usted|ustedes|haga|clic|aqui|gratuito|vous|votre|c'est|est-ce)\\b", re.I)


def riscos(texto, pais="US", desenhado=False):
    u"""Lista de (nome, trecho) que reprova a peca. Vazia = passou.
    desenhado=True endurece: o travessao e a aspa reta reprovam no texto que vai dentro da imagem."""
    p = PAISES[pais_de(pais)]
    out = []
    regras = [(r"R\$", u"R$ (real brasileiro)"),
              (u"\u2014", u"travessão (tell de IA em copy inglesa)"),
              (r"\bLei\b|9\.610|\bCPF\b|\bCNPJ\b|\bPix\b|\bboleto\b|\bANVISA\b|\bCDC\b|\bSUS\b",
               u"lei/pagamento/órgão do Brasil"),
              (p["moeda_errada"], u"moeda fora de %s (a oferta é em %s)" % (p["nome"], p["moeda"])),
              (p["regional"], p["regional_nome"])]
    for rx, nome in regras:
        for m in re.finditer(rx, texto, flags=re.I):
            out.append((nome, _ctx(texto, m)))
    for m in OUTRO_IDIOMA.finditer(texto):
        out.append((u"sobra de espanhol/francês", _ctx(texto, m)))
    for m in ACENTO.finditer(texto):
        if m.group(0).lower() not in ACENTO_OK_L:
            out.append((u"acento (palavra não inglesa)", _ctx(texto, m)))
    for m in PT_RX.finditer(texto):
        out.append((u"palavra em português", _ctx(texto, m)))
    for m in PT_SUF.finditer(texto):
        out.append((u"terminação portuguesa", _ctx(texto, m)))
    if desenhado:
        for m in re.finditer(u'"[^"\\n]{2,}"', texto):
            out.append((u"aspas retas no texto desenhado", _ctx(texto, m)))
    return out


# ingles traduzido do portugues sem contracao soa a manual tecnico; e' o tell numero 1.
SEM_CONTRACAO = re.compile(u"(?i)\\b(?:do not|does not|did not|will not|cannot|can not|is not|are not|"
                           u"you will|you are|you have|it is|that is|there is|we will|we are|I am|let us)\\b")
DATA_AMBIGUA = re.compile(u"\\b(0?[1-9]|1[0-2])/(0?[1-9]|[12]\\d|3[01])/(19|20)\\d\\d\\b")
IMPERIAL = re.compile(u"(?i)\\b\\d+(?:[.,]\\d+)?\\s?(?:lbs?|pounds?|oz|ounces?|ft|feet|inch|inches|miles?|°F|gallons?)\\b")


def avisos(texto):
    u"""Nao reprova, mas aparece: falta de contracao, aspa reta, data ambigua, espaco antes de
    pontuacao, numero colado errado e medida imperial (confira se o numero foi convertido de proposito)."""
    out = []
    for m in SEM_CONTRACAO.finditer(texto):
        out.append((u"sem contração (soa traduzido)", _ctx(texto, m)))
    for m in re.finditer(u'"[^"\\n]{2,}"', texto):
        out.append((u"aspas retas (prefira “ ”)", _ctx(texto, m)))
    for m in DATA_AMBIGUA.finditer(texto):
        out.append((u"data ambígua MM/DD x DD/MM", _ctx(texto, m)))
    for m in re.finditer(u"[A-Za-z]%s[;:!?]" % ESP, texto):
        out.append((u"espaço antes da pontuação (hábito francês)", _ctx(texto, m)))
    for m in re.finditer(u"\\d%s%%" % ESP, texto):
        out.append((u"espaço antes de % (o inglês cola)", _ctx(texto, m)))
    for m in IMPERIAL.finditer(texto):
        out.append((u"medida imperial (o número mudou? registre)", _ctx(texto, m)))
    return out


def _ctx(texto, m, n=40):
    return re.sub(r"\s+", " ", texto[max(0, m.start() - n): m.end() + n])


# ------------------------------------------------------------------ linhas de idioma nos prompts
def linhas_idioma(pais="US"):
    l = PAISES[pais_de(pais)]["idioma"]
    return [
        (u"Idioma: português do Brasil.", u"Idioma: %s. Nenhum texto em português." % l),
        (u"Todo o texto em português do Brasil, escrito exatamente como especificado acima",
         u"Todo o texto em inglês, escrito exatamente como especificado acima"),
        (u"Nenhum texto em inglês.",
         u"Nenhum texto em português. Tipografia inglesa: pontuação colada, milhar com vírgula (20,000), "
         u"decimal com ponto (1.1), símbolo de moeda antes e colado ($19.90), 20% colado, aspas “ ”."),
        (u"Todo o texto em português do Brasil", u"Todo o texto em inglês"),
        (u"português do Brasil", l),
    ]


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    t = sys.argv[1] if len(sys.argv) > 1 else \
        u'Over 3.000 students, 100 % online! Dose: 1,1 mg/kg or 20.000 IU. Price: 19,90 $. "Great" — você.'
    print(u"conv_num  :", conv_num(t))
    print(u"tipografia:", tipografia(conv_num(t)))
    print(u"valores   :", valores(t), u"==", valores(tipografia(conv_num(t))))
    print(u"riscos    :", riscos(tipografia(conv_num(t))))
    print(u"avisos    :", avisos(tipografia(conv_num(t))))
