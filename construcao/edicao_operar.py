# -*- coding: utf-8 -*-
u"""Mexer no documento de edicao e devolve-lo ao motor.

O `edicao` monta e versiona o documento; aqui ficam as duas coisas que mudam estado:

    aplicar(doc, operacao)  funcao pura: devolve um documento NOVO com a operacao feita,
                            recalculando `t` e `assinatura`. E o que a interface chama. Ter isso
                            como funcao testavel vale mais que espalhar a logica na tela.
    compilar(cd, doc)       escreve o timeline.json de volta, pelas mesmas conferencias do
                            `conferir_timeline`, e RECUSA documento que minta sobre o eixo.

Recusar em vez de remendar e a licao de 08/11/2026, reproduzida naquela revisao: meia timeline no
disco e pior que nenhuma, porque o render aceita e o QA so reclama no fim, depois de 498 s medianos
de render numa maquina de 4 nucleos sem aceleracao de hardware.
"""
from __future__ import unicode_literals
import json
import os

from construcao import criativos as C
from construcao import edicao as E
from construcao import timeline_calc as TC


def _cabe_no_take(c):
    u"""`fonte_de` e livre dentro do take, respeitando fonte_de + consumo <= dur_fonte + 0.05.

    O consumo e `dur` vezes a velocidade e nao `dur`: em 2x um bloco de 2 s come 4 s de take. Esta e
    a trava que a velocidade precisa, e e a unica que existe: o ffmpeg nao reclama de take curto, ele
    entrega um clipe curto, e o furo no eixo da narracao so apareceria no QA, depois do render."""
    o = c.get("origem") or {}
    tot = float(o.get("dur_fonte") or 0)
    gasto = E.consumo(c)
    if tot and float(c["fonte_de"]) + gasto > tot + E.SOBRA:
        v = E.normalizar_velocidade(c.get("velocidade"))
        porque = (u" (em %sx o bloco de %.2f s come %.2f s de take)"
                  % (E._fmt(v), float(c["dur"]), gasto)) if v else u""
        raise E.Recusado(u"%s tem %.2f s e a janela pedida vai de %.2f s a %.2f s%s"
                         % (o.get("arquivo"), tot, float(c["fonte_de"]),
                            float(c["fonte_de"]) + gasto, porque))


def _imagem_crua(c):
    u"""Os tres campos de imagem como estao no clipe, sem normalizar: o que a reordenacao carrega."""
    return dict((k, c[k]) for k in E.CAMPOS_IMAGEM if k in c)


def _por_imagem(c, img):
    for k in E.CAMPOS_IMAGEM:
        c.pop(k, None)
    c.update(img or {})


def _definir(c, campo, valor):
    u"""Grava o campo de imagem, ou o APAGA quando o valor normalizado e o de hoje.

    Apagar e o que mantem a promessa de que o neutro e indistinguivel do ausente: voltar o
    enquadramento para `caber` devolve o bloco a assinatura que ele tinha, e o clipe guardado no
    cache volta a servir em vez de ser recodificado."""
    if valor is None:
        c.pop(campo, None)
    else:
        c[campo] = valor


def _recalcular(doc):
    u"""Refaz o que e derivado depois de uma operacao: `t` acumulado e a assinatura de cada clipe.

    `t` e `dur` nunca sao editados direto. Quem muda `t` e a ordem dos clipes; quem muda `dur` e um
    corte de programa, e corte de programa mexe no eixo, nao na borda de um bloco.
    """
    t = 0.0
    for c in E.trilha(doc, "v1")["clipes"]:
        c["t"] = round(t, 2)
        t += float(c["dur"])
        E._assinar(c)
    doc["programa"]["duracao"] = round(t, 2)
    return doc


# A CLASSE DE CADA OPERACAO PARA O DESFAZER (construcao/edicao_historico.py). Desfazer uma operacao e
# reaplicar todas as outras sem ela, e o que torna isso seguro ou nao e do que cada uma depende:
#   posicao   reordenar. Os dois indices (`de` e `para`) valem na ordem que as reordenacoes anteriores
#             deixaram, e nao ha identidade que salve: sem a anterior, o mesmo indice cai em outro lugar.
#   troca     trocar_take. Substitui o material do bloco por inteiro (origem, janela, e apaga recorte,
#             velocidade e cor), entao nao depende de nada que veio antes dele.
#   material  deslizar_janela, enquadrar, definir_velocidade, corrigir_cor. Foram escolhidas olhando o
#             material que o bloco tinha na hora, e dependem da ultima troca daquele bloco: e o mesmo
#             principio pelo qual a troca apaga recorte e cor (escolhidos olhando OUTRO material).
#   grade     definir_transicao. Amarrada a um par de posicoes da grade, que a reordenacao nao mexe, e
#             que substitui a transicao do par por inteiro.
#   global    estilo_legenda. Faz `update` por chave: cada operacao so fala das chaves que cita.
#   trilha    definir_trilha_audio. Amarrada a um id de trilha (a2, a3), que a reordenacao dos
#             BLOCOS nao mexe, e que substitui a trilha por inteiro: nao depende de nada que
#             veio antes dela, como a `grade`. Nao e `grade` so para a mensagem do historico
#             nao falar de par de clipes quando o assunto e uma trilha de audio.
# Operacao que o `aplicar` aceita e nao esta aqui nao e registrada: sem classe nao se sabe do que ela
# depende, e reaplicar sem saber e como o desfazer erra em silencio. Um teste le o fonte do `aplicar`
# e falha se uma operacao nova aparecer sem classe. As tres recusadas no fim (redimensionar, esticar,
# encurtar) nao precisam de classe: nunca chegam a mudar o documento.
CLASSE = {"reordenar": "posicao",
          "trocar_take": "troca",
          "deslizar_janela": "material", "enquadrar": "material", "definir_velocidade": "material",
          "corrigir_cor": "material",
          "definir_transicao": "grade",
          "estilo_legenda": "global",
          "definir_trilha_audio": "trilha"}


def aplicar(doc, operacao):
    u"""Documento novo com a operacao feita. Funcao pura: o documento que entrou nao e tocado.

    reordenar          troca CONTEUDO entre posicoes (origem e fonte_de), preservando as duracoes e
                       as janelas de palavra de cada posicao
    trocar_take        o clipe passa a usar outro take, com a mesma duracao
    deslizar_janela    muda so o ponto de entrada dentro do take
    definir_transicao  liga ou desliga a transicao de um par de clipes
    estilo_legenda     muda o estilo da trilha de legenda
    definir_trilha_audio  acrescenta, troca ou tira uma trilha de audio alem da narracao
    enquadrar          como o bloco preenche a tela: modo, foco e ampliacao
    definir_velocidade fator de tempo dentro da janela, que nao muda a duracao do bloco
    corrigir_cor       brilho, contraste, saturacao e temperatura, acumulando sobre o que ja havia

    As tres ultimas nasceram em 18/11/2026 e sao do CONTEUDO do bloco, nao da posicao dele: andam com
    o take na reordenacao e sao APAGADAS na troca de take (ver os dois ramos).
    """
    doc = json.loads(json.dumps(doc))
    op = (operacao or {}).get("op")
    cs = E.trilha(doc, "v1")["clipes"]
    if op == "reordenar":
        de, para = int(operacao["de"]), int(operacao["para"])
        if not (0 <= de < len(cs) and 0 <= para < len(cs)):
            raise E.Recusado(u"posição fora da trilha: de %d para %d em %d clipes" % (de, para, len(cs)))
        # o conteudo anda, a grade do eixo fica: cada posicao mantem id, t, dur e janela de palavra.
        # Era aqui que o `insert(0, pop(k))` do hook levava a duracao junto, ate 08/11/2026.
        # o recorte, a velocidade e a cor viajam COM o take: o enquadramento que salva um take
        # horizontal e a cor que iguala aquele telefone pertencem ao material, nao a posicao
        conteudo = [(c["origem"], c["fonte_de"], _imagem_crua(c)) for c in cs]
        conteudo.insert(para, conteudo.pop(de))
        for c, (origem, fonte, img) in zip(cs, conteudo):
            c["origem"], c["fonte_de"] = origem, fonte
            _por_imagem(c, img)
    elif op == "trocar_take":
        c = E.clipe(doc, operacao["clipe"])
        c["origem"] = dict(operacao["origem"])
        c["fonte_de"] = round(float(operacao.get("fonte_de") or 0), 2)
        # o enquadramento e a cor foram escolhidos olhando OUTRO material: herda-los entregaria um
        # bloco com correcao de cor de um telefone que nao e o do take que esta ali agora
        _por_imagem(c, {})
        _cabe_no_take(c)
    elif op == "deslizar_janela":
        c = E.clipe(doc, operacao["clipe"])
        c["fonte_de"] = round(float(operacao["fonte_de"]), 2)
        _cabe_no_take(c)
    elif op == "definir_transicao":
        v1 = E.trilha(doc, "v1")
        par = [operacao["entre"][0], operacao["entre"][1]]
        v1["transicoes"] = [t for t in v1["transicoes"] if list(t["entre"]) != par]
        if (operacao.get("tipo") or "nenhuma") not in (None, "nenhuma", ""):
            v1["transicoes"].append({"entre": par, "tipo": operacao["tipo"],
                                     "sigma": operacao.get("sigma", E.SIGMA_TRANSICAO),
                                     "dur": round(float(operacao.get("dur") or E.DUR_TRANSICAO), 2)})
            ordem = [c["id"] for c in cs]
            v1["transicoes"].sort(key=lambda t: ordem.index(t["entre"][0]) if t["entre"][0] in ordem else 0)
    elif op == "definir_trilha_audio":
        # uma porta so para acrescentar, trocar e tirar, como o `definir_transicao`: a trilha e
        # substituida POR INTEIRO, e operacao sem `arquivo` e a remocao dela. Sem isso seriam tres
        # operacoes com tres regras de dependencia para a mesma coisa.
        tid = (operacao.get("trilha") or "").strip()
        if not tid:
            raise E.Recusado(u"a operação não diz qual é a trilha de áudio")
        atual = E.trilha(doc, tid)
        if atual is not None and (atual.get("papel") or "narracao") == "narracao":
            raise E.Recusado(u"a trilha %s é a narração, que é o eixo do criativo: ela não entra "
                             u"nem sai por aqui" % tid)
        if atual is not None and atual.get("tipo") != "audio":
            raise E.Recusado(u"a trilha %s não é de áudio" % tid)
        doc["trilhas"] = [t for t in (doc.get("trilhas") or []) if t.get("id") != tid]
        if operacao.get("arquivo"):
            doc["trilhas"].append(E.trilha_de_musica(tid, dict(
                (k, operacao.get(k)) for k in ("arquivo", "papel", "t", "fonte_de", "dur",
                                               "volume", "envelope", "abaixar"))))
    elif op == "estilo_legenda":
        E.trilha(doc, "l1")["estilo"].update(operacao.get("estilo") or {})
    elif op == "enquadrar":
        c = E.clipe(doc, operacao["clipe"])
        _definir(c, "enquadramento", E.normalizar_enquadramento(
            {"modo": operacao.get("modo") or "caber", "foco": operacao.get("foco"),
             "ampliacao": operacao.get("ampliacao")}))
    elif op == "definir_velocidade":
        c = E.clipe(doc, operacao["clipe"])
        _definir(c, "velocidade", E.normalizar_velocidade(operacao.get("velocidade")))
        _cabe_no_take(c)
    elif op == "corrigir_cor":
        # acumula sobre o que ja havia: igualar dois takes e mexer num ajuste por vez, olhando
        c = E.clipe(doc, operacao["clipe"])
        atual = dict(E.normalizar_cor(c.get("cor")) or E.COR_PADRAO)
        atual.update(operacao.get("cor") or {})
        _definir(c, "cor", E.normalizar_cor(atual))
    elif op in ("redimensionar", "esticar", "encurtar"):
        # A unica operacao do CapCut que nao existe aqui, e a razao cabe em uma linha.
        raise E.Recusado(u"a borda de um bloco é uma palavra, não um segundo: para mudar a duração é "
                         u"preciso um corte de programa, não arrastar a borda")
    else:
        raise E.Recusado(u"operação desconhecida: %s" % op)
    return _recalcular(doc)


# ---------- compilar ----------
def _base(cd, doc):
    u"""As duracoes contra as quais a conferencia compara: a foto original (edicao-v0.json) quando
    ela existe, senao o documento derivado agora dos arquivos do criativo.

    Comparar com a foto, e nao recalcular do eixo, e deliberado: a timeline de um criativo de
    setembro nao saiu do `timeline_calc` (ele nasceu em 08/11/2026) e os cortes dela nao caem
    exatamente no fim de uma palavra. Recalcular do eixo recusaria em bloco todo criativo antigo,
    que e justamente quem o editor existe para abrir.
    """
    v0 = C._json(os.path.join(cd, E.DOC_BASE))
    if v0 and E.trilha(v0, "v1"):
        return {c["id"]: float(c["dur"]) for c in E.trilha(v0, "v1")["clipes"]}
    return {c["id"]: float(c["dur"]) for c in E.trilha(E.derivar(cd), "v1")["clipes"]}


def _conferir(cd, doc, tr):
    u"""As mesmas conferencias do `conferir_timeline`, mais as que o documento torna possiveis."""
    cs = E.trilha(doc, "v1")["clipes"]
    if not cs:
        raise E.Recusado(u"a trilha de vídeo não tem nenhum clipe")
    n = len(TC._palavras(tr))
    # 1. o eixo: as janelas de palavra sao contiguas e cobrem a narracao inteira
    de_esperado = 0
    for c in cs:
        de, ate = int(c["palavra_de"]), int(c["palavra_ate"])
        if de != de_esperado or ate <= de:
            raise E.Recusado(u"clipe %s cobre as palavras %d a %d, e o clipe anterior parou na %d: as "
                             u"janelas de palavra têm de ser contíguas" % (c["id"], de, ate, de_esperado))
        de_esperado = ate
    if n and de_esperado != n:
        raise E.Recusado(u"os clipes cobrem %d das %d palavras da narração: sobra narração sem imagem"
                         % (de_esperado, n))
    # 2. duracao: so muda com corte de programa, porque a borda de um bloco e uma palavra
    base = _base(cd, doc)
    com_corte = set(x["clipe"] for x in (doc.get("cortes_de_programa") or []) if x.get("clipe"))
    for c in cs:
        antes = base.get(c["id"])
        if antes is not None and abs(float(c["dur"]) - antes) > E.TOL_DUR and c["id"] not in com_corte:
            raise E.Recusado(u"clipe %s tinha %.2f s e está com %.2f s sem um corte de programa "
                             u"correspondente: a borda de um bloco é uma palavra, não um segundo"
                             % (c["id"], antes, float(c["dur"])))
    # 3. a trilha de video e continua: nem lacuna nem sobreposicao
    t = 0.0
    for c in cs:
        d = float(c["t"]) - t
        if d > E.MEIO_QUADRO:
            raise E.Recusado(u"lacuna de %.3f s antes do clipe %s: a trilha de vídeo cobre a narração "
                             u"sem buraco" % (d, c["id"]))
        if d < -E.MEIO_QUADRO:
            raise E.Recusado(u"o clipe %s se sobrepõe ao anterior em %.3f s" % (c["id"], -d))
        t += float(c["dur"])
    # 4. a janela de cada clipe cabe dentro do take
    for c in cs:
        _cabe_no_take(c)
    # 5. repeticao de take: outra janela, sempre para a frente. Um take e uma demonstracao que anda
    #    (a caneta desce pela folha, a mao vira a pagina), e ler os pedacos fora de ordem desmonta o
    #    que a demonstracao mostra. Achado do operador em 08/10/2026, com seis takes repetidos.
    fim_por_take = {}
    for c in cs:
        p = ((c.get("origem") or {}).get("arquivo") or "").lower()
        ant = fim_por_take.get(p)
        if ant is not None and float(c["fonte_de"]) < ant - 0.01:
            raise E.Recusado(u"o clipe %s volta para trás em %s: começa em %.1f s e o pedaço anterior "
                             u"foi até %.1f s. Os pedaços do mesmo take entram em ordem."
                             % (c["id"], (c.get("origem") or {}).get("arquivo"), float(c["fonte_de"]), ant))
        # o fim e o CONSUMO, nao a duracao no programa: em 2x o pedaco anterior foi duas vezes
        # mais longe dentro do take do que durou na tela
        fim_por_take[p] = float(c["fonte_de"]) + E.consumo(c)
    # 6. cobertura em segundos, a ultima trava do conferir_timeline
    narr = TC.fim_da_narracao(tr)
    soma = round(sum(float(c["dur"]) for c in cs), 2)
    if narr and soma < round(narr, 2) - E.TOL_DUR:
        raise E.Recusado(u"os clipes somam %.1f s e a narração tem %.1f s" % (soma, narr))
    # 7. as trilhas de audio alem da narracao: o arquivo tem de existir ANTES de o render comecar.
    #    Musica que nao existe e um render que morre no passe final, depois de os 13 clipes estarem
    #    codificados, com uma mensagem do ffmpeg que nao diz qual trilha era.
    for item in E.musica_do_documento(doc):
        p = item["arquivo"]
        if not os.path.exists(p if os.path.isabs(p) else os.path.join(cd, p)):
            raise E.Recusado(u"a trilha de áudio aponta para um arquivo que não existe: %s"
                             % item["arquivo"])
        if item["abaixar"] and not TC._palavras(tr):
            raise E.Recusado(u"a trilha de áudio %s pede para abaixar sob a fala e a transcrição "
                             u"não tem palavras dizendo onde a fala está" % item["arquivo"])
    return cs


# Os tipos que NAO cruzam imagem: eles sao o desfoque do passe final, nao a emenda. A lista
# de verdade mora no renderizar.py (SEM_CRUZAR) e no timeline_calc.py (TIPOS), porque quem
# monta o comando do ffmpeg e o render; aqui so precisamos saber de que lado cada um cai.
SEM_CRUZAR = ("nenhuma", "corte", "blur")


def compilar(cd, doc, gravar=True):
    u"""O timeline.json de volta a partir do documento. Recusa documento que minta sobre o eixo.

    Os tres campos de imagem de cada bloco (enquadramento, velocidade, cor) descem para o segmento
    quando existem, e e por eles que o `renderizar.argumentos_segmento` monta outra cadeia de filtro.

    As trilhas de audio alem da narracao descem para a chave `musica`, e so quando existem.

    `fade_start`, `fade_duration` e `allow_repeats` do timeline.json que esta no disco sao
    preservados: os tres nao tem campo proprio no contrato, e `allow_repeats` em especial e o que
    diz ao guarda do renderizar.py que a repeticao de take foi contada por quem contou.
    """
    tr = C._json(os.path.join(cd, "transcricao.json"), {}) or {}
    cs = _conferir(cd, doc, tr)
    velha = C._json(os.path.join(cd, "timeline.json")) or {}
    segs = []
    for c in cs:
        o = c.get("origem") or {}
        s = {"path": o.get("arquivo"), "start": round(float(c["fonte_de"]), 2),
             "duration": round(float(c["dur"]), 2), "hdr": bool(o.get("hdr"))}
        # os tres campos de imagem entram SO quando existem: o timeline.json de um criativo que
        # ninguem enquadrou, acelerou nem corrigiu continua o de antes, chave por chave, e o render
        # continua montando a cadeia de filtro de sempre para ele
        for campo, valor in (("enquadramento", E.normalizar_enquadramento(c.get("enquadramento"))),
                             ("velocidade", E.normalizar_velocidade(c.get("velocidade"))),
                             ("cor", E.normalizar_cor(c.get("cor")))):
            if valor is not None:
                s[campo] = valor
        segs.append(s)
    # os transition_times saem das transicoes amarradas a par de clipes: a borda daquele par, AGORA
    bordas, acum = {}, 0.0
    for i, c in enumerate(cs[:-1]):
        acum += float(c["dur"])
        bordas[(c["id"], cs[i + 1]["id"])] = round(acum, 2)
    # A VOLTA da conversao: o documento guarda a transicao por par de ids, e o timeline.json
    # quer indice de segmento. E as duas familias se separam de novo aqui, porque elas acontecem
    # em momentos diferentes do render: o desfoque e estampado no passe final e vai em
    # `transition_times`; o que cruza imagem acontece na EMENDA e vai em `transicoes`.
    #
    # Deixar um dissolve cair em `transition_times` nao daria erro nenhum: o render faria corte
    # seco com um borrao por cima, que e exatamente o que o operador nao pediu.
    indice = dict((c["id"], i) for i, c in enumerate(cs))
    pontos, cruzam = [], []
    for tr in E.trilha(doc, "v1")["transicoes"]:
        par = tuple(tr.get("entre") or ())
        if par not in bordas:
            continue
        if (tr.get("tipo") or u"blur") in SEM_CRUZAR:
            pontos.append(bordas[par])
            continue
        cruzam.append({u"entre": [indice[par[0]], indice[par[1]]],
                       u"tipo": tr.get("tipo"),
                       u"dur": round(float(tr.get("dur") or 0.3), 2)})
    pontos = sorted(pontos)
    vistos = {}
    for s in segs:
        vistos[(s["path"] or "").lower()] = vistos.get((s["path"] or "").lower(), 0) + 1
    fade = (E.trilha(doc, "v1").get("saida") or {}).get("fade_out") or {}
    tem_fade = fade.get("em") is not None
    tl = {"transition_times": pontos,
          "fade_start": round(float(fade["em"]), 2) if tem_fade else velha.get("fade_start"),
          "fade_duration": round(float(fade.get("dur") or 0.4), 2) if tem_fade else velha.get("fade_duration"),
          "allow_repeats": bool(velha.get("allow_repeats")) or any(v > 1 for v in vistos.values()),
          "segments": segs}
    # a chave `musica` entra SO quando ha trilha de audio alem da narracao: o timeline.json de
    # um criativo sem musica continua o de antes, chave por chave, e o `conferir_musica` do
    # render nao acha nada para conferir
    # a chave `transicoes` entra SO quando alguem marcou uma que cruza imagem: o timeline.json
    # de todo criativo que nunca marcou nada continua chave por chave o de antes, e e isso
    # que faz a ida e volta deles continuar sem perda
    if cruzam:
        tl["transicoes"] = cruzam
    musicas = E.musica_do_documento(doc)
    if musicas:
        tl["musica"] = musicas
    if gravar:
        C._salvar(os.path.join(cd, "timeline.json"), tl)
    return tl
