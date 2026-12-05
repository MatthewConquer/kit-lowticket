# -*- coding: utf-8 -*-
"""O que e' proprio do frances e vale para todos os scripts desta skill: pais de referencia, numeros,
tipografia e lista de risco. Importado por aplicar.py (pagina), aplicar_prompts.py, aplicar_py.py,
aplicar_vb.py, traduzir_pagina.py e conferir_fr.py.

Numeros: o frances usa virgula decimal (igual ao PT) e ESPACO como separador de milhar (20 000).
    conv_num("20.000 UI e 1,1 mg/kg")  -> "20 000 UI e 1,1 mg/kg"
    valores("20 000")  == valores("20.000")  == [20000.0]   (a conferencia compara estes conjuntos)
Tipografia: espaco antes de ; : ! ? e entre numero e % / EUR; « » com espaco interno.
    tipografia("Bonjour! 100% en ligne: oui", nbsp=True)  -> "Bonjour\u00a0! 100\u00a0% en ligne\u00a0: oui"
Risco: R$, travessao, palavra portuguesa que NAO existe em frances, lei/pagamento do Brasil e o
regionalismo errado para o pais (quebequismo numa pagina para a Franca e vice-versa).
"""
import re

# ------------------------------------------------------------------ paises
PAYS = {
    "FR": {"lang": "fr-FR", "nom": u"France", "langue": u"français (France)", "moeda": "EUR", "simbolo": u"€",
           "tratamento": "vous", "regional_nome": u"quebequismo",
           "regional": r"\bcourriel\b|\bmagasin(?:er|age)\b|\bprésentement\b|\bdispendieux\b|\bbreuvage\b|\bfin de semaine\b|\bcellulaire\b|\bclavard\w*|\bvidanges\b|\bcéduler?\b"},
    "QC": {"lang": "fr-CA", "nom": u"Québec", "langue": u"français (Québec)", "moeda": "CAD", "simbolo": u"$",
           "tratamento": "vous", "regional_nome": u"anglicismo/francismo",
           "regional": r"\bweek-?end\b|\be-?mail\b|\bmail\b|\bparking\b|\bshopping\b|\bsmartphone\b|\bsponsor\w*|\bchallenge\b|\bcoach(?:ing)?\b"},
    "BE": {"lang": "fr-BE", "nom": u"Belgique", "langue": u"français (Belgique)", "moeda": "EUR", "simbolo": u"€",
           "tratamento": "vous", "regional_nome": u"quebequismo",
           "regional": r"\bcourriel\b|\bmagasin(?:er|age)\b|\bprésentement\b|\bdispendieux\b|\bbreuvage\b|\bcellulaire\b"},
    "CH": {"lang": "fr-CH", "nom": u"Suisse", "langue": u"français (Suisse)", "moeda": "CHF", "simbolo": u"CHF",
           "tratamento": "vous", "regional_nome": u"quebequismo",
           "regional": r"\bcourriel\b|\bmagasin(?:er|age)\b|\bprésentement\b|\bdispendieux\b|\bbreuvage\b|\bcellulaire\b"},
}
LANG2PAYS = {v["lang"]: k for k, v in PAYS.items()}


def pays_de(x):
    """'FR' | 'fr-FR' | 'QC' | 'fr-CA' ... -> 'FR' | 'QC' | 'BE' | 'CH' (Franca se nao reconhecer)."""
    if not x: return "FR"
    x = str(x).strip()
    if x.upper() in PAYS: return x.upper()
    return LANG2PAYS.get(x, LANG2PAYS.get(x.lower(), "FR"))


# ------------------------------------------------------------------ numeros
ESP = u"[ \u00a0\u202f]"
# um numero, em PT ou em FR: 20.000 | 20 000 | 1,1 | 1.234,56 | 1 234,56 | 1.3 | 2024
NUM = re.compile(u"\\d{1,3}(?:%s\\d{3})+(?:,\\d+)?|\\d+(?:[.,]\\d+)*" % ESP)
NUM_PT = re.compile(r"\d+(?:[.,]\d+)*")
SO_NUMERO = re.compile(u"[\\d\\s\u00a0\u202f.,%/x×:\\-–]+")


def valor(x):
    """'20.000' -> 20000 ; '20 000' -> 20000 ; '1,1' -> 1.1 ; '1.234,56' -> 1234.56 ; '1.3' -> 1.3 (numero de secao)."""
    x = re.sub(ESP, "", x)
    if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", x): x = x.replace(".", "")
    return float(x.replace(",", "."))


def valores(t):
    """Conjunto ordenado dos numeros de um texto (PT ou FR), para a conferencia de igualdade."""
    return sorted(valor(x) for x in NUM.findall(t))


def conv_num(t, nbsp=False):
    """Separador de milhar PT (20.000) -> FR (20 000). O decimal (1,1) ja e' o do frances.
    nbsp=True grava U+00A0 (pagina HTML); False grava espaco comum (prompt de imagem)."""
    sep = u"\u00a0" if nbsp else u" "
    def f(m):
        x = m.group(0)
        if re.fullmatch(r"\d{1,3}(\.\d{3})+(,\d+)?", x):
            inteiro, _, dec = x.partition(",")
            return inteiro.replace(".", sep) + (u"," + dec if dec else u"")
        return x
    return NUM_PT.sub(f, t)


# ------------------------------------------------------------------ tipografia
LETRA = u"A-Za-zÀ-ÖØ-öø-ÿŒœ"


def tipografia(t, nbsp=False):
    """Espaco frances antes de ; ! ? e de : (quando : termina a frase), entre numero e % / EUR,
    dentro de « », e no milhar. Nao toca em URL (http://) nem em hora (14:30)."""
    sep = u"\u00a0" if nbsp else u" "
    t = re.sub(u"(?<=[%s»)\\]\"'’\\d])%s*([;!?])" % (LETRA, ESP), lambda m: sep + m.group(1), t)
    t = re.sub(u"(?<=[%s»)\\]\"'’])%s*:(?=%s|\\s|$)" % (LETRA, ESP, ESP), lambda m: sep + u":", t)
    t = re.sub(u"(?<=\\d)%s?([%%€])" % ESP, lambda m: sep + m.group(1), t)
    t = re.sub(u"«%s*" % ESP, u"«" + sep, t)
    t = re.sub(u"%s*»" % ESP, sep + u"»", t)
    if nbsp:
        t = re.sub(u"(?<=\\d) (?=\\d{3}\\b)", u"\u00a0", t)
    # espacos duplicados que a regra possa ter criado (ex.: "oui !" ja tinha espaco)
    t = re.sub(u"[ ]%s" % ESP, sep, t)
    return t


# ------------------------------------------------------------------ risco
# palavras que existem em portugues e NAO existem em frances (as que tambem sao francesas ficam fora:
# "ou", "mais", "dos", "nos", "de", "a", "o", "e", "on", "son", "ma", "me", "se", "te", "nem"...)
PT_SO = (u"você", u"voce", u"vocês", u"não", u"nao", u"também", u"tambem", u"agora", u"hoje", u"pra", u"muito", u"muita",
         u"bônus", u"garantia", u"acesso", u"grátis", u"gratis", u"semana", u"preço", u"oferta", u"página", u"já",
         u"então", u"porque", u"depois", u"antes", u"aqui", u"tudo", u"todo", u"toda", u"cada", u"sempre", u"nunca",
         u"sim", u"obrigado", u"com", u"para", u"por", u"sem", u"como", u"mas", u"um", u"uma", u"são", u"até", u"quem",
         u"onde", u"dias", u"tem", u"seu", u"sua", u"seus", u"suas", u"meu", u"minha", u"nosso", u"nossa", u"isso",
         u"esse", u"essa", u"este", u"esta", u"isto", u"ele", u"ela", u"eles", u"elas", u"da", u"do", u"das", u"na",
         u"ao", u"aos", u"pela", u"pelo", u"árvore", u"folha", u"ficha", u"tabela", u"guia", u"roteiro", u"prova",
         u"aula", u"aulas", u"aluno", u"alunos", u"dinheiro", u"comprar", u"compra", u"clique", u"receber", u"receba")
PT_RX = re.compile(u"(?i)(?<![%s])(?:%s|\\w+çõ?es|\\w+ção)(?![%s])" % (LETRA, u"|".join(re.escape(w) for w in PT_SO), LETRA))


def riscos(texto, pays="FR"):
    """Lista de (nome, trecho) que reprova a peca. Vazia = passou."""
    p = PAYS[pays_de(pays)]
    out = []
    regras = [(r"R\$", u"R$ (real brasileiro)"), (u"—", u"travessão"),
              (r"\bLei\b|9\.610|\bCPF\b|\bCNPJ\b|\bPix\b|\bboleto\b", u"lei/pagamento do Brasil"),
              (p["regional"], p["regional_nome"])]
    for rx, nome in regras:
        for m in re.finditer(rx, texto, flags=re.I):
            out.append((nome, _ctx(texto, m)))
    for m in PT_RX.finditer(texto):
        out.append((u"palavra em português", _ctx(texto, m)))
    return out


def avisos(texto):
    """Nao reprova, mas aparece: aspas retas onde o frances usa « », falta de espaco antes de ; : ! ?,
    numero colado em % ou EUR. Depois de tipografia() so sobram as aspas."""
    out = []
    for m in re.finditer(u"\"[^\"\\n]{2,}\"", texto): out.append((u"aspas retas (prefira « »)", _ctx(texto, m)))
    for m in re.finditer(u"[%s][;!?]|[%s]:(?=\\s|$)" % (LETRA, LETRA), texto): out.append((u"falta espaço antes da pontuação", _ctx(texto, m)))
    for m in re.finditer(u"\\d[%€]", texto): out.append((u"falta espaço antes de %/€", _ctx(texto, m)))
    return out


def _ctx(texto, m, n=40):
    return re.sub(r"\s+", " ", texto[max(0, m.start() - n): m.end() + n])


# ------------------------------------------------------------------ linhas de idioma nos prompts
def linhas_idioma(pays="FR"):
    l = PAYS[pays_de(pays)]["langue"]
    return [
        (u"Idioma: português do Brasil.", u"Idioma: %s. Nenhum texto em português." % l),
        (u"Todo o texto em português do Brasil, escrito exatamente como especificado acima", u"Todo o texto em francês, escrito exatamente como especificado acima"),
        (u"Nenhum texto em inglês.", u"Nenhum texto em inglês. Tipografia francesa: espaço antes de ; : ! ? e de %/€, milhar com espaço (20 000), decimal com vírgula."),
        (u"Todo o texto em português do Brasil", u"Todo o texto em francês"),
        (u"português do Brasil", l),
    ]


if __name__ == "__main__":
    import sys
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    t = sys.argv[1] if len(sys.argv) > 1 else u"Plus de 3.000 étudiants, mais 100% en ligne! Dose: 1,1 mg/kg ou 20.000 UI."
    print(u"conv_num  :", conv_num(t))
    print(u"tipografia:", tipografia(conv_num(t)))
    print(u"valores   :", valores(t), u"==", valores(tipografia(conv_num(t))))
    print(u"riscos    :", riscos(t))
    print(u"avisos    :", avisos(t))
