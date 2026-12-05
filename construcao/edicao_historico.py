# -*- coding: utf-8 -*-
u"""O registro das operacoes de cada versao e o desfazer de UMA delas sem perder as outras.

    registrar(...)        chamado pelo `edicao.salvar`: devolve o `registro` que a versao carrega
    historico(cd)         as operacoes registradas, se estao valendo e quais dao para desfazer
    propor_desfazer /     o documento sem (ou com de volta) uma operacao, SEM gravar nada: e o que a
    propor_refazer        interface usa para compilar e enfileirar o render pelo caminho de sempre
    desfazer / refazer    o mesmo, gravando uma versao nova (como o `salvar`: nao compila nem enfileira)

POR QUE O REGISTRO E NAO UMA DIFERENCA. O editor grava a FOTO inteira (edicao-vK.json), e a escolha
continua certa: o sistema ja versiona assim (final-vK.mp4, timeline-vK.json), um JSON de alguns kB ao
lado de um MP4 de 110 MB nao e onde se economiza, e o `revisoes` e tolerante a formato imprevisto
de proposito (painel/tela_criativos.py, `_revisao`), o que torna diferenca encadeada fragil. Voltar
atras, porem, era voltar a uma versao INTEIRA: nao existia "desfaz o corte e mantem a troca de take".
O desfazer parcial vem de registrar as OPERACOES que levaram de uma foto a seguinte, e reaplicar o
conjunto sem uma delas. A foto continua sendo a verdade; o registro e informacao adicional.

O FORMATO. Cada versao pode trazer, no proprio documento, a chave `registro`:

    {"de": "edicao-v2.json",              a foto de onde as operacoes partiram (a versao anterior)
     "operacoes": [{"id": "3.1",          K da versao + ordem: unico em todo o historico
                    "operacao": {...},    a descricao que o `aplicar` entende, INTACTA
                    "bloco": "c02",       quem ocupava a posicao na foto base (ver a decisao abaixo)
                    "depende": "2.1"}]}   a operacao de que esta foi feita sobre, ou None
    ou {"de": ..., "desfez": "2.1"}  ou  {"de": ..., "refez": "2.1"}
    ou {"de": ..., "descartado": "porque"}

O HISTORICO e a corrida mais recente de versoes encadeadas: da ultima para tras, enquanto cada versao
tem registro e o seu `de` e a versao imediatamente anterior. A foto de onde a corrida parte e o `de`
da primeira. Versao sem registro (todo criativo que existe hoje) encerra a corrida, e a proxima
versao com registro abre uma nova a partir dela: nada precisa ser migrado e nada deixa de abrir.
Percorrer a corrida da a lista de operacoes e o que esta valendo: `desfez` apaga uma da conta e
`refez` poe de volta, na posicao original. O documento atual e a foto base mais as operacoes que
valem, na ordem.

O REGISTRO E CONFERIDO, NUNCA CONFIADO. Reaplicar operacoes sobre a foto errada produz um documento
errado sem erro nenhum, e e isso que o desfazer nao pode fazer. Entao: (1) no `salvar`, o registro
so e gravado se reaplicar as operacoes sobre a versao anterior REPRODUZ a foto que esta sendo salva;
senao a foto vale e o registro vira `descartado`, com o motivo. A interface posta a foto inteira, e
ninguem garante que as operacoes que ela descreve sejam todas as que ela fez. (2) No desfazer, a
corrida inteira e reaplicada e tem de reproduzir a ultima foto antes de qualquer coisa: se alguem
mexeu num edicao-vK.json a mao, o desfazer recusa em vez de desfazer o ajuste dele sem avisar.
(3) O documento que sobra passa pela `compilar` (gravar=False) antes de virar versao.

A DECISAO SOBRE A DEPENDENCIA ENTRE OPERACOES. Era o risco real: o `clipe` de uma operacao e uma
POSICAO da grade (c01, c02, ...), nao o material. O `reordenar` troca CONTEUDO entre posicoes e deixa
id, t, dur e janela de palavra onde estavam, entao depois de mover c01 para c02, "trocar_take c02"
fala do bloco que ANTES estava em c01. Tirar o reordenar e reaplicar o trocar_take em c02 trocaria o
take de OUTRO bloco, sem erro nenhum. Havia duas saidas e cada classe de operacao
(`edicao_operar.CLASSE`) usa a que cabe:

  IDENTIDADE, onde existe uma. `trocar_take` e as quatro operacoes que mexem no material do bloco
  guardam, alem do `clipe` que o operador viu, o `bloco`: quem ocupava aquela posicao NA FOTO BASE
  (a identidade e o id da posicao la, e o `reordenar` leva a identidade junto com o conteudo). Na
  reaplicacao o bloco e procurado onde ele esta agora. Resultado: desfazer o reordenar com uma troca
  de take depois dele devolve o bloco ao lugar de origem LEVANDO a troca, e o outro bloco nao e tocado.

  RECUSA, onde nao existe. (a) Um `reordenar` depois de outro: o destino e um indice na ordem que o
  anterior deixou, e sem ele o mesmo indice cai em outro lugar. (b) Uma operacao de material depois
  de um `trocar_take` do mesmo bloco: a janela, o recorte, a velocidade e a cor foram escolhidos
  olhando o material novo, e mante-los no antigo mostraria um pedaco qualquer dele. E o principio
  que o proprio `trocar_take` ja segue ao apagar recorte e cor. Em ambos a operacao guarda `depende`,
  e desfazer a de que ela depende e RECUSADO com a mensagem dizendo quem depende de quem e qual
  desfazer primeiro. O mesmo vale para refazer: voltar com uma operacao que passaria a ficar entre
  outra e o que ela dependia tambem muda o chao dela, e tambem e recusado.

Recusar so quando ha dependencia e nunca reaplicar em silencio: quem precisar tirar as duas desfaz a
dependente primeiro, e a mensagem diz isso. As incompatibilidades duras (a janela deixou de caber no
take, a velocidade pede mais material do que ele tem) nao precisam de regra propria: a reaplicacao
passa pelo proprio `aplicar`, que ja as recusa, e a mensagem do desfazer diz qual operacao falhou.
"""
from __future__ import unicode_literals
import json
import os

from construcao import criativos as C
from construcao import edicao as E
from construcao import edicao_operar as O

CHAVE = "registro"
NO_BLOCO = ("troca", "material")   # as classes que apontam para um bloco, e nao para uma posicao


def _copia(x):
    return json.loads(json.dumps(x))


def _sem_registro(doc):
    d = _copia(doc)
    d.pop(CHAVE, None)
    return d


def _igual(a, b):
    u"""Os dois documentos dizem o mesmo do eixo? Tudo menos o carimbo (`derivado_de`, que guarda a
    hora e o `editado`) e o registro, que e sobre a versao e nao sobre o conteudo."""
    def canon(d):
        d = _sem_registro(d)
        d.pop("derivado_de", None)
        return json.dumps(d, sort_keys=True, ensure_ascii=False)
    return canon(a) == canon(b)


def _classe(e):
    return O.CLASSE.get((e.get("operacao") or {}).get("op"))


def _descrever(e):
    op = e.get("operacao") or {}
    n = op.get("op")
    try:
        if n == "trocar_take":
            return u"trocar o take de %s para %s" % (op.get("clipe"), (op.get("origem") or {}).get("arquivo"))
        if n == "deslizar_janela":
            return u"deslizar a janela de %s para %s s" % (op.get("clipe"), op.get("fonte_de"))
        if n == "reordenar":
            return u"mover o clipe da posição %d para a %d" % (int(op["de"]) + 1, int(op["para"]) + 1)
        if n == "enquadrar":
            return u"enquadrar %s" % op.get("clipe")
        if n == "definir_velocidade":
            return u"mudar a velocidade de %s para %sx" % (op.get("clipe"), op.get("velocidade"))
        if n == "corrigir_cor":
            return u"corrigir a cor de %s" % op.get("clipe")
        if n == "definir_transicao":
            return u"mexer na transição entre %s e %s" % tuple(op.get("entre") or (u"?", u"?"))
        if n == "estilo_legenda":
            return u"mudar o estilo da legenda"
    except (KeyError, TypeError, ValueError):
        pass
    return u"%s" % n


def _nome(e):
    return u"%s (%s)" % (e.get("id"), _descrever(e))


# ---------- a dependencia ----------
def _dependencia_de(ativas, j):
    u"""O id da operacao de que `ativas[j]` depende, olhando so o que esta valendo antes dela.

    A mesma conta no registro (quando a operacao e feita) e na conferencia (quando alguem desfaz ou
    refaz outra): se as duas divergem, o chao em que a operacao foi feita mudou."""
    e = ativas[j]
    classe = _classe(e)
    if classe == "posicao":
        for x in reversed(ativas[:j]):
            if _classe(x) == "posicao":
                return x["id"]
    elif classe == "material":
        for x in reversed(ativas[:j]):
            if (x.get("operacao") or {}).get("op") == "trocar_take" and x.get("bloco") == e.get("bloco"):
                return x["id"]
    return None


def _conferir_dependencias(ativas):
    u"""Recusa se alguma operacao valendo foi feita sobre um chao que esta lista nao tem mais."""
    ativos = set(x["id"] for x in ativas)
    for j, e in enumerate(ativas):
        atual, gravada = _dependencia_de(ativas, j), e.get("depende")
        if atual == gravada:
            continue
        if gravada is not None and gravada not in ativos:
            chao = (u"a ordem que a %s criou" if _classe(e) == "posicao" else u"o material que a %s trouxe")
            raise E.DependeDeOutra(u"a operação %s depende da %s: foi feita sobre %s. Desfaça a %s antes"
                                   % (_nome(e), gravada, chao % gravada, e["id"]))
        raise E.DependeDeOutra(
            u"a operação %s foi feita sem a %s valendo: voltar com ela mudaria %s sobre o qual a %s foi "
            u"feita. Desfaça a %s antes"
            % (_nome(e), atual, u"a ordem" if _classe(e) == "posicao" else u"o material", e["id"], e["id"]))


# ---------- reaplicar ----------
def _passo(doc, ident, e):
    u"""Aplica UMA operacao registrada, procurando o bloco dela onde ele esta agora, e acompanha
    `ident` (a identidade de cada posicao: ident[i] e quem ocupa a posicao i) quando ela reordena."""
    op = dict(e["operacao"])
    classe = _classe(e)
    bloco = e.get("bloco")
    if classe in NO_BLOCO:
        if bloco not in ident:
            raise E.Recusado(u"a operação %s fala do bloco %s, que este documento não tem" % (e["id"], bloco))
        op["clipe"] = E.trilha(doc, "v1")["clipes"][ident.index(bloco)]["id"]
    elif classe == "posicao" and (bloco not in ident or ident.index(bloco) != int(op["de"])):
        raise E.Recusado(u"a operação %s moveria o bloco %s da posição %d e ele não está lá: o histórico "
                         u"não é mais o que foi gravado" % (e["id"], bloco, int(op["de"]) + 1))
    novo = O.aplicar(doc, op)
    if classe == "posicao":
        ident.insert(int(op["para"]), ident.pop(int(op["de"])))
    return novo


def _reproduzir(base, ativas):
    u"""(documento, ident): a foto base com as operacoes que valem reaplicadas, na ordem."""
    doc = _sem_registro(base)
    ident = [c["id"] for c in E.trilha(doc, "v1")["clipes"]]
    for e in ativas:
        doc = _passo(doc, ident, e)
    return doc, ident


def _anotar(doc, ident, ativas, ops, k):
    u"""As operacoes de uma versao nova, com id, bloco e dependencia, aplicadas sobre `doc`.

    Devolve (entradas, documento): o documento e o que a reaplicacao dessas operacoes da, para o
    `registrar` comparar com a foto que esta sendo salva."""
    ident, novas = list(ident), []
    for i, op in enumerate(ops, 1):
        nome = op.get("op") if isinstance(op, dict) else None
        if nome not in O.CLASSE:
            raise E.Recusado(u"a operação %d (%s) não tem regra de dependência" % (i, nome))
        e = {"id": u"%d.%d" % (k, i), "operacao": _copia(op)}
        ids = [c["id"] for c in E.trilha(doc, "v1")["clipes"]]
        if O.CLASSE[nome] in NO_BLOCO:
            if op.get("clipe") not in ids:
                raise E.Recusado(u"o documento não tem o clipe %s" % op.get("clipe"))
            e["bloco"] = ident[ids.index(op["clipe"])]
        elif O.CLASSE[nome] == "posicao":
            de = int(op["de"])
            if not 0 <= de < len(ident):
                raise E.Recusado(u"posição fora da trilha: %d" % de)
            e["bloco"] = ident[de]
        provisoria = ativas + novas + [e]
        e["depende"] = _dependencia_de(provisoria, len(provisoria) - 1)
        doc = _passo(doc, ident, e)
        novas.append(e)
    return novas, doc


# ---------- ler a corrida ----------
class _Corrida(object):
    u"""A corrida de versoes com registro, lida do disco: de onde parte, o que aconteceu, e se isso
    reproduz a ultima foto (`consistente`; senao `porque` diz o que falhou)."""

    def __init__(self):
        self.base_nome = self.base = self.foto = self.ident = self.porque = None
        self.entradas, self.consistente = [], False

    def ativas(self):
        return [e for e in self.entradas if e["ativa"]]

    def por_id(self, op_id):
        for e in self.entradas:
            if e["id"] == op_id:
                return e
        return None


def _revs_edicao(meta):
    return [r for r in (meta.get("revisoes") or [])
            if isinstance(r, dict) and r.get("tipo") == "edicao" and r.get("documento")]


def _ler_corrida(cd, meta):
    u"""A corrida, ou None quando a ultima versao nao tem registro (valido e encadeado)."""
    revs = _revs_edicao(meta)
    regs, foto, i = [], None, len(revs) - 1
    while i >= 0:
        d = C._json(os.path.join(cd, revs[i]["documento"]))
        reg = (d or {}).get(CHAVE)
        anterior = revs[i - 1]["documento"] if i > 0 else E.DOC_BASE
        if not isinstance(reg, dict) or reg.get("descartado") or reg.get("de") != anterior:
            break
        foto = foto or d
        regs.append(reg)
        i -= 1
    if not regs:
        return None
    regs.reverse()
    c = _Corrida()
    c.foto, c.base_nome = foto, regs[0]["de"]
    c.base = C._json(os.path.join(cd, c.base_nome))
    if not c.base or not E.trilha(c.base, "v1"):
        c.porque = u"a foto %s, de onde as operações partem, não está no disco" % c.base_nome
        return c
    try:
        for reg in regs:
            if "operacoes" in reg:
                c.entradas.extend(dict(_copia(e), ativa=True) for e in reg["operacoes"])
                continue
            quer = reg.get("refez") is not None
            e = c.por_id(reg.get("refez") if quer else reg.get("desfez"))
            if e is None or e["ativa"] == quer:
                raise E.Recusado(u"o registro manda %s uma operação que não está em estado de ser %s"
                                 % (u"refazer" if quer else u"desfazer", u"refeita" if quer else u"desfeita"))
            e["ativa"] = quer
        _conferir_dependencias(c.ativas())
        doc, ident = _reproduzir(c.base, c.ativas())
    except Exception as ex:
        c.porque = u"o registro de operações não pôde ser reaplicado (%s)" % ex
        return c
    if not _igual(doc, c.foto):
        c.porque = (u"o registro de operações não reproduz o documento atual: reaplicá-las dá outro "
                    u"resultado (um edicao-vK.json foi mexido à mão?)")
        return c
    c.consistente, c.ident = True, ident
    return c


def _porque_sem_corrida(cd, meta):
    revs = _revs_edicao(meta)
    if not revs:
        return u"este criativo ainda não foi editado"
    reg = (C._json(os.path.join(cd, revs[-1]["documento"])) or {}).get(CHAVE)
    if isinstance(reg, dict) and reg.get("descartado"):
        return u"a última versão não guardou o registro: %s" % reg["descartado"]
    return u"a última versão não registra as operações"


def _alternar(c, op_id, ativar):
    u"""As entradas com `op_id` desfeita (ativar=False) ou refeita (ativar=True), ja conferidas."""
    e = c.por_id(op_id)
    if e is None:
        raise E.Recusado(u"não existe a operação %s no histórico desta edição" % op_id)
    if e["ativa"] == ativar:
        raise E.Recusado(u"a operação %s já está valendo" % op_id if ativar else u"a operação %s já foi desfeita" % op_id)
    novas = [dict(x, ativa=ativar) if x["id"] == op_id else x for x in c.entradas]
    _conferir_dependencias([x for x in novas if x["ativa"]])
    return novas


# ---------- o que o salvar chama ----------
def _foto_anterior(cd, nome):
    d = C._json(os.path.join(cd, nome))
    if d is None and nome == E.DOC_BASE:
        d = E.derivar(cd)        # e exatamente o que o `salvar` vai gravar como edicao-v0.json
    if not d or not E.trilha(d, "v1"):
        raise E.Recusado(u"a versão anterior (%s) não está no disco" % nome)
    return _sem_registro(d)


def registrar(cd, doc, meta, k, operacoes=None, desfez=None, refez=None):
    u"""O `registro` da versao K que esta sendo salva, ou None quando nada foi dito sobre ela.

    `operacoes=[]` diz que nada mudou (e a foto tem de ser a anterior); `operacoes=None` diz que nao
    se sabe, e a versao fica sem registro. Operacoes que nao reproduzem `doc` nao derrubam o salvar:
    a foto vale, e o registro sai como `descartado`. Ja `desfez` e `refez` sao um pedido explicito de
    quem quer um desfazer de verdade, e se nao der RECUSAM, antes de qualquer escrita."""
    pedidos = [x for x in (operacoes, desfez, refez) if x is not None]
    if not pedidos:
        return None
    if len(pedidos) > 1:
        raise E.Recusado(u"uma versão registra operações, ou um desfazer, ou um refazer: não mais de um")
    revs = _revs_edicao(meta)
    anterior = revs[-1]["documento"] if revs else E.DOC_BASE
    c = _ler_corrida(cd, meta)
    if operacoes is None:
        alvo = desfez if desfez is not None else refez
        if c is None or not c.consistente:
            raise E.Recusado(u"não dá para %s: %s" % (u"desfazer" if desfez is not None else u"refazer",
                                                      _porque_sem_corrida(cd, meta) if c is None else c.porque))
        novas = _alternar(c, alvo, refez is not None)
        resultado, _ = _reproduzir(c.base, [x for x in novas if x["ativa"]])
        if not _igual(resultado, doc):
            raise E.Recusado(u"o documento não é o que sobra depois de %s a operação %s"
                             % (u"desfazer" if desfez is not None else u"refazer", alvo))
        return {"de": anterior, "desfez" if desfez is not None else "refez": alvo}
    try:
        if c is not None and not c.consistente:
            raise E.Recusado(c.porque)
        if c is not None:
            prev, ident, ativas = _sem_registro(c.foto), c.ident, c.ativas()
        else:
            prev = _foto_anterior(cd, anterior)
            ident, ativas = [x["id"] for x in E.trilha(prev, "v1")["clipes"]], []
        novas, resultado = _anotar(prev, ident, ativas, operacoes, k)
        if not _igual(resultado, doc):
            raise E.Recusado(u"reaplicar as operações registradas sobre %s não dá o documento salvo: a foto "
                             u"vale e o registro foi descartado" % anterior)
        return {"de": anterior, "operacoes": novas}
    except E.Recusado as ex:
        return {"de": anterior, "descartado": u"%s" % ex}
    except Exception as ex:
        # o registro e informacao adicional: operacao mal formada nunca pode impedir de gravar a foto
        return {"de": anterior, "descartado": u"as operações vieram mal formadas (%s: %s)"
                                              % (type(ex).__name__, ex)}


# ---------- o que a interface chama ----------
def historico(cd):
    u"""As operacoes registradas do criativo, em ordem, para a interface montar a lista.

    `bloqueada` e None quando da para desfazer (se esta valendo) ou refazer (se foi desfeita), e a
    frase que o desfazer devolveria quando nao da."""
    meta = C._json(os.path.join(cd, "meta.json"), {}) or {}
    c = _ler_corrida(cd, meta)
    if c is None:
        return {"ha_registro": False, "consistente": False, "porque": _porque_sem_corrida(cd, meta),
                "operacoes": []}
    ops = []
    for e in c.entradas:
        bloqueada = None
        if c.consistente:
            try:
                _alternar(c, e["id"], not e["ativa"])
            except E.Recusado as ex:
                bloqueada = u"%s" % ex
        ops.append({"id": e["id"], "versao": int(e["id"].split(".")[0]), "descricao": _descrever(e),
                    "operacao": _copia(e["operacao"]), "ativa": e["ativa"], "bloqueada": bloqueada})
    return {"ha_registro": True, "consistente": c.consistente, "porque": c.porque, "operacoes": ops}


def _propor(cd, op_id, ativar):
    verbo = u"refazer" if ativar else u"desfazer"
    meta = C._json(os.path.join(cd, "meta.json"), {}) or {}
    c = _ler_corrida(cd, meta)
    if c is None or not c.consistente:
        raise E.Recusado(u"não dá para %s: %s. Só dá para voltar a uma versão inteira"
                         % (verbo, _porque_sem_corrida(cd, meta) if c is None else c.porque))
    e = c.por_id(op_id)
    quem = _nome(e) if e else op_id
    try:
        novas = _alternar(c, op_id, ativar)
        doc, _ = _reproduzir(c.base, [x for x in novas if x["ativa"]])
    except E.Recusado as ex:
        raise type(ex)(u"não dá para %s %s: %s" % (verbo, quem, ex))
    try:
        O.compilar(cd, doc, gravar=False)
    except E.Recusado as ex:
        raise E.Recusado(u"não dá para %s %s: o documento que sobra não passa na conferência do eixo: %s"
                         % (verbo, quem, ex))
    return doc, e


def propor_desfazer(cd, op_id):
    u"""O documento que existiria se SO aquela operacao nao tivesse acontecido. Nao grava nada."""
    return _propor(cd, op_id, False)[0]


def propor_refazer(cd, op_id):
    u"""O documento com aquela operacao de volta, no lugar em que ela estava. Nao grava nada."""
    return _propor(cd, op_id, True)[0]


def desfazer(cd, op_id, ticket=None, resumo=None):
    u"""Grava uma versao NOVA sem aquela operacao (a antiga continua onde estava) e devolve
    (k, caminho), como o `salvar`. Como ele, nao compila o timeline.json nem enfileira render."""
    doc, e = _propor(cd, op_id, False)
    return E.salvar(cd, doc, ticket=ticket, resumo=resumo or u"desfez a operação %s" % _nome(e), desfez=op_id)


def refazer(cd, op_id, ticket=None, resumo=None):
    u"""O inverso do `desfazer`: grava uma versao nova com a operacao de volta."""
    doc, e = _propor(cd, op_id, True)
    return E.salvar(cd, doc, ticket=ticket, resumo=resumo or u"refez a operação %s" % _nome(e), refez=op_id)
