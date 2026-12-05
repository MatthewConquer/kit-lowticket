# -*- coding: utf-8 -*-
u"""A logica do editor de criativos: o documento `edicao.json`, o que a linha do tempo recebe e o
que a tela recusa. Aqui nao mora HTML nenhum; quem desenha e o painel/tela_editor.py.

O eixo do tempo e o audio da narracao, e ele e INDIVISIVEL. A duracao de cada bloco de video e
onde a frase dele termina: o motor deriva `cortes[i] = palavras[ate_palavra-1]["end"]`. Tres
consequencias, e nenhuma delas e gosto:

1. `reordenar` troca o CONTEUDO entre duas posicoes e nao mexe em `t` nem em `dur`. Ate 08/11/2026
   o motor movia a janela de tempo junto com o conteudo, e isso descasava o criativo inteiro: a
   imagem passava a mostrar o trecho de outra frase.
2. `opcoes_timeline` entrega `editable.updateTime = False`. Na vis-timeline e o mesmo interruptor
   que liga arrastar e redimensionar, e entre deixar esticar a borda e perder o arrastar nativo a
   escolha e obvia: a borda e uma palavra. O arrastar que reordena e nosso, no editor.js, e passa
   por `reordenar`.
3. `deslizar` e a UNICA edicao livre da janela: muda `fonte_de` dentro do take, com `dur` parado.

E uma quarta, que nasceu de um defeito real: `biblioteca` carrega `mostra`, `leitura` e
`descartado` de cada take. Em 18/11/2026 uma troca de take escolheu justamente um take que o
sistema havia descartado por ter legenda queimada em portugues; o criativo saiu com duas legendas
empilhadas, ilegivel, e nenhuma conferencia pegou.

E nao e caso de borda: no criativo de referência 4 dos 13 clipes estao em takes que o
`leitura.json` marca com problema, inclusive o `c01`, que e a abertura, e o `c06`, cujo problema e
"todas as etiquetas em quadro estao em portugues e sao legiveis, num criativo de oferta em
espanhol". O criativo foi ao ar assim. Por isso `clipes_com_problema` existe: a tela mostra o aviso
em cima, antes de qualquer clique, e marca o clipe na propria linha do tempo.
"""
from __future__ import unicode_literals

import json
import os

from motor import config

# O exemplo mora em `painel/exemplos/`, e NAO em `tests/`, porque ele e CONTEUDO: a tela abre com
# ele quando nao ha criativo escolhido, entao ele vai publicado e aparece na tela de quem instalar o
# kit. Dentro de `tests/` ele seria julgado pela regua de fixture, que e a frouxa, e foi exatamente
# assim que uma captura de criativo real (titulo, narracao e texto do entregavel de uma oferta) ficou
# servida como exemplo. O arquivo de hoje e inventado linha por linha, pelo
# `kit-lowticket-notas/scripts/gerar_exemplo_editor.py`, que explica cada escolha.
CAMINHO_EXEMPLO = os.path.join(os.path.dirname(os.path.abspath(__file__)),
                               "exemplos", "edicao-exemplo.json")

RECUSA_REDIMENSIONAR = (u"A borda deste bloco é uma palavra: esticar faria a imagem mentir sobre o "
                        u"que a voz está dizendo. Para mudar o que aparece, arraste o bloco (troca "
                        u"de posição) ou deslize a janela dentro do take.")

RECUSA_DESLIZAR = (u"A janela não cabe no take: o ponto de entrada mais a duração do bloco passa "
                   u"do fim do arquivo de origem.")

ROTULOS = {"video": u"vídeo", "audio": u"narração", "legenda": u"legenda",
           "sobreposicao": u"sobreposições"}


def carregar_exemplo():
    u"""O documento de exemplo (13 clipes, narracao de 74,17 s), inventado: ver CAMINHO_EXEMPLO."""
    with open(CAMINHO_EXEMPLO, "rb") as f:
        return json.loads(f.read().decode("utf-8"))


def carregar(pasta=None):
    u"""O documento do criativo: o `edicao.json` gravado, senao a derivacao do backend, senao a
    fixture. A ordem e essa porque o gravado e o que o operador editou, e derivar por cima dele
    jogaria a edicao fora. O import da construcao/edicao.py e tardio e protegido de proposito: a
    tela tem de abrir mesmo sem ela, e e assim que ela abriu enquanto o backend nao existia."""
    if pasta:
        alvo = os.path.join(pasta, "edicao.json")
        if os.path.isfile(alvo):
            with open(alvo, "rb") as f:
                return json.loads(f.read().decode("utf-8"))
        try:
            from construcao import edicao
            return edicao.derivar(pasta)
        except Exception:
            pass
    return carregar_exemplo()


def trilha(doc, tid):
    for t in doc.get("trilhas") or []:
        if t.get("id") == tid:
            return t
    return None


def por_tipo(doc, tipo):
    return [t for t in (doc.get("trilhas") or []) if t.get("tipo") == tipo]


def clipes(doc, tid="v1"):
    t = trilha(doc, tid) or {}
    return t.get("clipes") or []


def ms(seg):
    u"""A vis-timeline pensa em datas. Segundo do programa vira milissegundo desde a epoca, e o
    eixo e formatado como mm:ss no editor.js: nenhum fuso entra nessa conta porque o zero do
    programa e o zero da epoca."""
    return int(round(float(seg or 0) * 1000))


def duracao(doc):
    p = doc.get("programa") or {}
    return float(p.get("duracao") or p.get("narracao") or 0.0)


def divergencia(doc):
    u"""A marca de divergencia entre o `legendas.ass` compilado e a legenda derivada da transcricao,
    que o backend grava em `derivado_de.legenda_divergente` (bool) e `derivado_de.legenda_divergencia`
    (o motivo). Ela quer dizer que alguem ajustou o `.ass` na mao: reabrir para edicao apagaria esse
    ajuste, entao a tela abre em modo leitura. `derivado_de.divergencia` fica aceito porque foi a
    chave que esta tela leu antes da decisao do condutor, e um documento velho nao deve abrir
    editavel por engano."""
    dd = doc.get("derivado_de") or {}
    if dd.get("legenda_divergente") or dd.get("legenda_divergencia"):
        return dd.get("legenda_divergencia") or u"o .ass compilado não bate com a legenda derivada"
    if dd.get("divergencia"):
        return dd["divergencia"]
    for t in por_tipo(doc, "legenda"):
        if t.get("divergencia"):
            return t["divergencia"]
    return u""


def clipes_com_problema(doc):
    u"""Os clipes cujo take o inventario marcou com problema, com o motivo. Nao e nota de rodape: e
    o caso comum (4 em 13 no criativo real), e a tela e o primeiro lugar do sistema onde esse dado
    chega aos olhos de alguem."""
    return [{"id": c.get("id"), "arquivo": (c.get("origem") or {}).get("arquivo") or u"",
             "motivo": (c.get("origem") or {}).get("descartado") or u""}
            for c in clipes(doc) if (c.get("origem") or {}).get("descartado")]


def somente_leitura(doc):
    return bool(divergencia(doc))


def proxies_faltando(doc, pasta=None):
    u"""Os proxies que a previa nao vai achar: os que o documento nao declara e, quando a pasta do
    criativo esta na mao, os que ele declara e nao estao no disco. O agente B produz esses
    arquivos; sem eles a previa avisa em vez de quebrar."""
    faltam = []
    for t in doc.get("trilhas") or []:
        for c in t.get("clipes") or []:
            p = c.get("proxy")
            if not p:
                faltam.append(u"%s (%s): o documento não declara proxy" % (c.get("id"), t.get("id")))
            elif pasta and not os.path.isfile(os.path.join(pasta, p.replace("/", os.sep))):
                faltam.append(p)
    return faltam


def proxies_validos(doc, pasta=None):
    u"""{id do clipe: o `_proxy/clip_NN.mp4` dele ainda corresponde ao conteudo dele}.

    Campo DERIVADO, calculado no carregamento: nao entra no schema do documento, porque nao e
    um fato sobre a edicao, e um fato sobre o que esta no disco neste instante.

    O defeito que isto conserta: depois de uma troca de take ou de um deslize de janela, o
    clip_NN.mp4 daquele bloco deixa de corresponder ao conteudo. Em 18/11/2026 a tela resolvia
    isso so na memoria do navegador (a marca `_refeito` do editor.js), e gravada e reaberta ela
    mostraria o proxy velho com toda a confianca, sem saber.

    Quem responde e o `proxies.estado_do_clipe`, que le o `_proxy/_indice.json`: um leitor so
    para o indice, e nao dois com a mesma conta escrita em dois lugares. Ele compara a
    `assinatura` do clipe com a `assinatura_clipe` que o indice registra, e devolve VALE, VELHO,
    DESCONHECIDO ou FALTA.

    SO VALE E VALIDO: DESCONHECIDO (indice de antes do campo, ilegivel ou ausente) entra aqui
    como invalido. Nao inverta isto achando que esta otimizando: assumido invalido, a previa cai
    para o proxy do take com o deslocamento certo, que e correto e so mais lento; assumido
    valido, ela mostra com confianca um quadro que nao e mais o daquele bloco.

    A miniatura segue o mesmo veredito do bloco porque nasce da mesma assinatura (ela e o
    primeiro quadro do proprio clip_NN.mp4).

    Sem a pasta do criativo, ou sem o modulo de proxies instalado, a resposta e invalido para
    todos: a tela tem de abrir de qualquer jeito, e foi assim que ela abriu antes do backend
    existir."""
    try:
        from construcao import proxies as PX
    except Exception:
        PX = None
    out = {}
    for c in clipes(doc):
        ok = False
        if PX and pasta:
            try:
                ok = PX.estado_do_clipe(pasta, c)["proxy"] == PX.VALE
            except Exception:
                ok = False
        out[c.get("id")] = ok
    return out


def biblioteca(doc):
    u"""Os takes que o documento usa, um por arquivo, com o que esta ESCRITO em cada um."""
    vistos, saida = {}, []
    for c in clipes(doc):
        o = c.get("origem") or {}
        arq = o.get("arquivo") or u"?"
        if arq in vistos:
            vistos[arq]["usos"].append(c.get("id"))
            continue
        item = {"arquivo": arq, "dur_fonte": o.get("dur_fonte") or 0.0,
                "largura": o.get("largura") or 0, "altura": o.get("altura") or 0,
                "hdr": bool(o.get("hdr")), "mostra": o.get("mostra") or u"",
                "leitura": o.get("leitura") or u"",
                "descartado": o.get("descartado") or u"", "usos": [c.get("id")]}
        vistos[arq] = item
        saida.append(item)
    return saida


def grupos_timeline(doc):
    u"""Uma faixa por trilha, na ordem do CapCut: video em cima, audio, legenda, sobreposicao."""
    ordem = {"video": 0, "audio": 1, "legenda": 2, "sobreposicao": 3}
    ts = sorted(doc.get("trilhas") or [], key=lambda t: (ordem.get(t.get("tipo"), 9), t.get("ordem", 0)))
    return [{"id": t.get("id"), "content": u"%s · %s" % (t.get("id"), ROTULOS.get(t.get("tipo"), t.get("tipo") or u"")),
             "className": "ed-g-" + (t.get("tipo") or "")} for t in ts]


def _item_video(c):
    o = c.get("origem") or {}
    mau = o.get("descartado") or u""
    return {"id": c.get("id"), "group": "v1", "start": ms(c.get("t")), "end": ms(c.get("t", 0) + c.get("dur", 0)),
            # o aviso entra no proprio rotulo do bloco: na linha do tempo, sem clique nenhum
            "content": u"%s%s · %s" % (u"⚠ " if mau else u"", c.get("id"), o.get("arquivo") or u"?"),
            "className": "ed-item ed-clipe" + (" ed-descartado" if mau else ""),
            "arquivo": o.get("arquivo") or u"", "mostra": o.get("mostra") or u"",
            "leitura": o.get("leitura") or u"", "descartado": mau,
            "dur": c.get("dur"), "fonte_de": c.get("fonte_de"), "dur_fonte": o.get("dur_fonte") or 0.0,
            "largura": o.get("largura") or 0, "altura": o.get("altura") or 0,
            "palavra_de": c.get("palavra_de"), "palavra_ate": c.get("palavra_ate"),
            "proxy": c.get("proxy") or u"", "assinatura": c.get("assinatura") or u"",
            "quadro": "_proxy/quadros/%s.jpg" % (c.get("id") or "")[1:]}


def itens_timeline(doc):
    u"""Os itens da vis-timeline. O bloco de narracao e UM so, com a classe `ed-espinha`: ele e
    desenhado travado, com a forma de onda, e e isso que explica sem texto por que a borda dos
    blocos de video nao estica."""
    itens = [_item_video(c) for c in clipes(doc)]
    for t in por_tipo(doc, "audio"):
        for c in t.get("clipes") or []:
            itens.append({"id": c.get("id"), "group": t.get("id"), "start": ms(c.get("t")),
                          "end": ms(c.get("t", 0) + c.get("dur", 0)),
                          "content": u"%s · narração (espinha)" % (c.get("origem") or {}).get("arquivo", u""),
                          "className": "ed-item ed-espinha", "proxy": c.get("proxy") or u"",
                          "dur": c.get("dur"), "ganho": c.get("ganho", 1.0)})
    for t in por_tipo(doc, "legenda"):
        for b in t.get("blocos") or []:
            itens.append({"id": b.get("id"), "group": t.get("id"), "start": ms(b.get("t")),
                          "end": ms(b.get("t", 0) + b.get("dur", 0)), "content": b.get("texto") or u"",
                          "className": "ed-item ed-legenda", "palavras": b.get("palavras") or []})
    for t in por_tipo(doc, "sobreposicao"):
        for c in t.get("clipes") or []:
            itens.append({"id": c.get("id"), "group": t.get("id"), "start": ms(c.get("t")),
                          "end": ms(c.get("t", 0) + c.get("dur", 0)), "content": c.get("id"),
                          "className": "ed-item ed-sobre"})
    return itens


def opcoes_timeline(doc):
    u"""A configuracao que vai para a vis-timeline. `updateTime` e `updateGroup` ficam em False, e
    `overrideItems` em True para que nenhum item consiga ligar a edicao por conta propria: na
    vis-timeline esse e o interruptor de arrastar E de redimensionar, e a borda e uma palavra.
    Quem arrasta para reordenar e o editor.js, que chama `reordenar` e preserva `t` e `dur`."""
    fim = ms(duracao(doc))
    return {
        "editable": {"add": False, "remove": False, "updateTime": False, "updateGroup": False,
                     "overrideItems": True},
        "selectable": True, "multiselect": False, "stack": False, "stackSubgroups": False,
        # zoomKey e obrigatorio junto de horizontalScroll: sem ele a vis-timeline desliga o rolar
        # horizontal e a roda do mouse so da zoom, que numa trilha de 74 s e o gesto errado
        "zoomable": True, "moveable": True, "horizontalScroll": True, "zoomKey": "ctrlKey",
        "verticalScroll": False,
        "showCurrentTime": False, "showMajorLabels": False, "showTooltips": False,
        "min": 0, "max": fim + 1000, "start": 0, "end": fim + 500,
        "zoomMin": 2000, "zoomMax": max(fim * 2, 8000),
        "margin": {"item": {"horizontal": 1, "vertical": 4}, "axis": 2},
        "orientation": {"axis": "top", "item": "top"},
        "format": {"minorLabels": {"millisecond": "mm:ss.S", "second": "mm:ss", "minute": "mm:ss"}},
    }


def reordenar(doc, de, para):
    u"""Troca o CONTEUDO de duas posicoes da trilha de video. `t`, `dur`, `palavra_de` e
    `palavra_ate` ficam onde estao: eles sao a fronteira da frase, nao do clipe."""
    cs = clipes(doc)
    a = next((c for c in cs if c.get("id") == de), None)
    b = next((c for c in cs if c.get("id") == para), None)
    if a is None or b is None or a is b:
        return False
    for k in ("origem", "fonte_de", "proxy", "assinatura"):
        a[k], b[k] = b.get(k), a.get(k)
    return True


def deslizar(doc, cid, fonte_de):
    u"""Muda o ponto de entrada dentro do take, com a duracao parada. A folga de 0,05 s e a mesma
    do contrato: `fonte_de + dur <= dur_fonte + 0.05`."""
    c = next((x for x in clipes(doc) if x.get("id") == cid), None)
    if c is None:
        return False
    novo = float(fonte_de)
    if novo < 0:
        return False
    limite = float((c.get("origem") or {}).get("dur_fonte") or 0.0)
    if novo + float(c.get("dur") or 0.0) > limite + 0.05:
        return False
    c["fonte_de"] = round(novo, 2)
    return True


def proxies_de_take(doc):
    u"""{id do clipe: o `_proxy/take-<slug>.mp4` daquele take}.

    Campo DERIVADO, como a `validade`. O nome do arquivo e `"take-%s.mp4" % criativos.slug(nome sem
    extensao)` (construcao/proxies.py), e o slug tira acento, troca o que nao e letra ou numero por
    hifen e BAIXA A CAIXA. O editor.js montava esse nome por conta propria, so tirando a extensao, e
    errava em todo take cujo nome tivesse maiuscula ou ponto: `IMG_3942.MOV` virava
    `take-IMG_3942.mp4` e o arquivo no disco e `take-img-3942.mp4`. O resultado era a previa cair
    para um 404 justamente quando ela mais precisa do take cru (enquadramento, velocidade, troca de
    take), e mostrar preto. Visto na tela em 18/11/2026, no c10 do criativo de teste.

    A regra fica aqui, de um lado so: o navegador recebe o caminho pronto."""
    try:
        from construcao import criativos as CC
    except Exception:
        return {}
    out = {}
    for c in clipes(doc):
        arq = (c.get("origem") or {}).get("arquivo") or ""
        if arq:
            out[c.get("id")] = "_proxy/take-%s.mp4" % CC.slug(os.path.splitext(arq)[0])
    return out


def historico(pasta):
    u"""O historico de operacoes do criativo, para a tela montar a lista do desfazer parcial.

    Protegido como o resto do carregamento: sem a construcao instalada, ou num criativo que nunca
    foi editado, a tela mostra a frase que explica em vez de nao abrir."""
    try:
        from construcao import edicao as EE
        return EE.historico(pasta)
    except Exception as ex:
        return {"ha_registro": False, "consistente": False, "operacoes": [],
                "porque": u"não deu para ler o histórico deste criativo (%s)" % ex}


def palavras_da_narracao(pasta):
    u"""As palavras da transcricao, 1 em diante, com o tempo de cada uma.

    E com esta lista que a tela do corte mostra QUAIS palavras vao sair antes de confirmar. O indice
    comeca em 1 porque e o que o `corte_narracao` usa, e numerar diferente na tela seria pedir ao
    operador para converter de cabeca."""
    try:
        from construcao import timeline_calc as TC
        from construcao import criativos as CC
        tr = CC._json(os.path.join(pasta, "transcricao.json"), {}) or {}
        return [{"i": i, "texto": (w.get("word") or u"").strip(),
                 "de": round(float(w["start"]), 2), "ate": round(float(w["end"]), 2)}
                for i, w in enumerate(TC._palavras(tr), 1)]
    except Exception:
        return []


def base_arq(pasta, doc):
    u"""O prefixo que a previa usa para pedir os proxies ao painel (`/arq/<relativo a OFERTAS_DIR>`).
    Fora de OFERTAS_DIR nao ha rota: a previa fica sem imagem e o aviso explica."""
    if not pasta:
        return u""
    base = os.path.realpath(config.OFERTAS_DIR)
    alvo = os.path.realpath(pasta)
    if alvo != base and not alvo.startswith(base + os.sep):
        return u""
    rel = os.path.relpath(alvo, base).replace(os.sep, "/")
    return u"/arq/" + ("" if rel == "." else rel + "/")
