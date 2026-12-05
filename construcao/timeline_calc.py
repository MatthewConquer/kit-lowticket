# -*- coding: utf-8 -*-
u"""A aritmética da timeline: o agente diz qual take sustenta qual frase, o código faz as contas.

O agente grava casamento.json, uma entrada por trecho, na ordem em que entram:

    [{"ate_palavra": 12, "path": "IMG_5671.MOV", "start": 0.4, "secao": true}, ...]

  ate_palavra   até qual palavra da narração aquele take fica no ar. A contagem corre por TODAS as
                palavras de transcricao.json, na ordem, começando em 1
  path          o take, relativo a Criativos/takes, igual ao takes.json
  start         onde o trecho começa DENTRO do take
  secao         opcional; marca o trecho que abre uma seção nova da narrativa, e sem mais nada
                vale como `transicao: "blur"`, que é o desfoque curto de sempre
  transicao     opcional; o tipo da transição que entra na junta ANTES deste trecho. "corte" ou
                "nenhuma" para corte seco, "blur" para o desfoque de sempre, e os treze do
                `xfade` (dissolve, fade, fadeblack, wipeup, wipeleft, smoothup, circleopen...)
                para a transição que de fato CRUZA as duas imagens. Ver TIPOS.
  transicao_dur opcional; a duração dela em segundos (0,20 no blur, 0,30 nas outras)

Daqui sai o timeline.json inteiro: a duração de cada trecho pelos tempos das palavras, a cobertura da
narração com 0,3 s de folga, os limites dentro do take, a repetição só para a frente, o hdr pelo
inventário e o fade no fim da narração.

Por que o código e não o agente: duração, cobertura e limite são conta, e conta ele erra. O
`conferir_timeline` só reprovava depois, e o passo voltava para ele refazer, com o material todo
carregado de novo. O julgamento que é dele, qual take sustenta qual frase, fica inteiro no
casamento.json e na timeline.md.

A transcrição é sempre a do áudio FINAL. Quando a narração é acelerada, o passo `limpar` transcreve o
acelerado de novo, e são esses tempos que chegam aqui, que é o que faz os cortes baterem com a fala.
"""
FOLGA = 0.3     # a soma dos trechos passa do fim da narração por esta margem
FADE = 0.4      # o fade de saída começa FADE antes do fim da narração
SOBRA = 0.05    # tolerância de arredondamento ao conferir o fim do take

# As transições que existem. A LISTA DE VERDADE é o `renderizar.XFADE` mais o `renderizar.
# SEM_CRUZAR`, porque quem monta o comando do ffmpeg é ele; este módulo não importa o renderizar
# para continuar sendo pura aritmética, sem depender do repositório das skills estar por perto.
# Duas listas que divergissem deixariam o cálculo aceitar um tipo que o render recusa, e por isso
# a suíte compara as duas (tests/test_transicoes.py, TestTipos).
TIPOS = ("nenhuma", "corte", "blur",
         "circleclose", "circleopen", "dissolve", "fade", "fadeblack", "fadewhite", "radial",
         "smoothdown", "smoothup", "wipedown", "wipeleft", "wiperight", "wipeup")
SEM_TRANSICAO = ("nenhuma", "corte")
DUR_BLUR = 0.20       # o mesmo número do `construcao.edicao.DUR_TRANSICAO`: gblur em ±0,10 s
DUR_CRUZAMENTO = 0.30  # o padrão de quem CRUZA imagem; abaixo de 0,2 s não se percebe, acima de
                       # 0,5 s o anunciante vê o efeito em vez de ver o produto


def _palavras(transcricao):
    return [w for s in (transcricao or {}).get(u"segments") or [] for w in (s.get(u"words") or [])]


def fim_da_narracao(transcricao):
    u"""Onde a narração acaba: a última palavra, ou a duração declarada, o que for maior."""
    def _f(v):
        try:
            return float(v)
        except (TypeError, ValueError):
            return 0.0
    ws = _palavras(transcricao)
    return max(_f((transcricao or {}).get(u"duration")), _f(ws[-1].get(u"end")) if ws else 0.0)


def _entradas(casamento):
    if isinstance(casamento, dict):
        return casamento.get(u"segments") or casamento.get(u"trechos") or []
    return casamento or []


def montar(casamento, transcricao, takes):
    u"""Devolve (timeline, erros). Com qualquer erro, timeline vem None: meia timeline no disco é pior
    que nenhuma, porque o render aceita e o QA só reclama no fim."""
    entradas = _entradas(casamento)
    palavras = _palavras(transcricao)
    erros = []
    if not entradas:
        erros.append(u"o casamento.json não tem trechos")
    if not palavras:
        erros.append(u"a transcrição não tem palavras, não há de onde tirar os tempos")
    if erros:
        return None, erros

    inv = {t.get(u"path"): t for t in (takes or [])}
    n = len(palavras)

    # 1. os cortes, pela narração
    cortes = [0.0]
    anterior = 0
    for i, e in enumerate(entradas, 1):
        try:
            ate = int(e[u"ate_palavra"])
        except (KeyError, TypeError, ValueError):
            erros.append(u"trecho %d: falta ate_palavra (até qual palavra da narração o take fica)" % i)
            return None, erros
        if ate < 1 or ate > n:
            erros.append(u"trecho %d: ate_palavra %d, e a narração tem %d palavras" % (i, ate, n))
            return None, erros
        if ate <= anterior:
            erros.append(u"trecho %d: ate_palavra %d não passa do trecho anterior (%d). Os trechos "
                         u"entram em ordem e cada um cobre palavras novas." % (i, ate, anterior))
            return None, erros
        try:
            cortes.append(float(palavras[ate - 1][u"end"]))
        except (KeyError, TypeError, ValueError):
            erros.append(u"trecho %d: a palavra %d da narração não tem tempo de fim na transcrição, "
                         u"então não há de onde tirar o corte" % (i, ate))
            return None, erros
        anterior = ate
    if anterior != n:
        erros.append(u"o último trecho vai até a palavra %d e a narração tem %d: sobra narração sem "
                     u"imagem" % (anterior, n))
        return None, erros
    # o último corte estica até cobrir a narração com folga
    cortes[-1] = fim_da_narracao(transcricao) + FOLGA

    # 2. os trechos, com o que vem do inventário
    segs = []
    for i, e in enumerate(entradas, 1):
        path = e.get(u"path")
        t = inv.get(path)
        if not t:
            erros.append(u"trecho %d: o take %s não está no inventário" % (i, path))
            continue
        try:
            start = round(float(e[u"start"]), 2)
        except (KeyError, TypeError, ValueError):
            erros.append(u"trecho %d: falta start (onde o trecho começa dentro do take)" % i)
            continue
        dur = round(cortes[i] - cortes[i - 1], 2)
        if start < 0:
            erros.append(u"trecho %d: start %.2f é negativo" % (i, start))
            continue
        if dur <= 0:
            erros.append(u"trecho %d: duração %.2f s" % (i, dur))
            continue
        tot = float(t.get(u"duracao") or 0)
        if tot and start + dur > tot + SOBRA:
            erros.append(u"trecho %d: %s tem %.1f s e o trecho pede de %.1f s a %.1f s"
                         % (i, path, tot, start, start + dur))
            continue
        segs.append({u"path": path, u"start": start, u"duration": dur, u"hdr": bool(t.get(u"hdr"))})

    if erros:
        return None, erros

    # 3. as transições, uma por junta, amarradas ao PAR de blocos
    #
    # O `xfade` que CRUZA imagem come a duração dele de cada lado, e o material a mais sai do RABO
    # do bloco anterior (ver `renderizar.segs_efetivos`, que é quem compensa). Aqui só se confere se
    # esse rabo cabe no take: sem isso o ffmpeg entrega um clipe CURTO sem erro nenhum, o offset do
    # xfade da junta seguinte sai do lugar e ninguém descobre por que o vídeo encurtou.
    #
    # A duração dos blocos NÃO muda: ela é o eixo do áudio, de onde saem a legenda e a cobertura da
    # narração. A compensação é do render, não da timeline.
    transicoes, pontos, extra = [], [], [0.0] * len(segs)
    for i, e in enumerate(entradas, 1):
        if i == 1:
            continue       # a primeira junta de todas é o começo do vídeo, e não uma junta
        tipo = e.get(u"transicao") or (u"blur" if e.get(u"secao") else u"nenhuma")
        if tipo in SEM_TRANSICAO:
            continue
        if tipo not in TIPOS:
            erros.append(u"trecho %d: transição %s desconhecida; as que existem: %s"
                         % (i, tipo, u", ".join(TIPOS)))
            continue
        dur = round(float(e.get(u"transicao_dur")
                          or (DUR_BLUR if tipo == u"blur" else DUR_CRUZAMENTO)), 2)
        if dur <= 0:
            erros.append(u"trecho %d: transição %s com duração %.2f s" % (i, tipo, dur))
            continue
        transicoes.append({u"entre": [i - 1, i], u"tipo": tipo, u"dur": dur})
        if tipo == u"blur":
            pontos.append(round(cortes[i - 1], 2))
            continue
        viz = min(segs[i - 2][u"duration"], segs[i - 1][u"duration"])
        if dur >= viz:
            erros.append(u"trecho %d: transição de %.2f s e o bloco vizinho mais curto tem %.2f s: "
                         u"o cruzamento comeria o bloco inteiro" % (i, dur, viz))
            continue
        extra[i - 2] += dur
    for i, s in enumerate(segs):
        if not extra[i]:
            continue
        tot = float((inv.get(s[u"path"]) or {}).get(u"duracao") or 0)
        if tot and s[u"start"] + s[u"duration"] + extra[i] > tot + SOBRA:
            erros.append(u"trecho %d: a transição depois dele pede %.2f s a mais no fim do bloco, e "
                         u"%s tem %.1f s para um trecho que iria de %.1f s a %.1f s"
                         % (i + 1, extra[i], s[u"path"], tot, s[u"start"],
                            s[u"start"] + s[u"duration"] + extra[i]))
    if erros:
        return None, erros

    # 4. repetição de take: outra janela, sempre para a frente. A janela acaba no fim EFETIVO do
    # bloco, com o rabo que a transição come: é esse material que o render lê do take.
    janelas = {}
    for i, s in enumerate(segs, 1):
        p = (s[u"path"] or u"").lower()
        fim_anterior = janelas.get(p)
        if fim_anterior is not None and s[u"start"] < fim_anterior - 0.01:
            erros.append(u"trecho %d volta para trás em %s: começa em %.1f s e o pedaço anterior foi "
                         u"até %.1f s. Um take é uma demonstração que anda, e os pedaços dele entram "
                         u"em ordem." % (i, s[u"path"], s[u"start"], fim_anterior))
        janelas[p] = s[u"start"] + s[u"duration"] + extra[i - 1]
    if erros:
        return None, erros

    vistos = {}
    for s in segs:
        vistos[s[u"path"].lower()] = vistos.get(s[u"path"].lower(), 0) + 1

    fim = fim_da_narracao(transcricao)
    # `transition_times` fica sendo SÓ o desfoque, que é do passe final; quem cruza imagem vive em
    # `transicoes` e acontece na emenda. Criativo que ninguém marcou sai com as duas listas vazias
    # e o render dele é o de sempre, `concat -c copy` e nenhum gblur. A chave `transicoes` entra
    # SEMPRE, mesmo vazia: o render e o `conferir_timeline` leem com `.get`, e uma chave que às
    # vezes existe é pior de ler do que uma que sempre existe.
    return {u"transition_times": sorted(pontos),
            u"transicoes": transicoes,
            u"fade_start": round(fim - FADE, 2),
            u"fade_duration": FADE,
            u"allow_repeats": any(v > 1 for v in vistos.values()),
            u"segments": segs}, []
