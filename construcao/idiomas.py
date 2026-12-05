# -*- coding: utf-8 -*-
"""Os quatro idiomas em que uma oferta existe, num lugar só.

Alimenta os prompts dos fluxos (por substituição de variável, o `preencher` do motor), a conformação
da página e as telas do painel. Folha da árvore: não importa nada do projeto.

O sufixo de pasta do espanhol é `latam` porque as ofertas já construídas usam esse nome.
"""

CODIGOS = ("pt", "es", "fr", "en")

_TABELA = {
    "pt": {"codigo": "pt",
           "pesquisa": "pesquisa-vocabulario-br.md", "glossario": "glossario-<nicho>-br.md",
           "idioma_caixa": u"PORTUGUÊS", "tratamento": u"tratamento você", "evitar_regional": u"termo de Portugal",
           "regiao": u"América do Sul", "faixa_bump": u"R$ 9,90 a R$ 19,90", "marcador_depoimento": u"DEPOIMENTO: escolher",
           "cta_completo": u"ACESSO IMEDIATO E VITALÍCIO", "cta_basico": u"QUERO SÓ O BÁSICO", "cta_app": u"QUERO O APP AGORA", "preco_app": u"47,90", "lang": "pt", "locale": "pt-BR", "idioma_nome": u"português do Brasil",
           "idioma_nativo": u"português do Brasil", "tag": u"BRASIL", "rotulo": u"Trazer para o Brasil (português)",
           "pais": u"Brasil", "mercado": u"brasileiro", "moeda": "BRL", "simbolo": u"R$", "decimal": "virgula",
           "preco_basico": u"27,90", "preco_completo": u"37,90", "sufixo": "br",
           "skill": "levar-oferta-portugues", "skill_pagina": "levar-oferta-portugues",
           "skill_entregavel": "levar-oferta-portugues", "rotulos": "rotulos-br.json"},
    "es": {"codigo": "es",
           "pesquisa": "pesquisa-vocabulario.md", "glossario": "glossario-<nicho>-es.md",
           "idioma_caixa": u"ESPANHOL", "tratamento": u"tratamento tú", "evitar_regional": u"vosotros, termo de Espanha",
           "regiao": u"América Latina", "faixa_bump": u"US$ 4.90 a US$ 9.90", "marcador_depoimento": u"TESTIMONIO: elegir",
           "cta_completo": u"ACCESO INMEDIATO Y DE POR VIDA", "cta_basico": u"QUIERO SOLO EL BÁSICO", "cta_app": u"QUIERO LA APP AHORA", "preco_app": u"19.90", "lang": "es", "locale": "es-MX", "idioma_nome": u"espanhol",
           "idioma_nativo": u"español (México)", "tag": u"LATAM", "rotulo": u"Levar para o LATAM (espanhol)",
           "pais": u"México", "mercado": u"hispano", "moeda": "USD", "simbolo": u"US$", "decimal": "ponto",
           "preco_basico": u"9.90", "preco_completo": u"14.90", "sufixo": "latam",
           "skill": "levar-oferta-latam", "skill_pagina": "traduzir-oferta-latam",
           "skill_entregavel": "traduzir-entregavel-latam", "rotulos": "rotulos-es.json"},
    "fr": {"codigo": "fr",
           "pesquisa": "recherche-vocabulaire.md", "glossario": "glossaire-<nicho>-fr.md",
           "idioma_caixa": u"FRANCÊS", "tratamento": u"tratamento vous", "evitar_regional": u"termo regional de fora da França (Québec, Bélgica, Suíça)",
           "regiao": u"região francófona", "faixa_bump": u"4,90 € a 9,90 €", "marcador_depoimento": u"TÉMOIGNAGE: choisir",
           "cta_completo": u"ACCÈS IMMÉDIAT ET À VIE", "cta_basico": u"JE VEUX SEULEMENT LE PLAN DE BASE", "cta_app": u"JE VEUX L'APPLI MAINTENANT", "preco_app": u"19,90", "lang": "fr", "locale": "fr-FR", "idioma_nome": u"francês",
           "idioma_nativo": u"français (France)", "tag": u"FRANCÊS", "rotulo": u"Levar para o francês",
           "pais": u"França", "mercado": u"francófono", "moeda": "EUR", "simbolo": u"€", "decimal": "virgula",
           "preco_basico": u"9,90", "preco_completo": u"14,90", "sufixo": "fr",
           "skill": "levar-oferta-frances", "skill_pagina": "levar-oferta-frances",
           "skill_entregavel": "levar-oferta-frances", "rotulos": "rotulos-fr.json"},
    "en": {"codigo": "en",
           "pesquisa": "pesquisa-vocabulario-en.md", "glossario": "glossario-<nicho>-en.md",
           "idioma_caixa": u"INGLÊS", "tratamento": u"tratamento you, com contração sempre (you'll, don't)", "evitar_regional": u"grafia britânica numa página americana",
           "regiao": u"América do Norte", "faixa_bump": u"$4.90 a $9.90", "marcador_depoimento": u"TESTIMONIAL: choose",
           "cta_completo": u"INSTANT LIFETIME ACCESS", "cta_basico": u"I JUST WANT THE BASIC", "cta_app": u"I WANT THE APP NOW", "preco_app": u"19.90", "lang": "en", "locale": "en-US", "idioma_nome": u"inglês",
           "idioma_nativo": u"English (US)", "tag": u"INGLÊS", "rotulo": u"Levar para o inglês",
           "pais": u"Estados Unidos", "mercado": u"americano", "moeda": "USD", "simbolo": u"$", "decimal": "ponto",
           "preco_basico": u"9.90", "preco_completo": u"14.90", "sufixo": "en",
           "skill": "levar-oferta-ingles", "skill_pagina": "levar-oferta-ingles",
           "skill_entregavel": "levar-oferta-ingles", "rotulos": "rotulos-en.json"},
}

# o que não entra em prompt de fluxo
_FORA_DO_PROMPT = ("codigo", "sufixo", "rotulo")


def dados(codigo):
    """O registro do idioma. Código desconhecido cai no português."""
    return dict(_TABELA.get((codigo or "").lower(), _TABELA["pt"]))


def de_entrada(entrada):
    """O idioma de um ticket: o campo `idioma`, ou inferido do `modo` das construções antigas."""
    e = entrada or {}
    cod = (e.get("idioma") or "").lower()
    if cod in _TABELA: return cod
    return "es" if (e.get("modo") or "").lower() == "latam" else "pt"


def variaveis(codigo):
    """As chaves que os prompts dos fluxos usam ({idioma_nome}, {locale}, {moeda}...)."""
    d = dados(codigo)
    return dict((k, v) for k, v in d.items() if k not in _FORA_DO_PROMPT)


# o que o operador define no ticket (painel, levar_idioma): nunca é cópia da tabela, nem quando coincide com ela
DO_TICKET = ("moeda", "preco_basico", "preco_completo")


def sem_idioma(entrada):
    """A entrada sem nenhuma chave da tabela: o que uma oferta leva consigo quando muda de idioma."""
    return dict((k, v) for k, v in (entrada or {}).items() if k not in _TABELA["pt"])


def sem_rastro(entrada, codigo):
    """A entrada sem o que o motor antigo gravou nela para OUTRO idioma (o `codigo` gravado não é o do ticket).
    Valor igual ao da tabela do idioma velho é rastro, não escolha do operador: sai, e a tabela certa entra."""
    e = dict(entrada or {}); velho = e.get("codigo")
    if not velho or velho == codigo: return e
    v = variaveis(velho)
    return dict((k, x) for k, x in e.items() if k != "codigo" and (k in DO_TICKET or not (k in v and v[k] == x)))


def limpar_gravado(entrada):
    """A entrada sem as chaves da tabela que o motor gravou nela até 27/09/2026 (a marca é o `codigo`), e a lista das
    que ficaram: valor diferente da tabela do idioma do ticket e da do idioma de onde a entrada veio é escolha do operador."""
    e = dict(entrada or {})
    if "codigo" not in e: return e, []
    tabs = (variaveis(de_entrada(e)), variaveis(e.pop("codigo"))); ficou = []
    for k in [k for k in e if k in tabs[0] and k not in DO_TICKET]:
        if any(t[k] == e[k] for t in tabs): del e[k]
        else: ficou.append(k)
    return e, ficou


def outros(codigo):
    """Os outros três idiomas, na ordem de CODIGOS: para onde esta oferta ainda pode ir."""
    cod = dados(codigo)["codigo"]
    return [dados(c) for c in CODIGOS if c != cod]


def por_sufixo(sufixo):
    """O código do idioma a partir do sufixo de pasta ('latam' -> 'es'); nada casando devolve ''."""
    s = (sufixo or "").lower()
    return next((c for c in CODIGOS if _TABELA[c]["sufixo"] == s), "")
