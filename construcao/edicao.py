# -*- coding: utf-8 -*-
u"""O documento de edicao de um criativo: deriva dos arquivos que ja existem e versiona.

    derivar(cd)             monta o documento a partir de timeline.json, transcricao.json, meta.json
                            e do inventario dos takes. Nao escreve nada, nao migra nada: um criativo
                            de setembro abre igual a um de hoje.
    salvar(cd, doc)         grava a foto inteira em edicao-vK.json e indexa no meta.json.
    aplicar / compilar      moram no `edicao_operar`, que e quem muda o documento e quem devolve o
                            timeline.json ao motor. Ficam reexportados aqui para a interface ter um
                            modulo so na frente.
    historico / desfazer /  moram no `edicao_historico`: o registro das operacoes que levaram de uma
    refazer                 versao a seguinte e o desfazer de UMA delas sem perder as outras. Tambem
                            reexportados.

O FATO QUE GOVERNA O DESENHO: o eixo do tempo e o audio da narracao, e ele e indivisivel. O
`timeline_calc` tira a duracao de cada trecho de onde a ultima palavra dele termina
(`cortes[i] = palavras[ate_palavra-1]["end"]`), e o `legendas.ass` sai da mesma fonte. Video e
legenda compartilham um eixo so, e o eixo e a fala. Por isso cada clipe traz `palavra_de` e
`palavra_ate`: a fronteira de um bloco e uma PALAVRA, nao um segundo. Esticar ou encurtar um bloco
arrastando a borda e recusado, porque a imagem passaria a mentir sobre o que a voz esta dizendo.

A licao de 08/11/2026, escrita no `criativo_passo.py`: ate aquela data o bloco do hook fazia
`insert(0, pop(k))` e movia o trecho COM A DURACAO JUNTO, entao os trechos 1 ate k passavam a cobrir
outras palavras e o corte caia no lugar certo com a imagem errada. Hoje ele troca so `path` e
`start`. Reordenar aqui e a mesma coisa: trocar CONTEUDO entre posicoes, preservando as duracoes.

O que NAO entra: `hook_fim` e `total` do _composicao.json. Os dois sao recalculados a cada render, e
no criativo de referencia o `total` dizia 76,17 s contra os 74,32 s que a timeline soma, 1,85 s
fora. O documento recalcula os dois do eixo em vez de copiar numero velho.

O legendas.ass tambem nao entra na montagem: e lido so para conferir. Se o que sai do eixo diverge
do que esta no disco, o documento nasce com a marca `derivado_de.legenda_divergente`, para a
interface abrir a trilha em modo leitura em vez de apagar em silencio um .ass ajustado a mao.
"""
from __future__ import unicode_literals
import hashlib
import json
import os
import re
import time

from construcao import criativos as C
from construcao import timeline_calc as TC

VERSAO_FORMATO = 1
# Meio quadro a 60 fps: a tolerancia para casar um ponto de transicao com a borda de um clipe. Os
# pontos vem arredondados em 2 casas, e os takes da oferta examinada sao de 60 fps.
MEIO_QUADRO = 1.0 / 60.0
FOLGA = TC.FOLGA          # a soma dos trechos passa do fim da narracao por esta margem
SOBRA = TC.SOBRA          # tolerancia de arredondamento ao conferir o fim do take
TOL_DUR = 0.011           # um centesimo: e a casa em que a timeline grava duracao
# A tela e o tratamento de audio sao os do renderizar.py, nao escolha deste modulo: cada segmento
# vira 1080x1920 a 30 fps, o tpad de 2 s clona o ultimo quadro e o audio passa por
# highpass=75,lowpass=15500,volume=1.08,alimiter=limit=0.90.
TELA = {"largura": 1080, "altura": 1920, "fps": 30}
TPAD = 2.0
TRATAMENTO = {"highpass": 75, "lowpass": 15500, "volume": 1.08, "limiter": 0.90}
# gblur=sigma=10 ligado em between(t, ponto-0.10, ponto+0.10): sigma 10 e 0,20 s de janela.
SIGMA_TRANSICAO = 10
DUR_TRANSICAO = 0.20
HOOK_PADRAO = 4.0

DOC_ATUAL = "edicao.json"
DOC_BASE = "edicao-v0.json"


class Recusado(Exception):
    u"""O documento mente sobre o eixo. Nada foi gravado, e a mensagem diz o que esta errado."""


class DependeDeOutra(Recusado):
    u"""Desfazer (ou refazer) deixaria uma operacao sem o chao em que ela foi feita. A mensagem diz
    qual operacao depende de qual."""


# ---------- leitura dos arquivos do criativo ----------
def _inventario(cd):
    return os.path.join(os.path.dirname(cd), "takes", "_inventario")


def _takes(cd):
    u"""{path: dict} do takes.json. Lido direto do inventario, nao pelo C.takes: `derivar` tem de
    funcionar sem a pasta de takes montada (criativo arquivado, criativo aberto de outra maquina)."""
    inv = C._json(os.path.join(_inventario(cd), "takes.json")) or {}
    return {t.get("path"): t for t in (inv.get("takes") or []) if t.get("path")}


def _leitura(cd):
    u"""{arquivo: (texto, problema)} do leitura.json, que o passo ler-takes escreve.

    Em 18/11 uma troca de take escolheu justamente um take que o sistema havia descartado por ter
    legenda queimada em portugues, e o criativo saiu com duas legendas empilhadas, ilegivel, sem
    nenhum aviso. Take que ainda nao foi lido nao aparece aqui, e isso nao pode quebrar nada: os
    campos ficam vazios.
    """
    d = C._json(os.path.join(_inventario(cd), "leitura.json")) or {}
    out = {}
    for t in (d.get("takes") or []):
        if t.get("arquivo"):
            out[t["arquivo"]] = (t.get("texto") or "", (t.get("problema") or "").strip() or None)
    return out


def _mod_legendas(_cache=[]):
    u"""O proprio gerar_legendas.py da skill, carregado por caminho.

    A regra de bloco (1 a 5 palavras, ate 1,9 s, quebra em pontuacao e em pausa maior que 0,25 s) e
    o alinhamento com a grafia da copy moram la. Reimplementar aqui seria duas verdades sobre o
    mesmo eixo: a legenda desenhada no editor divergiria da legenda renderizada na primeira vez que
    alguem ajustasse uma constante. Sem a skill instalada, a trilha de legenda vem sem blocos e o
    documento diz por que, em vez de inventar blocos com outra regra.
    """
    if _cache:
        return _cache[0]
    mod = None
    try:
        import importlib.util
        p = os.path.join(C.SCRIPTS, "gerar_legendas.py")
        spec = importlib.util.spec_from_file_location("_gerar_legendas_do_editor", p)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except Exception:
        mod = None
    _cache.append(mod)
    return mod


# ---------- o eixo: janelas de palavra e assinatura ----------
def _janelas(segs, palavras, casamento):
    u"""[(palavra_de, palavra_ate)] por clipe, meio aberto e em base 0: o clipe cobre as palavras de
    `palavra_de` ate `palavra_ate - 1`.

    Com casamento.json, a janela vem de `ate_palavra`, que e o julgamento do agente e a fonte da
    verdade. Sem ele (o criativo de referencia, de setembro, nao tem casamento.json: o arquivo
    nasceu com o timeline_calc em 08/11/2026), a janela sai do cruzamento das duracoes acumuladas
    com os tempos das palavras: `ate` e quantas palavras terminaram ate o corte. E a inversa exata
    da conta que gerou o corte.
    """
    n = len(palavras)
    entradas = TC._entradas(casamento) if casamento else []
    if len(entradas) == len(segs) and all(e.get("ate_palavra") for e in entradas):
        out, de = [], 0
        for e in entradas:
            ate = max(de + 1, min(n, int(e["ate_palavra"])))
            out.append((de, ate))
            de = ate
        return out
    out, de, cum = [], 0, 0.0
    for i, s in enumerate(segs):
        cum += float(s.get("duration") or 0)
        if i == len(segs) - 1:
            ate = n                       # a cobertura e total: o ultimo clipe fecha na ultima palavra
        else:
            ate = len([w for w in palavras if float(w.get("end") or 0) <= cum + SOBRA])
            # cada clipe que falta precisa de pelo menos uma palavra, e este de pelo menos uma
            ate = max(de + 1, min(n - (len(segs) - 1 - i), ate))
        out.append((de, ate))
        de = ate
    return out


# ---------- os tres poderes de imagem por bloco ----------
# Enquadramento, velocidade e cor sao OPCIONAIS e AUSENTES por padrao, e e isso que deixa um
# criativo que nunca foi editado abrir, compilar e renderizar exatamente como ontem: o render so
# monta cadeia diferente quando o campo esta no bloco, e a assinatura so cresce quando ele esta.
#
# A FORMA DO ENQUADRAMENTO: {"modo": "caber"|"encher", "foco": [x, y], "ampliacao": z}. Escolhi
# modo + foco + ampliacao, e nao um retangulo de recorte em pixels, por tres razoes.
#   1. O operador decide "enche a tela" e "o que importa esta no terco de cima". Retangulo em pixels
#      obrigaria a interface a saber o tamanho de cada take e a recontar tudo a cada troca de take.
#   2. Foco relativo (0 a 1 em cada eixo) sobrevive a troca de take: 0,25 continua querendo dizer
#      "um quarto a partir da esquerda" num take de outro tamanho. Pixel nao sobrevive.
#   3. `caber` com foco no centro e ampliacao 1 E o comportamento de hoje, exatamente. Isso torna o
#      neutro indistinguivel do AUSENTE (`normalizar_enquadramento` devolve None nesse caso), e sem
#      essa propriedade abrir o enquadramento na tela e nao mexer em nada ja mudaria a assinatura de
#      todos os blocos e recodificaria o criativo inteiro.
# O caso real: no criativo examinado o bloco 10 usa o IMG_3942.MOV, filmado na horizontal (1920x1080)
# num programa vertical. Com `caber` ele entra com tarja preta em cima e embaixo; com `encher` o
# operador recorta e enche a tela, e com o foco escolhe qual pedaco do horizontal fica.
#
# A VELOCIDADE e um numero so, o fator de tempo DENTRO da janela. A duracao do bloco no programa nao
# muda, porque a borda de um bloco e uma palavra: em 0,5x o bloco mostra METADE do material esticado
# nos mesmos segundos. Por isso ela nao mexe em `dur` e mexe em quanto TAKE o bloco come (`consumo`),
# e e por isso que velocidade que pede mais material do que o take tem e recusada: o ffmpeg
# entregaria um clipe curto sem erro nenhum e o eixo da narracao furaria em silencio.
#
# A COR sao os quatro ajustes que igualam dois takes de telefones diferentes: brilho, contraste e
# saturacao, que cabem num `eq` so, e temperatura em kelvin. O filtro de temperatura do ffmpeg
# 6.1.1 desta maquina chama `colortemperature` (conferido com `ffmpeg -filters`); `colortemp`, o
# nome que a documentacao de versoes novas usa, NAO existe aqui.
MODOS_ENQUADRAMENTO = ("caber", "encher")
ENQ_PADRAO = {"modo": "caber", "foco": [0.5, 0.5], "ampliacao": 1.0}
COR_PADRAO = {"brilho": 0.0, "contraste": 1.0, "saturacao": 1.0, "temperatura": 6500}
COR_FAIXA = {"brilho": (-1.0, 1.0), "contraste": (0.0, 3.0), "saturacao": (0.0, 3.0),
             "temperatura": (1000, 40000)}
AMPLIACAO_MAX = 4.0
VELOCIDADE_FAIXA = (0.1, 10.0)
CAMPOS_IMAGEM = ("enquadramento", "velocidade", "cor")


def _fmt(v):
    return ("%.3f" % float(v)).rstrip("0").rstrip(".")


def _num(v, onde):
    try:
        return float(v)
    except (TypeError, ValueError):
        raise Recusado(u"%s não é um número: %r" % (onde, v))


def normalizar_enquadramento(enq):
    u"""O enquadramento em forma canonica, ou None quando ele e o de hoje. Recusa o que nao serve."""
    if not enq:
        return None
    modo = (enq.get("modo") or "caber").strip()
    if modo not in MODOS_ENQUADRAMENTO:
        raise Recusado(u"enquadramento desconhecido: %s (os modos são %s)"
                       % (modo, u" e ".join(MODOS_ENQUADRAMENTO)))
    foco = list(enq.get("foco") or ENQ_PADRAO["foco"])
    if len(foco) != 2:
        raise Recusado(u"o foco do enquadramento é um par [x, y], e veio %r" % (enq.get("foco"),))
    fx, fy = [round(_num(x, u"o foco do enquadramento"), 3) for x in foco]
    for f in (fx, fy):
        if not 0.0 <= f <= 1.0:
            raise Recusado(u"o foco do enquadramento vai de 0 a 1 em cada eixo, e veio %s" % _fmt(f))
    z = enq.get("ampliacao")
    z = round(_num(1.0 if z is None else z, u"a ampliação do enquadramento"), 3)
    if not 1.0 <= z <= AMPLIACAO_MAX:
        raise Recusado(u"a ampliação vai de 1 a %s, e veio %s: diminuir a imagem é `caber`, não "
                       u"ampliação menor que 1" % (_fmt(AMPLIACAO_MAX), _fmt(z)))
    out = {"modo": modo, "foco": [fx, fy], "ampliacao": z}
    return None if out == ENQ_PADRAO else out


def normalizar_velocidade(v):
    u"""A velocidade em forma canonica, ou None quando ela e 1 (o de hoje)."""
    if v is None:
        return None
    v = round(_num(v, u"a velocidade"), 3)
    lo, hi = VELOCIDADE_FAIXA
    if not lo <= v <= hi:
        raise Recusado(u"a velocidade vai de %sx a %sx, e veio %sx" % (_fmt(lo), _fmt(hi), _fmt(v)))
    return None if abs(v - 1.0) < 1e-9 else v


def normalizar_cor(cor):
    u"""A cor em forma canonica (os quatro ajustes sempre), ou None quando ela e neutra."""
    if not cor:
        return None
    for k in cor:
        if k not in COR_PADRAO:
            raise Recusado(u"ajuste de cor desconhecido: %s (os ajustes são %s)"
                           % (k, u", ".join(sorted(COR_PADRAO))))
    out = dict(COR_PADRAO)
    for k, (lo, hi) in sorted(COR_FAIXA.items()):
        if cor.get(k) is None:
            continue
        v = _num(cor[k], u"a %s" % k)
        if not lo <= v <= hi:
            raise Recusado(u"a %s vai de %s a %s, e veio %s" % (k, _fmt(lo), _fmt(hi), _fmt(v)))
        out[k] = int(round(v)) if k == "temperatura" else round(v, 3)
    return None if out == COR_PADRAO else out


def _imagem(enq, vel, cor):
    enq, vel, cor = normalizar_enquadramento(enq), normalizar_velocidade(vel), normalizar_cor(cor)
    if enq is None and vel is None and cor is None:
        return None
    return {"enquadramento": enq, "velocidade": vel, "cor": cor}


def imagem_do_clipe(c):
    u"""Os tres campos de imagem de um clipe do documento, normalizados, ou None quando nao ha nenhum."""
    return _imagem(c.get("enquadramento"), c.get("velocidade"), c.get("cor"))


def imagem_do_segmento(seg):
    u"""O mesmo, a partir de um segmento do timeline.json.

    Existe para quem assina fora do documento (o `renderizar.assinatura_do_segmento` e o
    `proxies.assinatura_do_clipe`) nao ter de saber a forma dos tres campos: passa isto como quinto
    argumento da `assinatura` e as tres pontas chegam ao mesmo sha1."""
    return _imagem(seg.get("enquadramento"), seg.get("velocidade"), seg.get("cor"))


def consumo(c):
    u"""Quantos segundos de TAKE o bloco come: `dur` vezes a velocidade.

    Em 0,5x come metade, em 2x o dobro, e e esta conta, e nao `dur`, que tem de caber dentro do take.
    """
    return float(c.get("dur") or 0) * (normalizar_velocidade(c.get("velocidade")) or 1.0)


def _texto_imagem(img):
    u"""O texto que a imagem acrescenta ao sha1 da assinatura, VAZIO quando nao ha imagem.

    Vazio e a peca que faz a assinatura de um bloco sem os tres campos ser byte a byte a de antes
    desta mudanca: todo criativo que a carteira ja tem foi gravado sem esses campos, e nenhum pode
    perder o cache nem os proxies por causa de um campo que ele nao tem."""
    img = _imagem((img or {}).get("enquadramento"), (img or {}).get("velocidade"),
                  (img or {}).get("cor")) if img else None
    if not img:
        return u""
    e, v, c = img["enquadramento"], img["velocidade"], img["cor"]
    partes = []
    if e:
        partes.append(u"enq:%s:%.3f:%.3f:%.3f" % (e["modo"], e["foco"][0], e["foco"][1], e["ampliacao"]))
    if v is not None:
        partes.append(u"vel:%.3f" % v)
    if c:
        partes.append(u"cor:%.3f:%.3f:%.3f:%d"
                      % (c["brilho"], c["contraste"], c["saturacao"], c["temperatura"]))
    return u"|" + u"|".join(partes)


def assinatura(arquivo, fonte_de, dur, hdr, imagem=None):
    u"""sha1 de (arquivo, fonte_de, dur, hdr) mais os tres campos de imagem: o que gerou o bloco.

    E o que permite o render incremental reaproveitar o clipe guardado em _render/_cache, entao tem
    de ser deterministica entre processos e entre maquinas: texto com casas fixas, utf-8, sha1. Nada
    de hash() nem de id(), que mudam a cada processo.

    `imagem` ({"enquadramento", "velocidade", "cor"}, ou None) entrou em 18/11/2026 junto com os tres
    poderes de imagem por bloco, e ELA TINHA DE ENTRAR: sem ela o cache serve um clipe antigo para um
    bloco cuja cor mudou e o editor mostra um proxy que nao corresponde ao que o render vai produzir,
    que e pior do que nao ter cache. A `renderizar.VERSAO_CACHE` subiu junto, porque toda assinatura
    guardada antes desta mudanca foi calculada por outra conta.

    O quinto argumento e OPCIONAL e o padrao e exatamente o hash de antes (ver `_texto_imagem`), para
    quem assina com quatro argumentos continuar certo enquanto nao passar o quinto. Quem assina fora
    do documento monta esse argumento com `imagem_do_segmento`.
    """
    bruto = u"%s|%.3f|%.3f|%d%s" % (arquivo or "", float(fonte_de or 0), float(dur or 0),
                                    1 if hdr else 0, _texto_imagem(imagem))
    return hashlib.sha1(bruto.encode("utf-8")).hexdigest()


def _assinar(clipe):
    o = clipe.get("origem") or {}
    clipe["assinatura"] = assinatura(o.get("arquivo"), clipe.get("fonte_de"), clipe.get("dur"),
                                     o.get("hdr"), imagem_do_clipe(clipe))
    return clipe


# ---------- as trilhas ----------
def _transicoes(clipes, pontos):
    u"""Cada ponto de transition_times vira uma transicao amarrada a um PAR de clipes.

    `entre` e par de clipes e nunca timestamp porque timestamp nao sobrevive a reordenacao. Ponto
    que nao casa com nenhuma borda, dentro de meio quadro, vai para `marcadores`: descartar em
    silencio um ponto que o operador escolheu e perder trabalho dele sem avisar.
    """
    bordas, acum = {}, 0.0
    for i, c in enumerate(clipes[:-1]):
        acum += float(c["dur"])
        bordas[round(acum, 3)] = [c["id"], clipes[i + 1]["id"]]
    transicoes, marcadores = [], []
    for p in sorted(float(x) for x in pontos):
        par = None
        for b, ids in bordas.items():
            if abs(b - p) <= MEIO_QUADRO:
                par = ids
                break
        if par:
            transicoes.append({"entre": par, "tipo": "blur", "sigma": SIGMA_TRANSICAO, "dur": DUR_TRANSICAO})
        else:
            marcadores.append({"t": round(p, 2), "tipo": "transicao_solta",
                               "porque": u"ponto de transição que não casa com a borda de nenhum clipe"})
    return transicoes, marcadores


def _transicoes_que_cruzam(clipes, itens):
    u"""As transicoes que CRUZAM imagem, do timeline.json para o documento.

    Aqui mora a conversao que, esquecida, faz o editor mentir: no timeline.json a transicao e
    um par de INDICES DE SEGMENTO, porque e o que o render enumera; no documento ela e um par
    de IDS DE CLIPE, porque id sobrevive a reordenacao e indice nao.

    Medido em 18/11/2026: ate este conserto, `derivar` lia so `transition_times` e criava toda
    transicao como `blur`. Um criativo com dissolve abria no editor dizendo desfoque, e salvar
    de volta trocava o dissolve por desfoque sem avisar ninguem.
    """
    fora, saida = [], []
    for it in itens or []:
        par = it.get(u"entre") or []
        if len(par) != 2:
            continue
        try:
            a, b = int(par[0]), int(par[1])
        except (TypeError, ValueError):
            continue
        if not (0 <= a < len(clipes) and 0 <= b < len(clipes)):
            fora.append({"t": None, "tipo": u"transicao_solta",
                         "porque": u"transição entre segmentos %r que não existem" % (par,)})
            continue
        saida.append({"entre": [clipes[a]["id"], clipes[b]["id"]],
                      "tipo": it.get(u"tipo") or u"dissolve",
                      "dur": round(float(it.get(u"dur") or 0.3), 2)})
    return saida, fora


def _trilha_video(cd, tl, palavras):
    takes, leitura = _takes(cd), _leitura(cd)
    segs = tl.get("segments") or []
    janelas = _janelas(segs, palavras, C._json(os.path.join(cd, "casamento.json")))
    clipes, t = [], 0.0
    for i, s in enumerate(segs):
        inv = takes.get(s.get("path")) or {}
        lido, problema = leitura.get(s.get("path"), ("", None))
        de, ate = janelas[i]
        dur = round(float(s.get("duration") or 0), 2)
        c = {"id": "c%02d" % (i + 1), "t": round(t, 2), "dur": dur, "palavra_de": de, "palavra_ate": ate,
             "origem": {"tipo": "take", "arquivo": s.get("path"), "dur_fonte": float(inv.get("duracao") or 0),
                        "largura": int(inv.get("largura") or 0), "altura": int(inv.get("altura") or 0),
                        "hdr": bool(s.get("hdr") or inv.get("hdr")), "leitura": lido, "descartado": problema},
             "fonte_de": round(float(s.get("start") or 0), 2),
             "proxy": "_proxy/clip_%02d.mp4" % (i + 1)}
        # os tres poderes de imagem entram SO quando o segmento os tem: clipe de criativo nao editado
        # nasce sem os tres campos, como nasceu ontem (ver o bloco de comentario de `ENQ_PADRAO`)
        for campo, valor in (("enquadramento", normalizar_enquadramento(s.get("enquadramento"))),
                             ("velocidade", normalizar_velocidade(s.get("velocidade"))),
                             ("cor", normalizar_cor(s.get("cor")))):
            if valor is not None:
                c[campo] = valor
        clipes.append(_assinar(c))
        t += dur
    transicoes, marcadores = _transicoes(clipes, tl.get("transition_times") or [])
    # `transition_times` e a lista do DESFOQUE, que o passe final estampa; quem cruza imagem
    # vive em `transicoes` e acontece na emenda. As duas entram no documento como uma lista so,
    # porque para o operador e tudo "a transicao daquela junta".
    cruzam, soltas = _transicoes_que_cruzam(clipes, tl.get("transicoes"))
    transicoes = transicoes + cruzam
    marcadores = marcadores + soltas
    fade = None
    if tl.get("fade_start") is not None:
        fade = {"em": round(float(tl["fade_start"]), 2), "dur": round(float(tl.get("fade_duration") or 0.4), 2)}
    return {"id": "v1", "tipo": "video", "ordem": 0, "clipes": clipes, "transicoes": transicoes,
            "marcadores": marcadores,
            "saida": {"prolongar_ultimo_quadro": TPAD, "fade_out": fade}}


def _trilha_audio(cd, meta, narracao):
    base = "narracao_limpa-1x.wav"
    c = {"id": "a01", "t": 0.0, "dur": round(narracao, 2),
         "origem": {"tipo": "arquivo", "arquivo": "narracao_limpa.wav", "dur_fonte": round(narracao, 2),
                    "base_1x": base if os.path.exists(os.path.join(cd, base)) else None,
                    "velocidade": float(meta.get("velocidade") or 1.0)},
         "fonte_de": 0.0, "ganho": 1.0, "proxy": "_proxy/narracao.m4a"}
    return {"id": "a1", "tipo": "audio", "papel": "narracao", "ordem": 0, "clipes": [c],
            "tratamento": dict(TRATAMENTO)}


# ---------- a segunda trilha de audio: musica, efeito, ambiente ----------
# A trilha `a1` e a narracao e ela e o EIXO: a duracao do programa sai dela e nada do que entra
# depois pode mexer nisso. As trilhas de audio que vem depois dela sao `a2`, `a3`, ... e vivem na
# chave `musica` do timeline.json, uma por item, porque musica de fundo e efeito pontual sao duas
# trilhas e nao uma:
#
#   {"arquivo": "musica/fundo.mp3", "papel": "musica", "t": 0.0, "fonte_de": 12.0, "dur": 30.0,
#    "volume": 0.25, "envelope": [{"t": 0, "volume": 0}, {"t": 2, "volume": 1}],
#    "abaixar": {"reducao": 0.35, "ataque": 0.25, "saida": 0.45}}
#
# `t` e onde ela entra no PROGRAMA e `fonte_de`/`dur` sao a janela dentro do arquivo: os dois pares
# sao reguas diferentes e misturar os nomes seria a primeira fonte de erro. `dur` ausente e "ate o
# fim do arquivo", e o `amix` do render corta no fim da narracao de qualquer jeito.
#
# O ENVELOPE E A MESMA GRAMATICA DO MOVIMENTO DAS SOBREPOSICOES (compor.pontos_do_movimento, de
# hoje): lista de pontos com `t` no tempo absoluto do programa, interpolacao em linha reta, segura o
# primeiro valor antes do primeiro ponto e o ultimo depois do ultimo, ponto unico e valor fixo. Era
# a escolha obvia: o operador que aprendeu a mexer um chip pela linha do tempo nao tem de aprender
# outra gramatica para abaixar a musica no meio do criativo. A diferenca e que aqui o eixo e um so
# (`volume`) e ele MULTIPLICA o `volume` da trilha, entao 1 e sempre "o volume que o operador
# escolheu" e a entrada suave e [{"t": 0, "volume": 0}, {"t": 1.5, "volume": 1}].
#
# `abaixar` e a reducao sob a fala, e quem a executa e o renderizar.py pelos tempos da
# transcricao.json (ver `renderizar.pontos_de_abaixar`, onde esta a medicao que escolheu o caminho).
PAPEIS_AUDIO = ("musica", "efeito", "ambiente")
VOLUME_FAIXA = (0.0, 4.0)
ABAIXAR_PADRAO = {"reducao": 0.35, "ataque": 0.25, "saida": 0.45}
ABAIXAR_FAIXA = {"reducao": (0.0, 1.0), "ataque": (0.0, 5.0), "saida": (0.0, 5.0)}
CAMPOS_DO_PONTO_VOLUME = ("t", "volume")


def normalizar_envelope(env):
    u"""O envelope em forma canonica ([{"t", "volume"}] em ordem de tempo), ou None quando nao ha.

    Campo desconhecido e recusado, para `ganho` no lugar de `volume` nao virar um envelope que nao
    faz nada sem ninguem saber por que, e dois pontos no mesmo instante tambem, porque dariam uma
    divisao por zero na interpolacao. E o mesmo contrato do movimento de uma sobreposicao."""
    if not env:
        return None
    vistos, saida = set(), []
    lo, hi = VOLUME_FAIXA
    for k, p in enumerate(env, 1):
        if not isinstance(p, dict):
            raise Recusado(u"o ponto %d do envelope de volume precisa ser um dicionário" % k)
        for ch in p:
            if ch not in CAMPOS_DO_PONTO_VOLUME:
                raise Recusado(u"o ponto %d do envelope de volume tem o campo desconhecido %s (os "
                               u"campos são %s)" % (k, ch, u" e ".join(CAMPOS_DO_PONTO_VOLUME)))
        for ch in CAMPOS_DO_PONTO_VOLUME:
            if p.get(ch) is None:
                raise Recusado(u"o ponto %d do envelope de volume não tem %s" % (k, ch))
        t = round(_num(p["t"], u"o t do ponto %d do envelope" % k), 3)
        v = round(_num(p["volume"], u"o volume do ponto %d do envelope" % k), 3)
        if t < 0:
            raise Recusado(u"o ponto %d do envelope está em t=%s: o tempo do programa não é "
                           u"negativo" % (k, _fmt(t)))
        if not lo <= v <= hi:
            raise Recusado(u"o volume do ponto %d do envelope é %s, e ele vai de %s a %s"
                           % (k, _fmt(v), _fmt(lo), _fmt(hi)))
        if t in vistos:
            raise Recusado(u"dois pontos do envelope de volume no mesmo instante (t=%s)" % _fmt(t))
        vistos.add(t)
        saida.append({"t": t, "volume": v})
    return sorted(saida, key=lambda p: p["t"])


def normalizar_abaixar(ab):
    u"""A reducao sob a fala em forma canonica (os tres campos sempre), ou None quando nao se pede.

    Ausente e DIFERENTE de reducao 1: ausente nao monta expressao nenhuma no render, e 1 montaria
    uma expressao que multiplica por 1. A diferenca aparece no filtro, nao no ouvido, e e por ela
    que um criativo sem `abaixar` renderiza exatamente como antes desta mudanca."""
    if not ab:
        return None
    for c in ab:
        if c not in ABAIXAR_PADRAO:
            raise Recusado(u"campo desconhecido em abaixar: %s (os campos são %s)"
                           % (c, u", ".join(sorted(ABAIXAR_PADRAO))))
    out = dict(ABAIXAR_PADRAO)
    for c, (lo, hi) in sorted(ABAIXAR_FAIXA.items()):
        if ab.get(c) is None:
            continue
        v = _num(ab[c], u"a %s de abaixar" % c)
        if not lo <= v <= hi:
            raise Recusado(u"a %s de abaixar é %s, e ela vai de %s a %s"
                           % (c, _fmt(v), _fmt(lo), _fmt(hi)))
        out[c] = round(v, 3)
    return out


def normalizar_trilha_musica(item):
    u"""Um item de `musica` do timeline.json em forma canonica. Recusa o que nao serve.

    E a MESMA funcao nas duas pontas: o documento grava por aqui e le por aqui, entao a ida e a
    volta nao podem divergir. O `renderizar.conferir_musica` repete a conferencia porque aquele
    script tem de rodar sem este repo por perto, e a suite compara as duas."""
    item = item or {}
    arq = (item.get("arquivo") or "").strip()
    if not arq:
        raise Recusado(u"a trilha de áudio não diz qual é o arquivo")
    papel = (item.get("papel") or "musica").strip()
    if papel not in PAPEIS_AUDIO:
        raise Recusado(u"papel de trilha de áudio desconhecido: %s (os papéis são %s)"
                       % (papel, u", ".join(PAPEIS_AUDIO)))
    t = round(_num(item.get("t") or 0, u"o t da trilha de áudio"), 2)
    de = round(_num(item.get("fonte_de") or 0, u"o fonte_de da trilha de áudio"), 2)
    dur = item.get("dur")
    dur = None if dur in (None, "") else round(_num(dur, u"a duração da trilha de áudio"), 2)
    vol = 1.0 if item.get("volume") is None else round(_num(item["volume"], u"o volume da trilha "
                                                            u"de áudio"), 3)
    lo, hi = VOLUME_FAIXA
    if not lo <= vol <= hi:
        raise Recusado(u"o volume da trilha de áudio é %s, e ele vai de %s a %s"
                       % (_fmt(vol), _fmt(lo), _fmt(hi)))
    if t < 0 or de < 0:
        raise Recusado(u"a trilha de áudio %s entra em %s s e começa em %s s dentro do arquivo: "
                       u"nenhum dos dois é negativo" % (arq, _fmt(t), _fmt(de)))
    if dur is not None and dur <= 0:
        raise Recusado(u"a janela da trilha de áudio %s tem %s s" % (arq, _fmt(dur)))
    return {"arquivo": arq, "papel": papel, "t": t, "fonte_de": de, "dur": dur, "volume": vol,
            "envelope": normalizar_envelope(item.get("envelope")),
            "abaixar": normalizar_abaixar(item.get("abaixar"))}


def trilha_de_musica(tid, item, ordem=1):
    u"""A trilha do documento para UMA trilha de audio alem da narracao.

    Um clipe so por trilha, de proposito: o que o operador quer e "esta musica, deste ponto, neste
    volume", e duas musicas sao duas trilhas (`a2` e `a3`), que e o que faz cada uma ter volume,
    envelope e reducao proprios. Repartir uma musica em vario clipes dentro da mesma trilha pediria
    uma regua de emenda que ninguem pediu ainda.

    `tratamento` nao entra: o highpass/lowpass/limiter da `a1` e o tratamento da VOZ, e passar uma
    musica por ele comeria o grave que e justamente o que ela traz."""
    it = normalizar_trilha_musica(item)
    return {"id": tid, "tipo": "audio", "papel": it["papel"], "ordem": ordem,
            "clipes": [{"id": "%sc1" % tid, "t": it["t"], "dur": it["dur"],
                        "origem": {"tipo": "arquivo", "arquivo": it["arquivo"]},
                        "fonte_de": it["fonte_de"], "ganho": it["volume"],
                        "envelope": it["envelope"], "abaixar": it["abaixar"]}]}


def _trilhas_musica(tl):
    u"""As trilhas de audio alem da narracao, uma por item de `musica` do timeline.json.

    Criativo sem a chave abre com a trilha de narracao e mais nenhuma, exatamente como ontem: e por
    isso que a lista vem do timeline.json e nao de um padrao inventado aqui."""
    return [trilha_de_musica("a%d" % i, item) for i, item in enumerate(tl.get("musica") or [], 2)]


def musica_do_documento(doc):
    u"""A lista de `musica` do timeline.json a partir das trilhas de audio que nao sao a narracao.

    Papel ausente conta como narracao: documento de outra versao, sem o campo, nao pode virar uma
    musica sem arquivo na volta."""
    saida = []
    for t in (doc.get("trilhas") or []):
        if t.get("tipo") != "audio" or (t.get("papel") or "narracao") == "narracao":
            continue
        cs = t.get("clipes") or []
        if not cs:
            raise Recusado(u"a trilha de áudio %s não tem nenhum clipe" % t.get("id"))
        c = cs[0]
        saida.append(normalizar_trilha_musica(
            {"arquivo": (c.get("origem") or {}).get("arquivo"), "papel": t.get("papel"),
             "t": c.get("t"), "fonte_de": c.get("fonte_de"), "dur": c.get("dur"),
             "volume": c.get("ganho"), "envelope": c.get("envelope"),
             "abaixar": c.get("abaixar")}))
    return saida


def _estilo(meta):
    u"""O estilo da legenda como o painel o guarda (meta["legenda"] + meta["legenda_opts"]), mais a
    fonte e o tamanho que o modelo escolhido ja traz no .ass."""
    o = dict(meta.get("legenda_opts") or {})
    modelo = meta.get("legenda") or "padrao"
    fonte, tam = None, None
    mod = _mod_legendas()
    est = (getattr(mod, "ESTILOS", {}) or {}).get(modelo) if mod else None
    if est:
        partes = (est.get("style") or "").split(",")
        if len(partes) > 2:
            fonte = partes[1].strip()
            try:
                tam = int(float(partes[2]))
            except ValueError:
                tam = None
    modo = (o.get("destaque") or "").strip() or "modelo"
    cores = [c.strip() for c in (o.get("cores") or "").split(",") if c.strip()] if modo == "alternar" else \
            ([o["cor"]] if modo == "fixa" and o.get("cor") else [])
    try:
        pct = int(float(o.get("tamanho") or 100))
    except ValueError:
        pct = 100
    return {"modelo": modelo, "fonte_tipografica": fonte, "tamanho": tam,
            "posicao": (o.get("posicao") or "").strip() or None, "tamanho_pct": pct,
            "caixa": (o.get("caixa") or "").strip() or None,
            "destaque": {"modo": modo, "cores": cores},
            "cor_texto": (o.get("cor_texto") or "").strip() or None,
            "cor_contorno": (o.get("cor_contorno") or "").strip() or None,
            "cor_sombra": (o.get("cor_sombra") or "").strip() or None,
            "cor_marca": (o.get("cor_marca") or "").strip() or None}


def _trilha_legenda(cd, meta, tr):
    mod = _mod_legendas()
    blocos, falta = [], None
    if mod is None:
        falta = u"o gerador de legendas não está instalado em %s: a trilha abre sem blocos" % C.SCRIPTS
    else:
        # os tempos vem da transcricao, a grafia vem da copy (o Whisper erra acento e nome)
        palavras = [w for w in TC._palavras(tr) if mod.norm(w.get("word") or "")]
        tokens = C._ler(os.path.join(cd, "copy.txt")).split() or [w.get("word") or "" for w in palavras]
        de = 0
        for i, b in enumerate(mod.blocos(mod.alinhar(palavras, tokens))):
            ini = float(b[0]["start"])
            blocos.append({"id": "b%02d" % (i + 1), "t": round(ini, 2),
                           "dur": round(float(b[-1]["end"]) - ini, 2),
                           "texto": u" ".join(it["texto"] for it in b),
                           "palavras": [de, de + len(b)]})
            de += len(b)
    t = {"id": "l1", "tipo": "legenda", "ordem": 0, "modo": "derivada",
         "fonte": {"transcricao": "transcricao.json", "grafia": "copy.txt", "chaves": "chaves.txt"},
         "estilo": _estilo(meta), "blocos": blocos, "ajustes": [], "compilado": "legendas.ass"}
    if falta:
        t["porque_sem_blocos"] = falta
    return t


# ---------- a conferencia do legendas.ass ----------
def _palavras_do_ass(caminho):
    u"""A sequencia de palavras faladas que o .ass desenha, sem as tags.

    Nos modos por palavra (palavra, pop, marca) cada linha repete o bloco inteiro e muda so quem
    esta aceso, com as palavras seguintes em `\\alpha&HFF&` (invisiveis, mas ocupando o lugar para o
    bloco nao pular). Entao linha igual a anterior nao acrescenta palavra, e linha que estende a
    anterior acrescenta so a cauda. No modo bloco cada linha e um bloco e no flash cada linha e uma
    palavra: os dois caem no caso geral. Dois blocos seguidos com texto exatamente igual contam como
    um, e e um preco pequeno por nao precisar saber o modo.
    """
    saida, ant = [], []
    for linha in C._ler(caminho).replace("\r\n", "\n").split("\n"):
        if not linha.startswith("Dialogue:"):
            continue
        campos = linha.split(",", 9)
        if len(campos) < 10:
            continue
        texto = re.sub(r"\{[^}]*\}", "", campos[9]).replace("\\N", " ").replace("\\n", " ")
        ws = [w for w in texto.split() if w]
        if ws == ant:
            pass
        elif ant and len(ws) > len(ant) and ws[:len(ant)] == ant:
            saida.extend(ws[len(ant):])
        else:
            saida.extend(ws)
        ant = ws
    return saida


def _divergencia_legenda(cd, blocos):
    u"""O .ass do disco contra o que sai do eixo. Devolve (divergente, porque).

    O .ass nao entra na montagem: entra so nesta conferencia. Se o operador ajustou o arquivo a mao,
    a interface tem de abrir a trilha em modo leitura, e nao apagar o ajuste na primeira compilacao.
    """
    caminho = os.path.join(cd, "legendas.ass")
    mod = _mod_legendas()
    if mod is None or not blocos or not os.path.exists(caminho):
        return False, None
    do_ass = [w for w in (mod.norm(x) for x in _palavras_do_ass(caminho)) if w]
    do_eixo = [w for w in (mod.norm(x) for b in blocos for x in b["texto"].split()) if w]
    if do_ass == do_eixo:
        return False, None
    return True, (u"o legendas.ass do disco tem %d palavras e o eixo gera %d: o arquivo foi ajustado "
                  u"à mão ou a transcrição mudou depois dele" % (len(do_ass), len(do_eixo)))


# ---------- derivar ----------
def _hook_fim(cd, narracao):
    u"""Onde o HOOK acaba, recalculado do eixo (copy + transcricao), nunca copiado do
    _composicao.json: aquele numero e refeito a cada render e envelhece dentro do arquivo."""
    try:
        from construcao import formatos as F
        return min(F.fim_do_hook(cd), round(narracao, 2))
    except Exception:
        return HOOK_PADRAO


def derivar(cd):
    u"""O documento de edicao do criativo em `cd`. Funcao pura: nao escreve, nao migra, nao cria pasta."""
    tl = C._json(os.path.join(cd, "timeline.json")) or {}
    tr = C._json(os.path.join(cd, "transcricao.json"), {}) or {}
    meta = C._json(os.path.join(cd, "meta.json"), {}) or {}
    narracao = TC.fim_da_narracao(tr)
    v1 = _trilha_video(cd, tl, TC._palavras(tr))
    l1 = _trilha_legenda(cd, meta, tr)
    divergente, porque = _divergencia_legenda(cd, l1["blocos"])
    musicas = _trilhas_musica(tl)
    return {"versao_formato": VERSAO_FORMATO,
            "criativo": "Criativos/" + os.path.basename(os.path.normpath(cd)),
            "derivado_de": {"timeline": "timeline.json", "meta": "meta.json",
                            "transcricao": "transcricao.json",
                            "quando": time.strftime("%Y-%m-%d %H:%M"), "editado": False,
                            "legenda_divergente": divergente, "legenda_divergencia": porque},
            "tela": dict(TELA),
            "programa": {"duracao": round(sum(c["dur"] for c in v1["clipes"]), 2),
                         "narracao": round(narracao, 2), "hook_fim": _hook_fim(cd, narracao)},
            # as trilhas de musica vao no FIM da lista: criativo sem musica tem as quatro
            # trilhas de sempre, nas mesmas posicoes, e quem le por indice continua certo
            "trilhas": [v1, _trilha_audio(cd, meta, narracao), l1,
                        {"id": "s1", "tipo": "sobreposicao", "ordem": 1, "clipes": []}]
                       + musicas,
            "cortes_de_programa": []}


def trilha(doc, tid):
    for t in (doc.get("trilhas") or []):
        if t.get("id") == tid:
            return t
    return None


def clipe(doc, cid):
    for c in trilha(doc, "v1")["clipes"]:
        if c.get("id") == cid:
            return c
    raise Recusado(u"o documento não tem o clipe %s" % cid)


# ---------- salvar ----------
def salvar(cd, doc, ticket=None, resumo="", operacoes=None, desfez=None, refez=None):
    u"""Grava a foto inteira em edicao-vK.json e indexa no `revisoes` do meta.json.

    Na PRIMEIRA edicao, antes de gravar qualquer mudanca, grava o documento DERIVADO como
    edicao-v0.json. Sem isso a versao original so existiria como funcao de arquivos que a edicao vai
    sobrescrever, e desfazer deixaria de existir no momento em que ele fosse mais necessario.

    As versoes sao foto inteira, nao diferenca: o documento tem alguns kB, e diferenca de JSON
    aninhado e um formato proprio para ler, escrever e depurar. K segue o mesmo indice do
    `_nova_revisao` (o do final-vK.mp4), para o operador ver uma linha do tempo so.

    `operacoes` (a lista de descricoes que o `aplicar` entende, na ordem em que foram feitas desde a
    versao anterior) e o que permite desfazer UMA operacao depois: a versao passa a carregar um
    `registro` no proprio documento. `desfez` e `refez` (o id de uma operacao do historico) sao os
    dois outros registros possiveis, e quem os usa e o `desfazer` / `refazer`. A foto continua sendo a
    verdade: o registro so e gravado se reaplicar as operacoes sobre a versao anterior REPRODUZ esta
    foto, senao a foto vale e o registro vira um `descartado` com o motivo (ver edicao_historico).
    Sem nenhum dos tres, a versao nao tem registro e continua abrindo como sempre abriu.

    Nao enfileira nada: quem despacha render e o despachante.
    """
    mp = os.path.join(cd, "meta.json")
    meta = C._json(mp, {}) or {}
    k = len(meta.get("revisoes") or []) + 1
    doc = json.loads(json.dumps(doc))
    doc["derivado_de"]["editado"] = True
    # o registro que veio dentro do documento e o da versao ANTERIOR (o navegador posta de volta o
    # edicao.json que abriu): carregar esse registro faria a versao nova dizer ter feito o que a velha fez
    doc.pop("registro", None)
    from construcao import edicao_historico as H
    registro = H.registrar(cd, doc, meta, k, operacoes, desfez, refez)   # recusa ANTES de escrever
    if registro is not None:
        doc["registro"] = registro
    base = os.path.join(cd, DOC_BASE)
    if not os.path.exists(base):
        C._salvar(base, derivar(cd))
    nome = "edicao-v%d.json" % k
    C._salvar(os.path.join(cd, nome), doc)
    C._salvar(os.path.join(cd, DOC_ATUAL), doc)
    meta.setdefault("revisoes", []).append({
        "tipo": "edicao", "k": k, "documento": nome, "base": DOC_BASE,
        "ticket": ticket or ("%s-e%d" % (meta.get("ticket") or os.path.basename(os.path.normpath(cd)), k)),
        "quando": time.strftime("%Y-%m-%d %H:%M"), "resumo": resumo or u""})
    C._salvar(mp, meta)
    return k, os.path.join(cd, nome)


# ---------- o que mora no edicao_operar, reexportado ----------
def aplicar(doc, operacao):
    u"""Ver edicao_operar.aplicar. Importado aqui dentro para nao haver ciclo entre os dois modulos."""
    from construcao import edicao_operar as O
    return O.aplicar(doc, operacao)


def compilar(cd, doc, gravar=True):
    u"""Ver edicao_operar.compilar."""
    from construcao import edicao_operar as O
    return O.compilar(cd, doc, gravar)


# ---------- o que mora no edicao_historico, reexportado ----------
def historico(cd):
    u"""Ver edicao_historico.historico: as operacoes registradas, e quais dao para desfazer."""
    from construcao import edicao_historico as H
    return H.historico(cd)


def propor_desfazer(cd, op_id):
    u"""Ver edicao_historico.propor_desfazer: o documento sem aquela operacao, sem gravar nada."""
    from construcao import edicao_historico as H
    return H.propor_desfazer(cd, op_id)


def propor_refazer(cd, op_id):
    u"""Ver edicao_historico.propor_refazer."""
    from construcao import edicao_historico as H
    return H.propor_refazer(cd, op_id)


def desfazer(cd, op_id, ticket=None, resumo=None):
    u"""Ver edicao_historico.desfazer: grava uma versao nova sem aquela operacao."""
    from construcao import edicao_historico as H
    return H.desfazer(cd, op_id, ticket, resumo)


def refazer(cd, op_id, ticket=None, resumo=None):
    u"""Ver edicao_historico.refazer."""
    from construcao import edicao_historico as H
    return H.refazer(cd, op_id, ticket, resumo)
