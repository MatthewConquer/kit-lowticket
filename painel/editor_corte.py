# -*- coding: utf-8 -*-
u"""Encurtar o criativo pela tela: a previa do que sai, o corte e a copy que sobra dizendo o que foi.

A mecanica mora no `construcao/corte_narracao.py` e nao se repete aqui. O que mora aqui e o que a
tela precisa e o motor nao tem por que saber:

    previa(cd, intervalos)   as PALAVRAS que vao sair, com o texto, SEM escrever nada
    cortar(...)              o corte de verdade, com o render na fila
    copy_atual / gravar_copy a frase da copy que o corte deixou para tras

POR QUE A PREVIA EXISTE E POR QUE ELA MOSTRA O TEXTO. Encurtar um criativo nao e tirar segundos de
imagem: o eixo do tempo e o audio da narracao, entao encurtar e REMOVER FALA. Um botao que diz
"cortar de 32,7 s a 35,5 s" nao conta ao operador que ele esta apagando "voltaje en la toma con el
aparato conectado, despues revisa" da oferta. A previa roda a MESMA normalizacao do motor
(`corte_narracao._normalizar`), que e onde as recusas vivem, e devolve a lista de palavras com a
grafia: cortar no meio de uma palavra e recusado aqui, antes do primeiro arquivo.

A PONTA SOLTA DA COPY, que esta tela nao pode esconder. O corte nao mexe na copy.txt, de proposito:
ela e conteudo aprovado, e o `gerar_legendas` alinha copy com transcricao por difflib. Com a frase
removida do audio e presente na copy, o alinhamento ve 233 palavras de copy contra 222 transcritas e
as que sobram voltam comprimidas na juncao (0,05 s por palavra). O `cortar` do motor devolve
`texto_removido` e `aviso` exatamente para isso, e aqui os dois sobem para a tela junto com a copy
inteira, para o operador tirar a frase A MAO: tirar os tokens no meio da frase por programa deixaria
espanhol quebrado, e quebrado em cima de conteudo aprovado.
"""
from __future__ import unicode_literals

import io
import os
import time

from construcao import corte_narracao as N
from construcao import criativos as C
from construcao import timeline_calc as TC
from painel import editor as ED
from painel import editor_salvar as ES

COPY = "copy.txt"


def _palavras(cd):
    return TC._palavras(C._json(os.path.join(cd, "transcricao.json"), {}) or {})


def _blocos_afetados(cd, pares):
    u"""Os blocos de video que cobriam alguma palavra removida: sao eles que encurtam.

    A janela de palavra de cada clipe e meio aberta e em base 0 (`edicao._janelas`); os pares do
    corte sao inclusivos e em base 1. A conversao e feita aqui, uma vez, em vez de na tela."""
    doc = ED.carregar(cd)
    fora = set(i for de, ate in pares for i in range(de, ate + 1))
    out = []
    for c in ED.clipes(doc):
        de, ate = int(c.get("palavra_de") or 0), int(c.get("palavra_ate") or 0)
        if any(i in fora for i in range(de + 1, ate + 1)):
            out.append(c.get("id"))
    return out


def previa(cd, intervalos):
    u"""O que o corte vai tirar. Nao escreve nada, nao move nada, nao enfileira nada.

    Devolve sempre o mesmo formato, com `erro` preenchido quando o motor recusa: a tela mostra a
    frase do motor, que ja explica em portugues claro por que aquele instante nao serve."""
    vazio = {"palavras": [], "texto": u"", "removido_s": 0.0, "blocos": [], "intervalos": [],
             "palavras_antes": 0, "palavras_depois": 0, "erro": None}
    ws = _palavras(cd)
    if not ws:
        return dict(vazio, erro=u"esse criativo não tem transcricao.json com palavras: sem ela não há eixo")
    try:
        pares = N._normalizar(intervalos, ws)
    except N.Recusado as ex:
        return dict(vazio, palavras_antes=len(ws), erro=u"%s" % ex)
    fora = [i for de, ate in pares for i in range(de, ate + 1)]
    palavras = [{"i": i, "texto": (ws[i - 1].get("word") or u"").strip(),
                 "de": round(float(ws[i - 1]["start"]), 2), "ate": round(float(ws[i - 1]["end"]), 2)}
                for i in fora]
    # o quanto encurta e a soma das JANELAS do motor (com a guarda de silencio de cada lado), e nao
    # a soma das palavras: e a mesma conta que o corte vai fazer
    janelas = N._janelas(ws, pares, float(ws[-1]["end"]))
    return {"palavras": palavras, "texto": u" ".join(w["texto"] for w in palavras),
            "removido_s": round(sum(b - a for a, b in janelas), 3),
            "blocos": _blocos_afetados(cd, pares),
            "intervalos": [{"de_palavra": d, "ate_palavra": a} for d, a in pares],
            "palavras_antes": len(ws), "palavras_depois": len(ws) - len(fora), "erro": None}


def cortar(oferta_dir, ticket_constr, pasta, intervalos):
    u"""Corta de verdade e enfileira o render. Devolve (resultado, erro).

    O corte APAGA o timeline.json (guardado como timeline-vK.json) porque a imagem tem de ser
    recalculada no eixo novo, entao aqui NAO ha `compilar`: quem monta a timeline outra vez e o
    passo de render, do casamento renumerado. O que esta funcao acrescenta ao motor e a fila: sem o
    ticket, o corte ficaria no disco e o video continuaria o de antes, mais longo que a narracao."""
    cd = ES.caminho(oferta_dir, pasta)
    if not os.path.isdir(cd):
        return None, u"esse criativo não existe nesta oferta: %s" % os.path.basename(cd)
    p = previa(cd, intervalos)
    if p["erro"]:
        return None, p["erro"]
    meta = C._json(os.path.join(cd, "meta.json"), {}) or {}
    k = len(meta.get("revisoes") or []) + 1
    tid = "%s-r%d" % (meta.get("ticket") or ("criat-%s-%s" % (C.base_id(ticket_constr),
                                                              os.path.basename(cd)[:2])), k)
    try:
        r = N.cortar(cd, intervalos)
    except N.Recusado as ex:
        return None, u"%s" % ex
    ES._guardar_final(cd, k)
    ES._enfileirar(oferta_dir, ticket_constr, cd, pasta, tid)
    # `copy_precisa_ajuste` e um fato sobre o disco e nao um gosto: a copy continua com as palavras
    # removidas, e e por isso que o aviso do motor sobe com destaque em vez de virar nota de pe
    r = dict(r)
    r.update({"ticket": tid, "blocos": p["blocos"], "palavras": p["palavras"],
              "copy": copy_atual(cd), "copy_precisa_ajuste": bool(r.get("texto_removido"))})
    return r, None


def copy_atual(cd):
    return C._ler(os.path.join(cd, COPY))


def gravar_copy(oferta_dir, ticket_constr, pasta, texto):
    u"""Grava a copy.txt, guardando a anterior como copy-vK.txt. Devolve (resultado, erro).

    A anterior nao e luxo: a copy e conteudo aprovado, e esta e a unica tela do sistema que a
    reescreve. K anda para o proximo livre, como no `corte_narracao._proximo_k`, para duas edicoes
    seguidas nunca escreverem uma por cima da outra.

    E ENFILEIRA UM RENDER, e isso nao e zelo: a copy e a GRAFIA que a legenda desenha, entao mudar a
    copy muda o video. O corte tambem enfileira o dele, e os dois tickets juntos resolvem a corrida
    que o operador nao tem como vencer: ele corta, o despachante comeca o render na hora, e ele
    ainda esta tirando a frase da copy quando o passo de legenda passa. Com o ticket da copy, o
    ultimo render e sempre o que viu a copy ajustada.

    O ticket tem o MESMO id do que o corte enfileirou, quando nao houve versao nova entre os dois (o
    K sai de `len(revisoes)`, e nem o corte nem a copy criam revisao de edicao). Isso e o que se
    quer: o segundo arquivo escreve por cima do primeiro na fila e sobra UM render, o que ja viu a
    copy ajustada, em vez de dois do mesmo criativo. Visto na tela em 18/11/2026, cortando e
    ajustando a copy em seguida."""
    cd = ES.caminho(oferta_dir, pasta)
    if not os.path.isdir(cd):
        return None, u"esse criativo não existe nesta oferta: %s" % os.path.basename(cd)
    novo = (texto or u"").replace("\r\n", "\n").strip()
    if not novo:
        return None, (u"a copy vazia deixaria a legenda sem grafia nenhuma: a copy é a narração, e é "
                      u"dela que sai o texto desenhado na tela")
    alvo = os.path.join(cd, COPY)
    if os.path.exists(alvo):
        meta = C._json(os.path.join(cd, "meta.json"), {}) or {}
        k = len(meta.get("revisoes") or []) + 1
        while os.path.exists(os.path.join(cd, "copy-v%d.txt" % k)):
            k += 1
        with io.open(os.path.join(cd, "copy-v%d.txt" % k), "w", encoding="utf-8") as f:
            f.write(copy_atual(cd))
    with io.open(alvo, "w", encoding="utf-8") as f:
        f.write(novo + u"\n")
    meta = C._json(os.path.join(cd, "meta.json"), {}) or {}
    k = len(meta.get("revisoes") or []) + 1
    tid = "%s-r%d" % (meta.get("ticket") or ("criat-%s-%s" % (C.base_id(ticket_constr),
                                                              os.path.basename(cd)[:2])), k)
    ES._guardar_final(cd, k)
    ES._enfileirar(oferta_dir, ticket_constr, cd, pasta, tid)
    return {"guardada": os.path.basename(alvo), "quando": time.strftime("%Y-%m-%d %H:%M"),
            "palavras": len(novo.split()), "ticket": tid}, None
