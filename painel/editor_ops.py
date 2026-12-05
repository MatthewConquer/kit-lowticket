# -*- coding: utf-8 -*-
u"""As operacoes do editor vistas do lado da tela: o que o painel mostra, o que ele manda e o que
nao pode mandar.

Aqui nao mora HTML nenhum e nao mora regra de imagem nenhuma: as faixas, a normalizacao e as recusas
sao do motor (construcao/edicao.py), e este modulo so as traduz para o que a tela precisa. Existir
como modulo proprio e o que permite testar a promessa abaixo sem abrir navegador.

A PROMESSA QUE A TELA NAO PODE QUEBRAR: neutro e indistinguivel de ausente.

O motor devolve None para valor neutro e o `edicao_operar._definir` APAGA o campo quando isso
acontece, exatamente para que voltar o enquadramento para `caber` devolva o bloco a assinatura que
ele tinha. A tela entra nessa conta de dois jeitos:

  1. `operacao` devolve None quando o valor que o painel mostra e o que o bloco ja tem. Abrir o
     painel e nao mexer em nada nao gera operacao nenhuma, entao nao ha o que registrar nem o que
     salvar;
  2. se a operacao for mandada de todo jeito, o motor apaga o campo e a assinatura nao muda.

Por que isso importa tanto: a assinatura de um bloco leva os tres campos de imagem
(`edicao.assinatura`), e e por ela que o render decide o que reaproveitar do cache e que a previa
decide se o `_proxy/clip_NN.mp4` daquele bloco ainda vale. Gravar `{"modo": "caber"}` em todo bloco
por causa de um painel aberto mudaria a assinatura dos 13 blocos do criativo de referência: render
inteiro outra vez (261 s e 268 s medidos ao vivo em 18/11/2026) e os 47 proxies regerados (88 s so
os blocos, 275 s com os takes).

A LISTA DE OPERACOES. O navegador posta a foto inteira do documento (ver `editor_salvar.ler_doc`) e,
desde esta passagem, TAMBEM a lista das operacoes que ele fez. Os dois nao se contradizem: a foto
continua sendo a verdade e a lista e informacao adicional, conferida pelo
`edicao_historico.registrar` (reaplicar as operacoes sobre a versao anterior tem de reproduzir a
foto, senao o registro vira `descartado`). Sem a lista, a versao sai sem registro e o desfazer
parcial nao existe dali para a frente, que e como o editor salvava ate esta passagem.

A TROCA QUE SAO DOIS MOVIMENTOS. O arrastar da linha do tempo TROCA o conteudo de duas posicoes; o
`reordenar` do motor MOVE uma posicao para outra. Trocar i por j (i < j) e mover j para i e depois
mover i+1 para j, e e isso que `operacoes_da_troca` descreve. Escrever a troca como um `reordenar`
so funcionaria entre vizinhos: em qualquer outra distancia a reaplicacao daria outra ordem, o
registro sairia descartado e o desfazer parcial morreria em silencio na primeira reordenacao.
"""
from __future__ import unicode_literals

import json

from construcao import edicao as E

# o nome do controle na tela -> a operacao do motor (construcao/edicao_operar.aplicar)
OPS = {"enquadramento": "enquadrar", "velocidade": "definir_velocidade", "cor": "corrigir_cor"}

RECUSA_VELOCIDADE = (u"não cabe no take: em %(vel)sx o bloco de %(dur).2f s come %(gasto).2f s de "
                     u"%(arq)s, que tem %(total).2f s, a partir de %(de).2f s. A duração do bloco "
                     u"não muda com a velocidade: a borda dele é uma palavra.")


def faixas():
    u"""Os limites do motor, para a tela mostrar a faixa em vez de deixar o operador descobri-la por
    tentativa e recusa. Nenhum numero daqui e escrito duas vezes: todos saem do `edicao`."""
    return {"modos": list(E.MODOS_ENQUADRAMENTO),
            "ampliacao": [1.0, E.AMPLIACAO_MAX],
            "velocidade": list(E.VELOCIDADE_FAIXA),
            "cor": dict((k, list(v)) for k, v in E.COR_FAIXA.items()),
            "cor_padrao": dict(E.COR_PADRAO),
            "enq_padrao": json.loads(json.dumps(E.ENQ_PADRAO))}


def valores(c):
    u"""O que os tres paineis MOSTRAM para este bloco: o que ele tem, e o neutro quando nao tem."""
    enq = E.normalizar_enquadramento(c.get("enquadramento")) or E.ENQ_PADRAO
    cor = E.normalizar_cor(c.get("cor")) or E.COR_PADRAO
    return {"enquadramento": json.loads(json.dumps(enq)),
            "velocidade": E.normalizar_velocidade(c.get("velocidade")) or 1.0,
            "cor": dict(cor)}


def descricao(nome, cid, valor):
    u"""A operacao do motor para `valor` (o valor DAQUELE controle: o enquadramento, o numero da
    velocidade, os ajustes de cor), SEM perguntar se ele mudou. Quem pergunta e `operacao`."""
    if nome == "enquadrar":
        enq = valor or E.ENQ_PADRAO
        return {"op": "enquadrar", "clipe": cid, "modo": enq.get("modo") or "caber",
                "foco": list(enq.get("foco") or E.ENQ_PADRAO["foco"]),
                "ampliacao": enq.get("ampliacao")}
    if nome == "definir_velocidade":
        return {"op": "definir_velocidade", "clipe": cid, "velocidade": valor}
    if nome == "corrigir_cor":
        return {"op": "corrigir_cor", "clipe": cid, "cor": dict(valor or {})}
    raise ValueError("operacao de imagem desconhecida: %s" % nome)


def operacao(tipo, c, valor):
    u"""A operacao que leva o bloco `c` ao `valor` daquele controle, ou None quando ele ja esta nele.

    None e o caso comum, e e ele que guarda a promessa: o operador abre o painel, olha, fecha."""
    if tipo not in OPS:
        raise ValueError("controle de imagem desconhecido: %s" % tipo)
    atual = valores(c)[tipo]
    if tipo == "cor":
        # so o ajuste que mudou: o `corrigir_cor` acumula, e mandar os quatro faria uma operacao
        # que diz ter mexido em tudo quando o operador mexeu num
        mudou = dict((k, (valor or {})[k]) for k in sorted(E.COR_PADRAO)
                     if k in (valor or {}) and (valor or {})[k] != atual[k])
        if not mudou:
            return None
        return {"op": "corrigir_cor", "clipe": c.get("id"), "cor": mudou}
    if valor == atual:
        return None
    return descricao(OPS[tipo], c.get("id"), valor)


def cabe_no_take(c, velocidade):
    u"""(cabe, frase): a MESMA conta do `edicao_operar._cabe_no_take`, feita na tela.

    O consumo e `dur` vezes a velocidade e nao `dur`: em 2x um bloco de 2 s come 4 s de take. A tela
    repete a conta para a linha de recusa acender no instante em que o operador mexe no numero, em
    vez de ele descobrir no salvar, quatro minutos de render depois. A verdade continua sendo a do
    motor: o salvar passa pelo `compilar` e e a frase DELE que aparece ali."""
    o = c.get("origem") or {}
    total = float(o.get("dur_fonte") or 0)
    vel = E.normalizar_velocidade(velocidade) or 1.0
    gasto = float(c.get("dur") or 0) * vel
    de = float(c.get("fonte_de") or 0)
    if total and de + gasto > total + E.SOBRA:
        return False, RECUSA_VELOCIDADE % {"vel": E._fmt(vel), "dur": float(c.get("dur") or 0),
                                           "gasto": gasto, "arq": o.get("arquivo") or u"?",
                                           "total": total, "de": de}
    return True, u""


def aviso_de_tarja(c, tela):
    u"""A frase que explica, no proprio bloco, por que ele entra com tarja preta, ou u"".

    Nao e nota de rodape: um take filmado na horizontal (1920x1080) num programa vertical entra com
    tarja em cima e embaixo, e esse e exatamente o caso que o modo `encher` resolve. Sem dizer isso
    aqui, o operador precisa saber de antemao que o controle existe para procurar por ele."""
    o = c.get("origem") or {}
    lf, af = float(o.get("largura") or 0), float(o.get("altura") or 0)
    lt, at = float(tela.get("largura") or 1080), float(tela.get("altura") or 1920)
    if not (lf and af and lt and at):
        return u""
    if E.normalizar_enquadramento(c.get("enquadramento")):
        return u""
    if abs(lf / af - lt / at) < 0.01:
        return u""
    return (u"este take é %dx%d num programa %dx%d: no modo `caber` ele entra com tarja preta. "
            u"`encher` recorta e preenche a tela." % (lf, af, lt, at))


def ler(bruto):
    u"""A lista de operacoes que o navegador postou. Devolve (lista, erro).

    Ausente (campo vazio) e None, e None quer dizer "nao se sabe": a versao sai sem registro, como
    todas as que o editor salvou ate esta passagem. `[]` e diferente: diz que nada mudou. Operacao
    que o `aplicar` nao conhece e recusa aqui, antes de qualquer escrita, porque a alternativa e o
    `registrar` descartar o registro inteiro por causa de uma linha mal digitada."""
    if bruto is None or not ("%s" % bruto).strip():
        return None, None
    try:
        lista = json.loads(bruto)
    except Exception:
        return None, u"a lista de operações que o navegador enviou não é JSON válido: nada foi gravado"
    if not isinstance(lista, list):
        return None, u"a lista de operações que o navegador enviou não é uma lista: nada foi gravado"
    from construcao import edicao_operar as O
    for i, op in enumerate(lista, 1):
        if not isinstance(op, dict) or op.get("op") not in O.CLASSE:
            return None, (u"a operação %d que o navegador enviou não existe no motor (%s): nada foi "
                          u"gravado" % (i, (op or {}).get("op") if isinstance(op, dict) else op))
    return lista, None


def operacoes_da_troca(doc, de_id, para_id):
    u"""As operacoes de `reordenar` que reproduzem a TROCA de duas posicoes da trilha de video.

    O arrastar da tela troca; o motor move. Entre vizinhos os dois coincidem; em qualquer outra
    distancia, trocar i por j (i < j) e mover j para i e depois mover i+1 para j."""
    ids = [c.get("id") for c in E.trilha(doc, "v1")["clipes"]]
    if de_id not in ids or para_id not in ids or de_id == para_id:
        return []
    i, j = sorted((ids.index(de_id), ids.index(para_id)))
    if j - i == 1:
        return [{"op": "reordenar", "de": j, "para": i}]
    return [{"op": "reordenar", "de": j, "para": i}, {"op": "reordenar", "de": i + 1, "para": j}]
