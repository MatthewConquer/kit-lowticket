# -*- coding: utf-8 -*-
u"""O caminho de volta do editor: compilar o documento, gravar a versao e enfileirar o render.

Ate 18/11/2026 a tela do editor lia, mostrava, tocava e deixava editar, e NAO salvava: o que o
operador mexia morria no fechar da aba. Aqui mora o fecho do laco, e ele tem uma ordem que nao e
gosto:

    1. VALIDA antes de escrever (`edicao.compilar` com gravar=False). Meia timeline no disco e pior
       que nenhuma: o render aceita e o QA so reclama no fim, depois de 498 s medianos de render.
       Documento recusado nao deixa nem rastro: nem timeline.json, nem versao, nem ticket.
    2. guarda o final.mp4 atual como final-vK.mp4, porque o render novo escreve final.mp4 em cima e
       sem isso a versao que o operador tinha desaparece (e nao ha lado a lado para comparar).
    3. `edicao.salvar` ANTES de `edicao.compilar(gravar=True)`. A ordem importa: o `salvar` grava o
       edicao-v0.json derivando dos arquivos do criativo, e se o timeline.json ja estivesse
       reescrito o "v0" seria uma foto do estado NOVO, ou seja um desfazer que nao desfaz.
    4. enfileira UM ticket do fluxo revisar-criativo, no mesmo formato do
       `criativos._nova_revisao` (legendas, renderizar, validar, entrega: 261 s e 268 s medidos ao
       vivo em 18/11/2026). Nao reaproveitamos aquela funcao porque ela indexa a revisao por conta
       propria, e `edicao.salvar` tambem indexa: sairiam duas entradas em `revisoes` e o K do
       documento ficaria uma casa fora do K do final-vK.mp4.

A regeracao dos proxies tambem mora aqui e NAO roda dentro da requisicao: medido em 18/11/2026 no
criativo de 13 blocos, os blocos custam 88 s e a pasta inteira com os takes 275 s.
"""
from __future__ import unicode_literals

import io
import json
import os
import shutil
import threading
import time
import urllib.parse

from motor import config
from construcao import criativos as C
from construcao import edicao as E

FLUXO = "revisar-criativo"
# a mesma do `criativos._nova_revisao`: revisao de criativo tem vaga propria no despachante
PRIORIDADE = 2
# a marca de "esta gerando" e um arquivo e nao uma variavel de processo: o painel pode ser
# reiniciado no meio, e um arquivo velho se apaga olhando a data (ver `gerando`)
MARCA = "_gerando"
RELATORIO = "_relatorio.json"
# Uma geracao inteira com os takes custou 275 s. Marca mais velha que isto e sobra de um painel que
# morreu no meio, nao geracao andando: insistir nela travaria o botao para sempre.
MARCA_VELHA = 1800
# as threads vivas, por pasta de criativo, para quem precisa esperar (o teste, e o segundo clique)
_VIVAS = {}


def caminho(oferta_dir, pasta):
    u"""A pasta do criativo. `basename` de proposito: o nome vem de formulario."""
    return os.path.join(C.raiz(oferta_dir), os.path.basename((pasta or "").rstrip("/\\")))


def ler_doc(bruto):
    u"""O documento que o navegador postou. Devolve (doc, erro).

    A tela posta a foto inteira do documento, nao uma operacao: o navegador e quem tem o estado
    depois de meia hora de edicao, e mandar operacao por operacao faria o servidor e o navegador
    discordarem na primeira que se perdesse."""
    try:
        doc = json.loads(bruto or "")
    except Exception:
        return None, u"o documento que o navegador enviou não é JSON válido: nada foi gravado"
    if not isinstance(doc, dict) or not E.trilha(doc, "v1"):
        return None, u"o documento que o navegador enviou não tem a trilha de vídeo: nada foi gravado"
    return doc, None


def _reassinar(doc):
    u"""Documento novo com a assinatura de cada clipe refeita pelo motor.

    O editor.js muda `fonte_de` e troca `origem` entre posicoes, e nao mexe na assinatura: ela e
    um sha1 de (arquivo, fonte_de, dur, hdr) com casas fixas (edicao.assinatura), e quem assina e
    o motor, em um lugar so. Achado em 18/11/2026 usando a tela de verdade: a primeira edicao
    salva pelo navegador gravou a janela nova com a assinatura velha. Assinatura velha e uma
    mentira cara: e por ela que o render decide o que reaproveitar e que a previa decide se o
    proxy daquele bloco ainda vale, entao o bloco editado voltaria com a imagem antiga.

    E OS TRES CAMPOS DE IMAGEM passam pelos normalizadores do motor antes da assinatura, pelo mesmo
    motivo e por um segundo. O mesmo motivo: quem decide a forma canonica e o motor, em um lugar so.
    O segundo apareceu usando a tela em 18/11/2026: o navegador manda `"ampliacao": 1` (JSON nao tem
    float nem int, e 1 volta como int em Python) e o `aplicar` produz `1.0`. A foto postada ficava
    diferente da que a reaplicacao das operacoes produz por causa de UM ponto zero, e o
    `edicao_historico.registrar` descartava o registro inteiro: o desfazer parcial morria em
    silencio a cada enquadramento salvo. Normalizar aqui tambem faz valer, do lado do servidor, que
    neutro e ausente: valor neutro que o navegador tenha gravado por engano sai do documento em vez
    de mudar a assinatura de todos os blocos.

    So a assinatura: `t` e `dur` ficam como vieram, de proposito. Recalcular `t` aqui faria as
    conferencias de lacuna e de sobreposicao do `compilar` passarem sempre, e elas existem
    justamente para pegar documento que mente sobre o eixo."""
    doc = json.loads(json.dumps(doc))
    normais = (("enquadramento", E.normalizar_enquadramento), ("velocidade", E.normalizar_velocidade),
               ("cor", E.normalizar_cor))
    for c in E.trilha(doc, "v1")["clipes"]:
        # `t` vira float SEM mudar de valor, e isso nao e recalcular: e so tirar a diferenca de TIPO
        # que o JSON nao sabe guardar. O `_recalcular` do motor escreve round(t, 2), que e float, e
        # o documento gravado traz `0` e `41` como inteiros; o `edicao_historico._igual` compara
        # json.dumps, onde "0" e "0.0" sao textos diferentes, e o registro da versao era descartado
        # a cada salvar. Medido na tela em 18/11/2026: c01 (t=0) e c08 (t=41) do criativo de teste.
        c["t"] = round(float(c.get("t") or 0), 2)
        for campo, normalizar in normais:
            if campo in c:
                valor = normalizar(c[campo])
                if valor is None:
                    c.pop(campo)
                else:
                    c[campo] = valor
        E._assinar(c)
    p = doc.get("programa") or {}
    if p.get("duracao") is not None:
        p["duracao"] = round(float(p["duracao"]), 2)
    return doc

def _resumo(cd, doc):
    u"""O que mudou, para a linha de `revisoes` dizer algo a quem olhar daqui a um mes.

    Sai da assinatura de cada clipe, que e exatamente o que o render usa para decidir o que refazer:
    bloco com assinatura nova e bloco que vai ser renderizado outra vez."""
    antes = C._json(os.path.join(cd, E.DOC_ATUAL))
    if not antes or not E.trilha(antes, "v1"):
        try:
            antes = E.derivar(cd)
        except Exception:
            return u""
    a = {c.get("id"): c.get("assinatura") for c in E.trilha(antes, "v1")["clipes"]}
    mud = [c.get("id") for c in E.trilha(doc, "v1")["clipes"]
           if a.get(c.get("id")) != c.get("assinatura")]
    if not mud:
        return u"nenhum bloco mudou de conteúdo: salvo como estava"
    return u"%d bloco(s) com conteúdo novo: %s" % (len(mud), u", ".join(x for x in mud if x))


def _guardar_final(cd, k):
    u"""O final.mp4 atual passa a ser final-vK.mp4, como no `criativos._nova_revisao`."""
    atual = os.path.join(cd, "final.mp4")
    if os.path.exists(atual):
        shutil.move(atual, os.path.join(cd, "final-v%d.mp4" % k))


def _enfileirar(oferta_dir, ticket_constr, cd, pasta, tid):
    u"""O ticket do fluxo revisar-criativo, no formato do `criativos._nova_revisao`."""
    meta = C._json(os.path.join(cd, "meta.json"), {}) or {}
    entrada = dict(ticket_constr.get("entrada") or {})
    entrada.update({"criativo": "Criativos/" + os.path.basename(cd),
                    "criativo_nome": meta.get("nome") or pasta,
                    "voz": meta.get("voz", getattr(C, "VOZ_PADRAO", ""))})
    C._salvar(os.path.join(config.FILA_DIR, tid + ".json"),
              {"id": tid, "oferta": ticket_constr["oferta"], "fluxo": FLUXO,
               "prioridade": PRIORIDADE, "entrada": entrada, "estado": "pendente", "passo": 0,
               "origem": ticket_constr["id"]})


def salvar(oferta_dir, ticket_constr, pasta, doc, operacoes=None):
    u"""Compila, grava a versao e enfileira o render. Devolve (resultado, erro).

    O erro e a frase que o motor devolveu, sem reescrever: ela ja explica o problema em portugues
    claro, e reescrever aqui seria uma segunda verdade sobre a mesma recusa.

    `operacoes` e a lista que o navegador fez desde a versao anterior, no formato que o
    `edicao_operar.aplicar` entende. Ate 18/11/2026 esta funcao chamava `E.salvar` SEM ela, e por
    isso toda versao saia sem `registro`: o desfazer parcial existia no motor e nao existia na
    pratica, porque nunca havia registro de onde desfazer. Passar None continua valendo e quer dizer
    "nao se sabe o que foi feito": a versao fica sem registro e encerra o historico dali para a
    frente, que e melhor que um registro inventado (reaplicar operacao errada produz documento
    errado sem erro nenhum)."""
    cd = caminho(oferta_dir, pasta)
    if not os.path.isdir(cd):
        return None, u"esse criativo não existe nesta oferta: %s" % os.path.basename(cd)
    # 1. a assinatura e do motor, e so entao valida: tudo ANTES de escrever qualquer arquivo
    try:
        doc = _reassinar(doc)
        E.compilar(cd, doc, gravar=False)
    except E.Recusado as ex:
        return None, u"%s" % ex
    except Exception as ex:
        return None, u"o documento não tem o formato do contrato (%s): nada foi gravado" % ex
    resumo = _resumo(cd, doc)
    meta = C._json(os.path.join(cd, "meta.json"), {}) or {}
    k = len(meta.get("revisoes") or []) + 1
    tid = "%s-r%d" % (meta.get("ticket") or ("criat-%s-%s" % (C.base_id(ticket_constr),
                                                             os.path.basename(cd)[:2])), k)
    # 2. e 3. o final anterior, a versao do documento e so entao o timeline.json
    _guardar_final(cd, k)
    k_, documento = E.salvar(cd, doc, ticket=tid, resumo=resumo, operacoes=operacoes)
    E.compilar(cd, doc, gravar=True)
    # 4. o render
    _enfileirar(oferta_dir, ticket_constr, cd, pasta, tid)
    return {"k": k_, "ticket": tid, "documento": os.path.basename(documento),
            "resumo": resumo, "criativo": "Criativos/" + os.path.basename(cd)}, None


def desfazer(oferta_dir, ticket_constr, pasta, op_id, refazer=False):
    u"""Desfaz (ou refaz) UMA operacao do historico e enfileira o render. Devolve (resultado, erro).

    Passa pelo mesmo caminho do `salvar`, e na mesma ordem, por um motivo so: o documento que sobra
    de um desfazer parcial e um documento como qualquer outro, e tem de ser validado, versionado e
    renderizado pelo caminho que o resto do sistema ja conhece. O `propor_desfazer` devolve esse
    documento SEM gravar nada, justamente para ele poder entrar aqui pela porta da frente."""
    from construcao import edicao_historico as H
    cd = caminho(oferta_dir, pasta)
    if not os.path.isdir(cd):
        return None, u"esse criativo não existe nesta oferta: %s" % os.path.basename(cd)
    try:
        doc = H.propor_refazer(cd, op_id) if refazer else H.propor_desfazer(cd, op_id)
        E.compilar(cd, doc, gravar=False)
    except E.Recusado as ex:
        return None, u"%s" % ex
    resumo = u"%s a operação %s" % (u"refez" if refazer else u"desfez", op_id)
    meta = C._json(os.path.join(cd, "meta.json"), {}) or {}
    k = len(meta.get("revisoes") or []) + 1
    tid = "%s-r%d" % (meta.get("ticket") or ("criat-%s-%s" % (C.base_id(ticket_constr),
                                                              os.path.basename(cd)[:2])), k)
    # o final.mp4 so sai do lugar depois de a versao estar gravada: o desfazer refaz a conferencia
    # por dentro e ainda pode recusar, e uma recusa nao pode deixar o criativo sem o video que ele
    # tinha
    try:
        if refazer:
            k_, documento = H.refazer(cd, op_id, ticket=tid, resumo=resumo)
        else:
            k_, documento = H.desfazer(cd, op_id, ticket=tid, resumo=resumo)
    except E.Recusado as ex:
        return None, u"%s" % ex
    _guardar_final(cd, k)
    E.compilar(cd, doc, gravar=True)
    _enfileirar(oferta_dir, ticket_constr, cd, pasta, tid)
    return {"k": k_, "ticket": tid, "documento": os.path.basename(documento), "resumo": resumo,
            "criativo": "Criativos/" + os.path.basename(cd)}, None


# ---------- acompanhar ----------
def _url(cd, nome):
    u"""O /arq/ de um arquivo do criativo. Fora de OFERTAS_DIR nao ha rota, e ai nao ha video."""
    base = os.path.realpath(config.OFERTAS_DIR)
    alvo = os.path.realpath(cd)
    if alvo != base and not alvo.startswith(base + os.sep):
        return u""
    rel = os.path.relpath(alvo, base).replace(os.sep, "/")
    return u"/arq/" + urllib.parse.quote(("" if rel == "." else rel + "/") + nome)


def _anterior(cd):
    u"""O final-vK.mp4 de K mais alto: a versao que o operador tinha antes desta edicao."""
    melhor, nome = -1, u""
    for a in sorted(os.listdir(cd)) if os.path.isdir(cd) else []:
        if a.startswith("final-v") and a.endswith(".mp4"):
            try:
                k = int(a[7:-4])
            except ValueError:
                continue
            if k > melhor:
                melhor, nome = k, a
    return nome


def estado(tid):
    u"""O estado do ticket de render, para a tela poder dizer "esta rodando" e "acabou".

    O render leva uns 4 minutos (261 s e 268 s medidos ao vivo em 18/11/2026), e sem isto o
    operador salva e fica olhando uma tela que nao muda, sem saber se o clique pegou."""
    from painel import dados as D
    vazio = {"ticket": tid, "estado": u"", "passo_n": 0, "passos": 0, "passo_nome": u"",
             "vivo": False, "video": u"", "video_anterior": u"", "criativo": u"", "nota": u"",
             "erro": u""}
    t = D.ticket(tid) if tid else None
    if not t:
        return dict(vazio, erro=u"o ticket %s não está mais na fila" % tid)
    passos = (D.fluxo(t.get("fluxo") or "") or {}).get("passos") or []
    i = t.get("passo") or 0
    criativo = (t.get("entrada") or {}).get("criativo") or u""
    cd = os.path.join(D.pasta_oferta(t), criativo.replace("/", os.sep))
    hist = [h for h in (t.get("historico") or []) if h.get("passo") == i]
    pronto = t.get("estado") == "concluido"
    return {"ticket": tid, "estado": t.get("estado") or u"",
            "passo_n": min(i + 1, len(passos)) if passos else 0, "passos": len(passos),
            "passo_nome": passos[i].get("nome", u"") if 0 <= i < len(passos) else u"",
            "vivo": t.get("estado") in C.VIVOS, "criativo": criativo,
            "video": _url(cd, "final.mp4") if (pronto and os.path.exists(os.path.join(cd, "final.mp4"))) else u"",
            "video_anterior": _url(cd, _anterior(cd)) if _anterior(cd) else u"",
            "nota": (hist[-1].get("nota") or u"") if hist else u"",
            "erro": u"o passo %s falhou" % (passos[i].get("nome") if 0 <= i < len(passos) else i)
                    if t.get("estado") == "falhou" else u""}


def ticket_de_render(cd):
    u"""O ticket da ultima revisao deste criativo, para a tela retomar o acompanhamento.

    O render leva uns 4 minutos e o operador recarrega a pagina, muda de aba, volta depois.
    Sem isto o acompanhamento so existe na memoria daquela aba: recarregou, sumiu, e a tela
    volta a nao dizer nada sobre o render que esta rodando naquele instante."""
    meta = C._json(os.path.join(cd, "meta.json"), {}) or {}
    revs = meta.get("revisoes") or []
    return (revs[-1].get("ticket") or u"") if revs else u""


# ---------- regerar os proxies ----------
def _marca(cd):
    from construcao import proxies as PX
    return os.path.join(PX.pasta(cd), MARCA)


def gerando(cd):
    u"""Esta gerando agora? Marca mais velha que MARCA_VELHA e sobra de painel reiniciado."""
    m = _marca(cd)
    try:
        return time.time() - os.path.getmtime(m) < MARCA_VELHA
    except OSError:
        return False


def esperar(cd, segundos=300):
    u"""Espera a geracao deste criativo terminar. Existe para o teste e para quem quer bloquear de
    proposito; a tela nunca espera: ela pergunta o estado."""
    th = _VIVAS.get(os.path.realpath(cd))
    if th:
        th.join(segundos)
    return not gerando(cd)


def regerar(oferta_dir, pasta):
    u"""Dispara a geracao dos proxies deste criativo numa thread. Devolve (resultado, erro).

    Nao espera: 88 s para os 13 blocos, 275 s com os takes. Quem acompanha e a tela, pelo
    `estado_proxies`."""
    cd = caminho(oferta_dir, pasta)
    if not os.path.isdir(cd):
        return None, u"esse criativo não existe nesta oferta: %s" % os.path.basename(cd)
    if gerando(cd):
        return None, u"os proxies deste criativo já estão sendo gerados: espere terminar"
    from construcao import proxies as PX
    pr = PX.pasta(cd)
    if not os.path.isdir(pr):
        os.makedirs(pr)
    with io.open(_marca(cd), "w", encoding="utf-8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S"))

    def rodar():
        from construcao import proxies as PXI
        rel = {}
        try:
            rel = PXI.gerar(cd, oferta_dir)
        except Exception as ex:
            rel = {"gerados": [], "mantidos": [], "falhas": [{"arquivo": u"", "motivo": u"%s" % ex}],
                   "segundos": 0, "bytes": 0}
        finally:
            try:
                C._salvar(os.path.join(pr, RELATORIO),
                          dict(rel, quando=time.strftime("%Y-%m-%d %H:%M")))
            finally:
                try:
                    os.remove(_marca(cd))
                except OSError:
                    pass

    th = threading.Thread(target=rodar, daemon=True)
    _VIVAS[os.path.realpath(cd)] = th
    th.start()
    return {"criativo": os.path.basename(cd)}, None


def estado_proxies(cd):
    u"""O que a tela mostra do lado do botao: esta gerando, e o que a ultima geracao fez."""
    from construcao import proxies as PX
    rel = C._json(os.path.join(PX.pasta(cd), RELATORIO)) or {}
    return {"gerando": gerando(cd), "gerados": len(rel.get("gerados") or []),
            "mantidos": len(rel.get("mantidos") or []), "falhas": rel.get("falhas") or [],
            "segundos": rel.get("segundos") or 0, "quando": rel.get("quando") or u""}
