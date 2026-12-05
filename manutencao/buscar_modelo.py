# -*- coding: utf-8 -*-
u"""Busca no banco os criativos das ofertas parecidas com uma oferta nova, para modelar a copy neles.

O banco guarda a copy inteira de cada criativo (fala.txt, legenda.txt, copy.md). O indice.json de cada
banco guarda, por criativo, o que torna "parecida" uma pergunta respondivel: formato (o que o
entregavel E), nicho, persona, momento, promessa, volume, gancho literal.

Modelar copy e reescrever UMA copy frase a frase. Entao a busca nao resume nada e nao devolve media de
nada: ela aponta QUAIS criativos servem de modelo, e por que, e eu vou ler a copy de cada um.

Duas regras que o resultado obedece:

  Agrupa por OFERTA. O banco junta centenas de criativos de algumas dezenas de anunciantes, e um
  anunciante sozinho pode responder por boa parte do total. Pontuar criativo por criativo e cortar
  os vinte melhores devolve vinte criativos do mesmo anunciante, que nao e "ofertas parecidas", e
  uma oferta repetida.

  Nao oferece demonstracao como modelo. Em alguns criativos a narracao e a SAIDA do produto (um
  apicultor gravando o reels que o proprio produto ensina a fazer) e quem vende e a legenda. Modelar
  em cima deles copia o exemplo, nao o anuncio.

    python3 -m manutencao.buscar_modelo produto "mapas visuais" "poda de fruteiras" "dono de pomar pequeno"
    python3 -m manutencao.buscar_modelo --vocabulario produto
"""
import io
import json
import os
import re
import sys

try:
    from . import banco_criativos
except (ImportError, ValueError):
    # Chamado como script solto, sem pacote: o _raiz() refaz o import com o sys.path arrumado. SÓ este
    # caso é tolerado. ImportError vindo de DENTRO do banco_criativos tem de estourar aqui: em
    # 07/10/2026 uma dependência dele foi apagada, este except transformou isso em
    # "banco_criativos = None", e a suíte inteira passou verde por cima do motor do banco quebrado.
    if __package__:
        raise
    banco_criativos = None

# Peso de cada campo na semelhanca. Formato pesa mais porque e o que a copy ensina a dizer: como se
# fala de "mapas visuais" muda pouco entre nichos, e como se fala de "apostila de questoes" nao se
# aproveita para mapa nenhum. Nicho e persona ajustam o tom.
PESOS = ((u"formato", 3.0), (u"nicho", 2.0), (u"persona", 1.0))

# Palavras que aparecem em quase toda copy do banco e por isso nao aproximam nada.
VAZIAS = frozenset(u"""
a as ao aos à às com como da das de do dos e em entre na nas no nos o os ou para por pra que quem se
sem sobre um uma uns umas seu sua seus suas ja mais muito nao por qual quando ate apos cada
""".split())


def _termos(s):
    u"""Palavras de conteudo de um campo, sem acento e sem as vazias."""
    s = (s or u"").lower()
    for de, para in ((u"áàâã", u"a"), (u"éê", u"e"), (u"í", u"i"), (u"óôõ", u"o"), (u"ú", u"u"), (u"ç", u"c")):
        for c in de:
            s = s.replace(c, para)
    return {p for p in re.split(r"[^a-z0-9]+", s) if len(p) > 2 and p not in VAZIAS}


def carregar(raiz):
    with io.open(os.path.join(raiz, u"indice.json"), encoding="utf-8") as f:
        return json.load(f)


def _chave(linha):
    u"""A oferta de um criativo: o destino e o que a identifica, nao o anunciante (um anunciante pode
    ter mais de uma oferta no ar)."""
    return linha.get(u"destino") or linha.get(u"anunciante") or u"?"


def _assinatura(linha):
    u"""O que identifica uma COPY, nao um criativo. Um anunciante publica o mesmo texto varias vezes com
    edicoes diferentes: a Obra Descomplicada tem 7 criativos no banco e 4 abrem com a mesma frase e tem
    as mesmas 92 palavras. Contar criativo como copy faz o banco parecer mais rico do que e."""
    g = u" ".join((linha.get(u"gancho") or u"").lower().split())[:70]
    return (g, linha.get(u"palavras") or 0)


def ofertas(indice):
    u"""Uma linha por oferta, com o vocabulario dos criativos dela."""
    por = {}
    for l in indice:
        k = _chave(l)
        o = por.setdefault(k, {u"destino": k, u"anunciante": l.get(u"anunciante") or u"",
                               u"criativos": 0, u"formatos": set(), u"nichos": set(),
                               u"personas": set(), u"slugs": [], u"palavras": [],
                               u"assinaturas": set()})
        o[u"criativos"] += 1
        for campo, chave in ((u"formato", u"formatos"), (u"nicho", u"nichos"), (u"persona", u"personas")):
            if (l.get(campo) or u"").strip():
                o[chave].add(l[campo].strip())
        o[u"slugs"].append(l[u"slug"])
        o[u"assinaturas"].add(_assinatura(l))
        if l.get(u"palavras"):
            o[u"palavras"].append(l[u"palavras"])
    saida = []
    for o in por.values():
        o = dict(o)
        for c in (u"formatos", u"nichos", u"personas"):
            o[c] = sorted(o[c])
        pal = sorted(o[u"palavras"])
        o[u"palavras_mediana"] = pal[len(pal) // 2] if pal else 0
        o[u"copys"] = len(o[u"assinaturas"])
        del o[u"palavras"], o[u"assinaturas"]
        saida.append(o)
    return sorted(saida, key=lambda x: (-x[u"criativos"], x[u"destino"]))


def _nota(pedido, valores):
    u"""Quanto os termos do pedido aparecem no melhor dos valores da oferta, de 0 a 1, com os termos
    que casaram."""
    if not pedido:
        return 0.0, set()
    melhor, casados = 0.0, set()
    for v in valores:
        tv = _termos(v)
        comuns = pedido & tv
        n = len(comuns) / float(len(pedido))
        if n > melhor:
            melhor, casados = n, comuns
    return melhor, casados


def buscar(raiz, formato=u"", nicho=u"", persona=u"", limite=8, indice=None):
    u"""As ofertas do banco mais parecidas com a descrita, da mais parecida para a menos.

    Cada linha traz a nota, o porque (os termos que casaram, por campo) e os slugs dos criativos da
    oferta, que e por onde se pega a copy para modelar."""
    ind = indice if indice is not None else carregar(raiz)
    pedido = {u"formato": _termos(formato), u"nicho": _termos(nicho), u"persona": _termos(persona)}
    fora = []
    for o in ofertas(ind):
        nota, porques, chave = 0.0, [], False
        for campo, peso in PESOS:
            n, casados = _nota(pedido[campo], o[campo + u"s"])
            nota += peso * n
            if casados:
                porques.append(u"%s: %s" % (campo, u", ".join(sorted(casados))))
                if campo in (u"formato", u"nicho"):
                    chave = True
        # Persona em comum, com formato e nicho diferentes, nao e semelhanca: a primeira busca real
        # trouxe quatro ofertas so porque a palavra "atende" estava na persona delas e na do pedido, e
        # o que se modela e como se fala do FORMATO. Formato ou nicho precisa casar.
        if nota <= 0 or not chave:
            continue
        r = dict(o)
        r[u"nota"] = round(nota, 2)
        r[u"porque"] = u" | ".join(porques)
        fora.append(r)
    fora.sort(key=lambda x: (-x[u"nota"], -x[u"criativos"], x[u"destino"]))
    return fora[:limite]


def modelos(raiz, destino, so_copy=True, uma_por_copy=False, indice=None):
    u"""Os criativos de uma oferta que servem de modelo de copy, em ordem de slug.

    so_copy deixa de fora o criativo cuja narracao nao e a venda da oferta (demonstracao do produto,
    ou sem fala nenhuma): modelar em cima desses copia o exemplo.

    uma_por_copy devolve um criativo por TEXTO, e nao por anuncio: as quatro edicoes da mesma copy sao
    um modelo so, e listar as quatro me faria achar que tenho quatro."""
    ind = indice if indice is not None else carregar(raiz)
    fora = [l for l in ind if _chave(l) == destino]
    if so_copy:
        fora = [l for l in fora if l.get(u"narracao", u"copy") == u"copy" and l.get(u"palavras")]
    fora = sorted(fora, key=lambda x: x[u"slug"])
    if not uma_por_copy:
        return fora
    vistas, saida = set(), []
    for l in fora:
        a = _assinatura(l)
        if a in vistas:
            continue
        vistas.add(a)
        saida.append(l)
    return saida


def vocabulario(raiz, indice=None):
    u"""O que o banco cobre: quantas ofertas, quantos criativos, e os formatos, nichos e personas por
    quantidade de criativos. E como eu respondo "o banco tem oferta parecida com a sua?" sem reler as
    353 copys."""
    ind = indice if indice is not None else carregar(raiz)
    conta = {u"formato": {}, u"nicho": {}, u"persona": {}}
    for l in ind:
        for campo in conta:
            v = (l.get(campo) or u"").strip()
            if v:
                conta[campo][v] = conta[campo].get(v, 0) + 1
    ofs = ofertas(ind)
    arrumar = lambda d: sorted(d.items(), key=lambda x: (-x[1], x[0]))
    return {u"ofertas": len(ofs), u"criativos": len(ind),
            u"formatos": arrumar(conta[u"formato"]),
            u"nichos": arrumar(conta[u"nicho"]),
            u"personas": arrumar(conta[u"persona"]),
            u"por_oferta": [(o[u"destino"], o[u"criativos"], o[u"palavras_mediana"]) for o in ofs]}


def _raiz(tipo):
    if banco_criativos is None:
        sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
        from manutencao import banco_criativos as B
        return B.banco(tipo)
    return banco_criativos.banco(tipo)


def main(argv):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    if u"--vocabulario" in argv:
        tipo = [a for a in argv if not a.startswith(u"--")][0]
        v = vocabulario(_raiz(tipo))
        print(u"%s: %d ofertas, %d criativos\n" % (tipo, v[u"ofertas"], v[u"criativos"]))
        for campo in (u"formatos", u"nichos", u"personas"):
            print(u"-- %s --" % campo)
            for nome, n in v[campo][:25]:
                print(u"  %3d  %s" % (n, nome))
            print()
        print(u"-- por oferta (criativos, mediana de palavras) --")
        for d, n, p in v[u"por_oferta"]:
            print(u"  %3d  %4d pal  %s" % (n, p, d))
        return
    args = [a for a in argv if not a.startswith(u"--")]
    tipo = args[0]
    formato = args[1] if len(args) > 1 else u""
    nicho = args[2] if len(args) > 2 else u""
    persona = args[3] if len(args) > 3 else u""
    raiz = _raiz(tipo)
    r = buscar(raiz, formato, nicho, persona)
    if not r:
        print(u"nenhuma oferta do banco tem formato, nicho ou persona em comum com essa.")
        return
    print(u"ofertas parecidas em %s\n" % tipo)
    for o in r:
        print(u"%.2f  %s  (%s, %d criativos em %d copy(s) distinta(s), mediana %d palavras)"
              % (o[u"nota"], o[u"destino"], o[u"anunciante"], o[u"criativos"], o[u"copys"],
                 o[u"palavras_mediana"]))
        print(u"      %s" % o[u"porque"])
        print(u"      formato: %s" % u" / ".join(o[u"formatos"][:3]))
        ms = modelos(raiz, o[u"destino"], uma_por_copy=True)
        for m in ms[:5]:
            print(u"      - %-28s %3d pal  %s" % (m[u"slug"], m[u"palavras"], (m[u"gancho"] or u"")[:70]))
        if len(ms) > 5:
            print(u"      (mais %d copy(s))" % (len(ms) - 5))
        print()


if __name__ == "__main__":
    main(sys.argv[1:])
