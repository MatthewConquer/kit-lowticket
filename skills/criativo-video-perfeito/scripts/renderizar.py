# -*- coding: utf-8 -*-
"""Renderiza o criativo a partir da timeline JSON (porte fiel do renderizar_criativo.ps1; roda no Windows e no Linux).

    python renderizar.py --takes <pasta> --timeline timeline.json --narracao narracao_limpa.wav
                         --legendas legendas.ass --saida final.mp4 [--trabalho <pasta temporária>]

Mesmos filtros do .ps1: cada segmento vira um clipe 1080x1920 30 fps (tonemap quando hdr), concat, tpad de 2 s
no último quadro, gblur curto nas transition_times, legendas ASS, fade de saída; áudio com highpass/lowpass,
volume 1.08 e limiter. Fonte: Impact do Windows quando existe; senão Anton (assets/fonts), a substituta livre
com o mesmo desenho condensado, e o Fontname do .ass passa a Anton na cópia usada no render.

A segunda trilha de áudio (música, efeito, ambiente) vive na chave `musica` do timeline.json e é
misturada no passe final; sem ela o comando do passe final é o mesmo de sempre. Ver `filtro_audio`.

Os clipes de cada bloco são CACHE desde 18/11/2026 (pasta <trabalho>/_cache): bloco cuja assinatura não
mudou não é recodificado. Ver `plano_do_cache` e `limites`.
"""
import argparse, glob, io, json, os, re, shutil, sys, tempfile, time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _ferramentas import ffmpeg, rodar, nucleos_ffmpeg

if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8")
TONEMAP = "zscale=t=linear:npl=100,format=gbrpf32le,tonemap=hable:desat=0,zscale=p=bt709:t=bt709:m=bt709:r=tv,format=yuv420p"
FIT = "scale=1080:1920:force_original_aspect_ratio=decrease:flags=lanczos,pad=1080:1920:(ow-iw)/2:(oh-ih)/2:black,setsar=1"
TRINTA = "fps=30"   # na FRENTE da cadeia: o take e 60 fps e o tonemap nao precisa ver o quadro que vai ser descartado
ASSETS = Path(__file__).resolve().parent.parent / "assets"

PASTA_CACHE = "_cache"
INDICE_CACHE = "_indice.json"
# A assinatura de um bloco cobre o que ENTRA (take, janela, hdr e, desde 18/11/2026, os tres campos
# de imagem: enquadramento, velocidade e cor) e nao o encode que SAI daqui. Quem mexer no encode de
# argumentos_segmento (preset, crf, fps, tamanho) sobe este numero, e todo clipe guardado antes da
# mudanca cai fora. Sem isto, um clipe velho em preset diferente entraria no `concat -c copy` ao lado
# de clipes novos, e o concat demuxer exige parametros identicos: o video sai torto ou o ffmpeg morre,
# sem ninguem saber por que.
#
# 1 -> 2 (18/11/2026): a assinatura passou a incluir enquadramento, velocidade e cor
# (`construcao.edicao.assinatura` ganhou o quinto argumento). Toda assinatura guardada antes disso foi
# calculada por outra conta, e um indice velho apontaria um clip-<sha1>.mp4 de COR ANTIGA para um
# bloco de cor nova: o render reaproveitaria o clipe errado e ninguem veria, porque o nome do arquivo
# continuaria batendo. Dai o numero subir aqui e todo cache existente nascer invalido.
#
# 2 NAO subiu com a transicao de verdade (18/11/2026), de proposito: a cadeia de filtro do clipe
# (`cadeia_segmento`) nao mudou uma letra. O que mudou e a DURACAO que entra no clipe, e duracao
# ja e parte da assinatura: bloco sem transicao depois dele assina igual ao de antes e o cache de
# todo mundo continua valendo, e bloco que da material para um cruzamento assina diferente e erra
# o cache de proposito. Nenhum acerto errado e possivel, e subir o numero jogaria fora o cache de
# todos os criativos ja renderizados sem motivo. Ver `segs_efetivos`.
VERSAO_CACHE = 2


def _n(v): return ("%.3f" % float(v)).rstrip("0").rstrip(".")


# ---------- as transicoes ----------
# O que este sistema chamava de transicao, ate 18/11/2026, era um gblur=sigma=10 ligado em
# between(t, ponto-0.10, ponto+0.10) dentro do PASSE FINAL: desfoque de 0,2 s estampado em cima de
# um corte seco. Ele borra UM quadro, nao mistura DOIS, e por isso nunca cruzou imagem nenhuma.
#
# Cruzar imagem e `xfade`, e `xfade` nao pode entrar no passe final: o `ffmpeg -h filter=xfade`
# desta maquina (6.1.1) mostra "slice threading supported" e NENHUM suporte a linha de tempo, ou
# seja o filtro nao aceita `enable=`, que e justamente como o gblur e ligado so em volta do corte.
# Entao a transicao que cruza imagem acontece na EMENDA dos clipes, e nao no passe final.
#
# A chave e o nome no sistema, o valor e o nome no `xfade`. Daqueles 58 que o ffmpeg oferece (de
# -1 a 57) ficam 13 de proposito: num vertical de 40 s a transicao tem de passar sem ser notada, e
# slide, squeeze, zoomin, pixelize, wind e os crops levam a atencao para o efeito em vez da fala.
# Quem quiser mais acrescenta aqui E no construcao/timeline_calc.TIPOS, que a suite compara.
XFADE = {
    "dissolve": "dissolve",        # o cruzamento por pixel; o que se entende por "transicao"
    "fade": "fade",                # cruzamento por opacidade, mais suave que o dissolve
    "fadeblack": "fadeblack",      # passa pelo preto: corta o assunto, serve para abrir bloco novo
    "fadewhite": "fadewhite",      # passa pelo branco; estoura em tela de celular, usar curto
    "wipeleft": "wipeleft",
    "wiperight": "wiperight",
    "wipeup": "wipeup",            # os dois verticais sao os que casam com o 1080x1920
    "wipedown": "wipedown",
    "smoothup": "smoothup",        # o wipe com a borda esfumada, menos duro que o wipe seco
    "smoothdown": "smoothdown",
    "circleopen": "circleopen",
    "circleclose": "circleclose",
    "radial": "radial",
}
# Os tres que NAO cruzam imagem e por isso nao viram xfade: a emenda deles continua sendo o
# `concat` demuxer com `-c copy`, que custa 1,3 a 1,9 s porque nao toca em um pixel.
SEM_CRUZAR = ("nenhuma", "corte", "blur")
TIPOS = SEM_CRUZAR + tuple(sorted(XFADE))


def conferir_transicoes(segs, transicoes):
    u"""(xf, erros). xf[i] e (nome no xfade, dur) da junta DEPOIS do bloco i, ou None.

    `transicoes` e a lista do timeline.json, cada item {"entre": [a, b], "tipo", "dur"}, com a e b
    em indice de 1 como no documento de edicao (construcao.edicao: `entre` e par de CLIPES e nunca
    timestamp, porque timestamp nao sobrevive a reordenacao).

    Recusa em voz alta em vez de remendar, e recusa AQUI e nao no ffmpeg: grafo de filtro invalido
    morre depois de o render ja ter codificado os 13 clipes, e sem dizer qual junta estava errada.

    O tamanho e recusado porque o `xfade` come a duracao dele de CADA lado: uma transicao tao longa
    quanto o bloco vizinho nao deixa um quadro daquele bloco sozinho na tela, e o bloco deixa de
    existir como imagem mesmo continuando a existir na timeline e na legenda."""
    n = len(segs)
    xf = [None] * max(0, n - 1)
    erros, vistos = [], {}
    for item in transicoes or []:
        par = list((item or {}).get("entre") or [])
        tipo = (item or {}).get("tipo") or "nenhuma"
        try:
            a, b = int(par[0]), int(par[1])
        except (IndexError, TypeError, ValueError):
            erros.append(u"transição sem o par de blocos (entre: [anterior, seguinte]): %r"
                         % (item,))
            continue
        if not (1 <= a <= n and 1 <= b <= n):
            erros.append(u"transição entre os blocos %d e %d, e a timeline tem %d blocos"
                         % (a, b, n))
            continue
        if b != a + 1:
            erros.append(u"transição entre os blocos %d e %d, que não são "
                         u"vizinhos: uma transição é a junta de dois blocos lado a "
                         u"lado, e não uma marca solta no tempo" % (a, b))
            continue
        if tipo not in TIPOS:
            erros.append(u"transição %s desconhecida entre os blocos %d e %d; as que "
                         u"existem: %s" % (tipo, a, b, ", ".join(TIPOS)))
            continue
        if a in vistos:
            erros.append(u"duas transições para o mesmo par de blocos %d e %d (%s e %s)"
                         % (a, b, vistos[a], tipo))
            continue
        vistos[a] = tipo
        if tipo not in XFADE:
            continue
        try:
            dur = round(float((item or {}).get("dur") or 0), 3)
        except (TypeError, ValueError):
            dur = 0.0
        if dur <= 0:
            erros.append(u"transição %s entre os blocos %d e %d com duração "
                         u"%.2f s" % (tipo, a, b, dur))
            continue
        curto = None
        for j in (a, b):
            dv = round(float(segs[j - 1].get("duration") or 0), 3)
            if dur >= dv and (curto is None or dv < curto[1]):
                curto = (j, dv)
        if curto:
            erros.append(u"transição de %.2f s entre os blocos %d e %d, e o bloco %d tem "
                         u"só %.2f s: o cruzamento comeria o bloco inteiro"
                         % (dur, a, b, curto[0], curto[1]))
            continue
        xf[a - 1] = (XFADE[tipo], dur)
    return xf, erros


def segs_efetivos(segs, xf):
    u"""Os blocos com o material A MAIS que a transicao vai comer, e e aqui que mora a compensacao.

    O `xfade` come a duracao dele de cada lado: dois clipes de 5 s com xfade de 0,3 s dao 9,7 s e
    nao 10. Com as 7 transicoes do criativo de referencia a 0,3 s, o programa encurtaria 2,1 s,
    e como o eixo do tempo deste sistema e o AUDIO, a legenda passaria a apontar para depois do fim
    da imagem e o `-shortest` do passe final cortaria a fala.

    A compensacao: cada bloco rende `dur` segundos A MAIS no RABO por cada transicao que comeca
    nele. A soma das duracoes efetivas fica sendo a soma das nominais mais a soma das transicoes, e
    como a emenda devolve exatamente a soma das transicoes, o programa sai com a duracao NOMINAL,
    igual ao corte seco. Medido em 18/11/2026 numa copia do criativo de referencia em /tmp
    (13 blocos, 7 juntas de transicao, soma nominal 74,32 s): o video sai com 74,17 s nos TRES
    caminhos, corte seco, o desfoque de hoje e 7 dissolucoes de 0,3 s. O ultimo tempo do
    legendas.ass daquele criativo e 74,14 s, ou seja a legenda continua dentro da imagem nos
    tres. Sem a compensacao o video teria 72,2 s e as duas ultimas falas cairiam fora.

    POR QUE SO NO RABO, e nao metade de cada lado. Dividir ao meio (dur/2 no rabo do primeiro e
    dur/2 na frente do segundo) poria o MEIO do cruzamento exatamente sobre o corte nominal, que e
    mais bonito no papel, mas obrigaria o segundo bloco a comecar `dur/2` ANTES do `start` dele no
    take: bloco de start 0,0 pediria tempo negativo, e a segunda janela de um take repetido
    voltaria para tras, que e justamente o que o `conferir_timeline` e o `timeline_calc` recusam.
    So no rabo nao toca em nenhum `start`: o cruzamento COMECA no corte que a narracao mandou e
    acaba `dur` depois, e o unico preco e o corte percebido cair `dur/2` mais tarde (0,15 s em
    0,3 s), que nao acumula de uma junta para a outra.

    O ULTIMO bloco nunca cresce, porque nao ha junta depois dele. E por isso que o esticao do
    ultimo trecho no `conferir_timeline` (cobrir a narracao) continua valendo letra por letra.

    A duracao efetiva entra na ASSINATURA do cache pelo `assinatura_do_segmento`, porque e ela que
    entra no clipe. Nao foi preciso subir a VERSAO_CACHE: bloco sem transicao depois dele assina
    igual ao de antes, e bloco com transicao assina DIFERENTE e por isso erra o cache de proposito,
    em vez de servir um clipe curto com o nome certo. Ligar ou desligar a transicao de uma junta
    recodifica um bloco so."""
    saida = []
    for i, s in enumerate(segs):
        t = xf[i] if i < len(xf) else None
        saida.append(dict(s) if t is None
                     else dict(s, duration=round(float(s.get("duration") or 0) + t[1], 2)))
    return saida


def pontos_de_blur(cfg):
    u"""Os instantes em que o gblur curto do passe final liga.

    Uniao de `transition_times`, o campo de sempre, com a borda das transicoes de tipo `blur`
    declaradas em `transicoes`: quem escreve a lista nova nao deve ter de repetir o ponto na antiga.

    E a borda das que CRUZAM imagem sai fora, mesmo estando em `transition_times`. O documento de
    edicao emite um ponto por transicao sem olhar o tipo (construcao.edicao_operar), entao uma
    dissolucao chegaria aqui como ponto de gblur TAMBEM: a imagem cruzaria na emenda e ainda levaria
    um desfoque de 0,2 s por cima, no mesmo lugar, o que e o defeito antigo e o novo somados."""
    pontos = [round(float(x), 2) for x in (cfg.get("transition_times") or [])]
    bordas, acum = {}, 0.0
    for i, s in enumerate(cfg.get("segments") or [], 1):
        acum += float(s.get("duration") or 0)
        bordas[i] = round(acum, 2)
    cruzam = set()
    for item in cfg.get("transicoes") or []:
        par = list((item or {}).get("entre") or [])
        tipo = (item or {}).get("tipo") or "nenhuma"
        try:
            a = int(par[0])
        except (IndexError, TypeError, ValueError):
            continue
        if a not in bordas:
            continue
        if tipo == "blur":
            pontos.append(bordas[a])
        elif tipo in XFADE:
            cruzam.add(bordas[a])
    return sorted(set(pontos) - cruzam)


def filtro_video(cfg, pre_v):
    u"""A cadeia de video do passe final: tpad, o gblur das transicoes de desfoque, a legenda e o
    fade de saida. Era montada no meio do `_renderizar`; virou funcao para a suite poder ler o
    filtro sem renderizar 13 blocos."""
    trans = ["between(t,%s,%s)" % (_n(max(0, p - 0.10)), _n(p + 0.10)) for p in pontos_de_blur(cfg)]
    filtro_trans = ("gblur=sigma=10:enable='%s'," % "+".join(trans)) if trans else ""
    fade_ini = float(cfg["fade_start"]) if cfg.get("fade_start") is not None else 99999
    fade_dur = float(cfg["fade_duration"]) if cfg.get("fade_duration") is not None else 0.4
    return ("%stpad=stop_mode=clone:stop_duration=2.0,%ssubtitles='legendas.ass':fontsdir='fonts',"
            "fade=t=out:st=%s:d=%s" % (pre_v, filtro_trans, _n(fade_ini), _n(fade_dur)))


# ---------- a segunda trilha de audio: musica, efeito, ambiente ----------
# Ate 18/11/2026 o passe final tinha UMA entrada de audio (`-i narracao_pcm.wav`), UMA cadeia de
# filtro e nenhuma mistura: nao havia onde por musica. O formato mora no timeline.json, na chave
# `musica`, e e uma LISTA porque musica de fundo e efeito pontual sao duas trilhas e nao uma:
#
#   "musica": [{"arquivo": "musica/fundo.mp3", "papel": "musica", "t": 0.0, "fonte_de": 12.0,
#               "dur": 30.0, "volume": 0.25,
#               "envelope": [{"t": 0, "volume": 0}, {"t": 2, "volume": 1}],
#               "abaixar": {"reducao": 0.35, "ataque": 0.25, "saida": 0.45}}]
#
# `arquivo` e relativo a pasta do criativo (a do timeline.json); `t` e onde a trilha entra no
# PROGRAMA; `fonte_de` e `dur` sao a janela dentro do arquivo; `volume` e o ganho fixo; `envelope` e
# uma lista de pontos que MULTIPLICA esse ganho ao longo do programa; `abaixar` e a reducao sob a
# fala. O formato canonico e a recusa moram no documento de edicao
# (construcao.edicao.normalizar_trilha_musica), e o `conferir_musica` daqui repete a conferencia
# porque este script tem de rodar sem o repo por perto (ver `_achar_repo`).
#
# O ENVELOPE E A MESMA GRAMATICA DO MOVIMENTO DAS SOBREPOSICOES, de proposito: lista de pontos com
# `t` no tempo absoluto do programa, interpolacao em linha reta, segura o primeiro valor antes do
# primeiro ponto e o ultimo depois do ultimo. A expressao e montada pelo `compor.expr_do_tempo`, o
# mesmo codigo que desliza uma caixinha, para o operador nao aprender duas gramaticas e para nao
# haver duas verdades sobre como dois pontos se ligam.
PAPEIS_AUDIO = ("musica", "efeito", "ambiente")
VOLUME_MAX = 4.0
# A reducao sob a fala, quando a trilha pede `abaixar` sem dizer quanto. 0,35 e -9,1 dB: a musica
# continua audivel debaixo da voz em vez de desaparecer. O ataque e mais curto que a saida (0,25 e
# 0,45) porque descer tarde deixa a primeira silaba disputando com a musica, e subir rapido no fim
# da frase chama atencao para a musica.
ABAIXAR_PADRAO = {"reducao": 0.35, "ataque": 0.25, "saida": 0.45}
# Pausa menor que isto nao e silencio, e respiro no meio da frase: a musica nao sobe. Medido na
# transcricao.json do criativo de referencia (18/11/2026): 262 palavras, 261 intervalos, dos
# quais 243 (93%) tem menos de 0,35 s e os 18 restantes vao de 0,36 a 1,74 s. Com juntar=0,35 a
# narracao daquele criativo vira 19 janelas de fala; sem juntar nenhum, 262, e a musica subiria e
# desceria 262 vezes em 74 s.
JUNTAR_FALA = 0.35
# A cadeia de audio da NARRACAO, letra por letra a de sempre. Ela nao muda com a musica: com musica
# ela deixa de terminar em [aout] e passa a terminar em [voz], que entra no amix, e nada mais.
#
# EM UMA LINHA SO, e passando dos 100 colunas, porque o `construcao/proxies.py` le esta linha do
# FONTE deste arquivo por regex (`_cadeias`) para o proxy do editor tratar a narracao exatamente
# como o render a trata. Ate 18/11/2026 ele achava a cadeia na atribuicao `afilt = "..."` dentro
# do `_renderizar`, que deixou de existir quando a mistura virou funcao; quebrar em duas linhas
# aqui quebra o proxy de novo, e a suite inteira de test_proxies com ele.
TRATAMENTO_VOZ = "[1:a]highpass=f=75,lowpass=f=15500,volume=1.08,aformat=channel_layouts=stereo,alimiter=limit=0.90"


def janelas_de_fala(transcricao, juntar=JUNTAR_FALA):
    u"""[(inicio, fim)] das janelas em que a voz fala, pela transcricao.json.

    E a MESMA fonte de onde saem os cortes da timeline e os blocos da legenda (ver
    construcao.timeline_calc._palavras): o eixo deste sistema e a fala, e aqui ele serve de novo.
    Palavra sem tempo ou com fim antes do comeco e ignorada em vez de derrubar o render.

    Sem palavra nenhuma cai nos tempos dos `segments`, que o Whisper sempre devolve: transcricao de
    outra versao, sem `words`, nao pode significar "a musica nunca abaixa" em silencio."""
    def _par(d, a, b):
        try:
            x, y = round(float(d.get(a)), 3), round(float(d.get(b)), 3)
        except (TypeError, ValueError):
            return None
        return (x, y) if y > x else None

    segs = (transcricao or {}).get("segments") or []
    bruto = [p for s in segs for p in [_par(w, "start", "end") for w in (s.get("words") or [])] if p]
    if not bruto:
        bruto = [p for p in (_par(s, "start", "end") for s in segs) if p]
    janelas = []
    for a, b in sorted(bruto):
        if janelas and a - janelas[-1][1] <= juntar:
            janelas[-1] = (janelas[-1][0], max(janelas[-1][1], b))
        else:
            janelas.append((a, b))
    return janelas


def pontos_de_abaixar(janelas, ab=None):
    u"""[(t, fator)] que abaixa a musica nas janelas de fala e a devolve ao normal fora delas.

    POR QUE `volume` COM EXPRESSAO EM `t`, E NAO `sidechaincompress`. O ffmpeg 6.1.1 desta maquina
    tem os dois (conferido com `ffmpeg -filters`). Medido em 18/11/2026 em /tmp/aud-medir, com voz
    sintetica falando de 0 a 1 s e de 2 a 3 s e musica de 4 s (sine 220 a volume 0,5), tres rodadas
    cada, nivel RMS pelo `astats` numa janela livre das rampas:

        volume com expressao em t   reducao medida 9,12 dB   0,10 / 0,11 / 0,13 s
        sidechaincompress           reducao medida 7,74 dB   0,17 / 0,15 / 0,14 s
        (threshold=0.03:ratio=9:attack=25:release=400)

    9,12 dB e EXATAMENTE o que foi pedido (20*log10(1/0,35) = 9,12), e os 7,74 dB do compressor sao
    um numero que ninguem pediu: ele depende do nivel da voz, do threshold e do ratio, e muda de
    criativo para criativo com a mesma configuracao. Os dois sao deterministicos (md5 identico em
    duas rodadas), mas so a expressao e PREVISIVEL: da para conferir sem ouvir, calculando o valor
    em qualquer instante, e e isso que estes testes fazem. E o caminho so existe porque a gente sabe
    onde a fala esta: num sistema sem transcricao o sidechain seria a unica opcao.

    O custo nao decidiu nada (os dois sao ruido num render de 100 s), mas a expressao e mais barata
    por nao precisar decodificar a voz uma segunda vez para servir de sidechain.

    Duas janelas separadas por menos que `ataque + saida` viram uma: a musica nao teria tempo de
    voltar e o resultado seria um tremor em vez de uma subida. Juntar deixa tambem os pontos em
    ordem estrita, que a interpolacao exige (dois pontos no mesmo `t` seriam divisao por zero).

    Fala que comeca em 0 nao ganha o ponto de ataque: tempo negativo nao existe no `t` do ffmpeg, e
    a musica entra ja abaixada, que e o que o criativo quer no hook."""
    ab = dict(ABAIXAR_PADRAO, **(ab or {}))
    red, ataque, saida = float(ab["reducao"]), float(ab["ataque"]), float(ab["saida"])
    if not janelas or red >= 1.0:
        return None
    juntas = []
    for a, b in janelas:
        if juntas and a - juntas[-1][1] <= ataque + saida:
            juntas[-1] = (juntas[-1][0], max(juntas[-1][1], b))
        else:
            juntas.append((a, b))
    pontos = []
    for a, b in juntas:
        ini = round(max(0.0, a - ataque), 3)
        if ini < round(a, 3):
            pontos.append((ini, 1.0))
        pontos.append((round(a, 3), red))
        pontos.append((round(b, 3), red))
        pontos.append((round(b + saida, 3), 1.0))
    return pontos


def pontos_do_envelope(env):
    u"""[(t, fator)] do envelope de volume, ou None quando nao ha envelope.

    Aceita a lista de pontos do documento ([{"t", "volume"}]) e tambem a lista de pares que esta
    funcao devolve, para quem monta o filtro na mao nos testes nao ter de converter."""
    if not env:
        return None
    if isinstance(env[0], (list, tuple)):
        return [(round(float(a), 3), round(float(v), 4)) for a, v in env]
    pontos = {}
    for k, p in enumerate(env, 1):
        if not isinstance(p, dict):
            raise ValueError(u"o ponto %d do envelope precisa ser um dicionário" % k)
        for ch in p:
            if ch not in ("t", "volume"):
                raise ValueError(u"o ponto %d do envelope tem o campo desconhecido %r "
                                 u"(valem t e volume)" % (k, ch))
        if "t" not in p or "volume" not in p:
            raise ValueError(u"o ponto %d do envelope precisa do tempo (\"t\") e do volume" % k)
        try:
            t, v = round(float(p["t"]), 3), round(float(p["volume"]), 4)
        except (TypeError, ValueError):
            raise ValueError(u"o ponto %d do envelope tem número inválido" % k)
        if t < 0 or not 0.0 <= v <= VOLUME_MAX:
            raise ValueError(u"o ponto %d do envelope está fora da faixa (t >= 0, volume de 0 a %s)"
                             % (k, _n(VOLUME_MAX)))
        if t in pontos:
            raise ValueError(u"dois pontos do envelope no mesmo instante (t=%s)" % _n(t))
        pontos[t] = v
    return sorted(pontos.items())


def _expr_do_tempo(pontos):
    u"""A expressao em `t` do compor.py, importada de la e nao reimplementada aqui.

    O envelope da musica e o movimento de uma sobreposicao sao a mesma pergunta (como dois pontos no
    tempo se ligam) e tem de ter a mesma resposta: duas implementacoes divergiriam na primeira vez
    que alguem mexesse numa delas. O import e tardio porque o `compor` carrega PIL nas funcoes de
    desenho e o render de audio nao tem por que esperar por isso."""
    import compor
    return compor.expr_do_tempo(pontos)


def filtro_volume(pontos):
    u"""O filtro `volume` que esses pontos pedem, ou None quando eles valem 1 o tempo todo.

    Valor constante sai como numero (eval=once, o padrao: uma conta no comeco do grafo e nunca
    mais); valor que varia sai como expressao com `eval=frame`, que e o unico jeito de o `volume`
    reler o `t`. Ponto unico tambem e valor constante: nao ha o que interpolar."""
    if not pontos:
        return None
    if len(set(v for _t, v in pontos)) == 1:
        v = pontos[0][1]
        return None if abs(float(v) - 1.0) < 1e-9 else "volume=%s" % _n(v)
    return "volume=volume='%s':eval=frame" % _expr_do_tempo(pontos)


def cadeia_de_musica(indice, tr, janelas=None):
    u"""(entradas, cadeia, rotulo) de UMA trilha de audio alem da narracao.

    A janela dentro do arquivo vai nas OPCOES DE ENTRADA (`-ss` e `-t`), nao num `atrim`: o decoder
    pula direto para o ponto e nao decodifica o que vai ser jogado fora.

    O `adelay` vem ANTES dos dois `volume`, e a ordem nao e enfeite: ele e quem desloca os
    timestamps para o tempo do PROGRAMA, e o `t` das expressoes de envelope e de abaixar e tempo de
    programa. Depois do volume, as duas expressoes leriam o tempo de dentro do arquivo de musica e
    uma trilha que entra em 3,5 s abaixaria 3,5 s antes da fala."""
    ents = []
    if float(tr.get("fonte_de") or 0) > 0:
        ents += ["-ss", _n(tr["fonte_de"])]
    if tr.get("dur"):
        ents += ["-t", _n(tr["dur"])]
    ents += ["-i", tr["arquivo"]]
    partes = ["aformat=channel_layouts=stereo:sample_rates=44100"]
    t0 = float(tr.get("t") or 0)
    if t0 > 0:
        partes.append("adelay=%d:all=1" % int(round(t0 * 1000)))
    vol = 1.0 if tr.get("volume") is None else float(tr["volume"])
    for f in (filtro_volume([(0.0, vol)]), filtro_volume(pontos_do_envelope(tr.get("envelope"))),
              filtro_volume(pontos_de_abaixar(janelas or [], tr.get("abaixar")))
              if tr.get("abaixar") else None):
        if f:
            partes.append(f)
    rotulo = "[m%d]" % indice
    return ents, "[%d:a]%s%s" % (indice, ",".join(partes), rotulo), rotulo


def filtro_audio(trilhas=None, janelas=None, indice=2):
    u"""(entradas de audio, o filter_complex de audio do passe final).

    SEM trilha de musica devolve ([], a cadeia de hoje) letra por letra, e com ela o comando do
    passe final volta a ser byte a byte o de antes desta mudanca: os criativos ja renderizados nunca
    tiveram musica e nenhum pode renderizar diferente por causa dela.

    Com musica, a cadeia da narracao e a MESMA e so troca de rotulo ([voz] em vez de [aout]), e a
    mistura e um `amix`. Os tres parametros do amix nao sao preferencia:

      normalize=0            o padrao (1) divide cada entrada pelo numero de entradas, e a narracao
                             perderia 6 dB so por existir musica, depois de passar pelo tratamento
                             dela intocado. Com 0, o que entra e o que sai.
      duration=first         a primeira entrada e a narracao, e ela e o EIXO: o programa tem a
                             duracao dela. Musica mais curta termina e o amix completa com silencio;
                             musica mais longa e cortada. O padrao (`longest`) faria a musica longa
                             esticar o [aout], e com ele o `-shortest` passaria a medir o video, que
                             tem 2 s de tpad a mais: o criativo sairia 2 s mais longo e com a
                             legenda terminando antes do fim.
      dropout_transition=0   o padrao de 2 s levanta o volume das entradas que sobraram quando uma
                             acaba. Com normalize=0 nao ha renormalizacao, mas zero aqui tira a
                             duvida e deixa a mistura deterministica.

    O `alimiter=limit=0.90` DEPOIS do amix e o que impede a soma de estourar. O da narracao fica
    onde estava, dentro da cadeia dela: nao se mexe no tratamento da voz para acomodar a musica."""
    if not trilhas:
        return [], TRATAMENTO_VOZ + "[aout]"
    ents, cadeias, rotulos = [], [], []
    for k, tr in enumerate(trilhas):
        e, c, r = cadeia_de_musica(indice + k, tr, janelas)
        ents += e
        cadeias.append(c)
        rotulos.append(r)
    mistura = ("[voz]%samix=inputs=%d:duration=first:dropout_transition=0:normalize=0,"
               "alimiter=limit=0.90[aout]" % ("".join(rotulos), len(rotulos) + 1))
    return ents, ";".join([TRATAMENTO_VOZ + "[voz]"] + cadeias + [mistura])


def conferir_musica(cfg, base, transcricao=None):
    u"""(trilhas prontas para o filtro, erros). Recusa ANTES de qualquer encode.

    Arquivo de musica que nao existe reprovado aqui custa nada; reprovado pelo ffmpeg custa os 13
    clipes ja codificados, e a mensagem dele ("No such file or directory") nao diz qual das trilhas
    era. E a mesma razao do `conferir_transicoes`.

    `abaixar` sem transcricao com palavras tambem e recusa, e nao um render sem reducao: o operador
    pediu a musica abaixando sob a voz e receberia a musica em cima dela, sem nenhum aviso."""
    trilhas, erros = [], []
    for k, item in enumerate((cfg or {}).get("musica") or [], 1):
        item = item or {}
        arq = (item.get("arquivo") or "").strip()
        if not arq:
            erros.append(u"a trilha de áudio %d não diz qual é o arquivo" % k)
            continue
        caminho = arq if os.path.isabs(arq) else os.path.join(base, arq)
        if not os.path.exists(caminho):
            erros.append(u"a trilha de áudio %d aponta para um arquivo que não existe: %s" % (k, arq))
            continue
        papel = (item.get("papel") or "musica").strip()
        if papel not in PAPEIS_AUDIO:
            erros.append(u"a trilha de áudio %d tem o papel %s, e os papéis são %s"
                         % (k, papel, ", ".join(PAPEIS_AUDIO)))
            continue
        try:
            t = round(float(item.get("t") or 0), 3)
            de = round(float(item.get("fonte_de") or 0), 3)
            dur = item.get("dur")
            dur = None if dur in (None, "") else round(float(dur), 3)
            vol = 1.0 if item.get("volume") is None else round(float(item["volume"]), 4)
        except (TypeError, ValueError):
            erros.append(u"a trilha de áudio %d (%s) tem número inválido em t, fonte_de, dur ou "
                         u"volume" % (k, arq))
            continue
        if t < 0 or de < 0 or (dur is not None and dur <= 0):
            erros.append(u"a trilha de áudio %d (%s) tem tempo inválido: t=%s, fonte_de=%s, dur=%s"
                         % (k, arq, _n(t), _n(de), u"ausente" if dur is None else _n(dur)))
            continue
        if not 0.0 <= vol <= VOLUME_MAX:
            erros.append(u"o volume da trilha de áudio %d (%s) é %s, e ele vai de 0 a %s"
                         % (k, arq, _n(vol), _n(VOLUME_MAX)))
            continue
        try:
            env = pontos_do_envelope(item.get("envelope"))
        except ValueError as ex:
            erros.append(u"a trilha de áudio %d (%s): %s" % (k, arq, ex))
            continue
        ab = item.get("abaixar")
        if ab:
            desconhecidos = [c for c in ab if c not in ABAIXAR_PADRAO]
            if desconhecidos:
                erros.append(u"a trilha de áudio %d (%s) pede abaixar com campo desconhecido %s "
                             u"(valem %s)" % (k, arq, ", ".join(sorted(desconhecidos)),
                                              ", ".join(sorted(ABAIXAR_PADRAO))))
                continue
            if not janelas_de_fala(transcricao):
                erros.append(u"a trilha de áudio %d (%s) pede para abaixar sob a fala e não há "
                             u"transcrição com palavras dizendo onde a fala está" % (k, arq))
                continue
            try:
                ab = dict(ABAIXAR_PADRAO, **dict((c, float(v)) for c, v in ab.items()))
            except (TypeError, ValueError):
                erros.append(u"a trilha de áudio %d (%s) pede abaixar com número inválido" % (k, arq))
                continue
            if not 0.0 <= ab["reducao"] <= 1.0 or ab["ataque"] < 0 or ab["saida"] < 0:
                erros.append(u"a trilha de áudio %d (%s) pede uma redução de %s: ela vai de 0 "
                             u"(muda) a 1 (nao abaixa), e as rampas não são negativas"
                             % (k, arq, _n(ab["reducao"])))
                continue
        trilhas.append({"arquivo": caminho, "papel": papel, "t": t, "fonte_de": de, "dur": dur,
                        "volume": vol, "envelope": env, "abaixar": ab or None})
    return trilhas, erros


def relatorio_fases(fases):
    """Texto do tempo gasto por fase, uma linha cada mais o total, para o log do ticket ler.

    Sem isto o log diz só o total do passo, que não separa o decode do take, o encode intermediário
    que é jogado fora e o encode final. Dentro de um lote, que é onde o tempo dói, medir por fora não
    dá: o relatório tem de sair do próprio render."""
    linhas = [u"FASE %s %.1fs" % (r, float(s)) for r, s in fases]
    linhas.append(u"FASE total %.1fs" % sum(float(s) for _r, s in fases))
    return u"\n".join(linhas)


def _fase(fases, rotulo, fn, *a, **kw):
    """Roda fn cronometrando e guarda (rotulo, segundos) em fases, mesmo se fn levantar."""
    t0 = time.time()
    try:
        return fn(*a, **kw)
    finally:
        fases.append((rotulo, time.time() - t0))


def _enquadramento(enq):
    u"""O trecho da cadeia que decide como o bloco preenche a tela. Sem enquadramento, e o FIT.

    `caber` escala pelo lado que CABE e preenche o resto de preto (a tarja de hoje); `encher` escala
    pelo lado que FALTA e recorta o que sobra. O foco (0 a 1 em cada eixo) decide QUAL pedaco fica, e
    a ampliacao escala para um quadro maior que a tela antes de recortar.

    O `crop` usa min(iw,1080) em vez de 1080 seco porque em `caber` com ampliacao o quadro fica menor
    que a tela num dos eixos, e crop maior que a entrada e erro de grafo; o `pad` depois devolve a
    tela cheia, e com ela a garantia de que TODO clipe sai 1080x1920, que e o que o `concat -c copy`
    exige. Com ampliacao 1 e foco no centro, `caber` seria letra por letra o FIT: o neutro nao chega
    aqui como dicionario, chega como None (ver construcao.edicao.normalizar_enquadramento).

    Nao e capacidade nova do ffmpeg: `crop` e `zoompan` ja estao em uso no construcao/formatos.py
    (video_paginas, video_mockup) e `crop` tambem no compor.py. Era parametro que nunca foi exposto."""
    if not enq:
        return FIT
    foco = (list(enq.get("foco") or []) + [0.5, 0.5])[:2]
    fx, fy = float(foco[0]), float(foco[1])
    z = float(enq.get("ampliacao") or 1.0)
    modo = (enq.get("modo") or "caber")
    # O NEUTRO VOLTA A SER O FIT aqui tambem, e nao so no documento (que ja grava None no lugar do
    # enquadramento neutro): um timeline.json escrito a mao, ou vindo de um documento de outra versao,
    # nao pode render um clipe com assinatura de "sem imagem" por uma cadeia diferente da de hoje. E
    # uma linha, e o que ela guarda e a promessa de que neutro e indistinguivel de ausente.
    if modo == "caber" and (fx, fy) == (0.5, 0.5) and abs(z - 1.0) < 1e-9:
        return FIT
    return ("scale=%d:%d:force_original_aspect_ratio=%s:flags=lanczos,"
            "crop=min(iw\\,1080):min(ih\\,1920):(iw-ow)*%s:(ih-oh)*%s,"
            "pad=1080:1920:(ow-iw)/2:(oh-ih)/2:black,setsar=1"
            % (int(round(1080 * z)), int(round(1920 * z)),
               "increase" if modo == "encher" else "decrease", _n(fx), _n(fy)))


def _tempo(v):
    u"""setpts mais a volta aos 30 fps, ou nada nenhum quando a velocidade e 1.

    A duracao do bloco NO PROGRAMA nao muda, porque a borda de um bloco e uma palavra: em 0,5x o
    bloco mostra metade do material esticado nos mesmos segundos. Isso sai de graca do `-t` de
    `argumentos_segmento`, que e opcao de SAIDA e por isso mede o tempo DEPOIS do setpts: o ffmpeg le
    exatamente `dur * velocidade` do take e entrega `dur` de clipe. Quando o take nao tem esse
    material o ffmpeg entrega um clipe curto SEM erro, e e por isso que a recusa mora no documento
    (construcao.edicao_operar._cabe_no_take) e nao aqui.

    O segundo `fps=30` nao e enfeite: o setpts remapeia os tempos e deixa o clipe com outra cadencia,
    e o `concat -c copy` que emenda os blocos exige parametros identicos."""
    if v is None or abs(float(v) - 1.0) < 1e-9:
        return []
    return ["setpts=PTS/%s" % _n(v), TRINTA]


def _cor(cor):
    u"""Os quatro ajustes que igualam dois takes de telefones diferentes, ou nada quando e neutra.

    Brilho, contraste e saturacao cabem num `eq` so, e so entram os que saem do neutro. A temperatura
    e o `colortemperature`, que e o nome do filtro no ffmpeg 6.1.1 desta maquina (conferido com
    `ffmpeg -filters`): `colortemp`, o nome da documentacao de versoes novas, NAO existe aqui."""
    if not cor:
        return []
    eq = []
    for chave, campo, neutro in (("brilho", "brightness", 0.0), ("contraste", "contrast", 1.0),
                                 ("saturacao", "saturation", 1.0)):
        v = cor.get(chave)
        if v is not None and abs(float(v) - neutro) > 1e-9:
            eq.append("%s=%s" % (campo, _n(v)))
    saida = ["eq=" + ":".join(eq)] if eq else []
    t = cor.get("temperatura")
    if t is not None and int(t) != 6500:
        saida.append("colortemperature=temperature=%d" % int(t))
    return saida


def cadeia_segmento(seg):
    u"""A cadeia de filtro do bloco, que ate 18/11/2026 era FIXA (fps + tonemap + FIT).

    A ordem tem razao em cada passo. `fps=30` na frente: o take e 60 fps e o tonemap nao precisa ver
    o quadro que vai ser descartado. O tonemap em seguida, porque dele para a frente tudo trabalha em
    bt709. O enquadramento antes do tempo e da cor porque ele e o unico que muda o TAMANHO, e sai
    sempre 1080x1920. A cor por ultimo, para o operador julgar o que vai ver.

    Bloco sem nenhum dos tres campos devolve exatamente a cadeia de antes, letra por letra: no hdr o
    TONEMAP ja termina em format=yuv420p e por isso o format so entra no caminho sem hdr."""
    partes = [TRINTA]
    if seg.get("hdr"):
        partes.append(TONEMAP)
    partes.append(_enquadramento(seg.get("enquadramento")))
    partes += _tempo(seg.get("velocidade"))
    partes += _cor(seg.get("cor"))
    if not seg.get("hdr"):
        partes.append("format=yuv420p")
    return ",".join(partes)


def argumentos_segmento(ff, entrada, seg, saida):
    """Linha do ffmpeg que recorta um trecho do take e o deixa 1080x1920 30 fps.

    Este arquivo e intermediario: o encode final reencoda tudo de novo, entao a qualidade dele nao
    chega no entregavel, so o conteudo. Medido em 08/11/2026 num trecho de 6 s: `preset fast` custava
    30,5 s, metade do custo do trecho inteiro. `ultrafast` custa 2,3 s. O crf vai de 17 para 12 porque
    este arquivo e a ENTRADA do passe final: mais barato de escrever E menos degradado que o de antes.
    O arquivo nao e mais jogado fora: desde 18/11/2026 ele e o cache (ver `plano_do_cache`), e quem
    mexer nos argumentos daqui sobe a VERSAO_CACHE.

    A cadeia de filtro vem do `cadeia_segmento` desde 18/11/2026, porque ela deixou de ser fixa: o
    bloco pode pedir enquadramento, velocidade e cor. O `-t` continua sendo o mesmo `duration` do
    bloco, e nao o material consumido no take: ele e opcao de SAIDA e mede depois do setpts (ver
    `_tempo`)."""
    vf = cadeia_segmento(seg)
    return [ff, "-hide_banner", "-loglevel", "error", "-y", "-ss", _n(seg["start"]), "-i", entrada,
            "-t", _n(seg["duration"]), "-an", "-vf", vf,
            "-threads", nucleos_ffmpeg(),
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "12", "-pix_fmt", "yuv420p",
            "-profile:v", "high", "-level", "4.1", "-g", "60", "-keyint_min", "30",
            "-movflags", "+faststart", saida]


def argumentos_final(ff, mudo, pcm, afilt, vfilt, saida, entradas=None, cadeias=None,
                     fonte_v="[0:v]", entradas_audio=None):
    """Linha do ffmpeg do passe final, que e o que o cliente ve: 1080x1920, 30 fps, h264 high 4.1,
    crf 17, aac 192k, +faststart.

    O preset e `veryfast` desde 08/11/2026, por decisao do operador e com medicao: num criativo de
    41 s este passe caiu de 228,8s para 73,3s, o arquivo ficou MENOR (69,8 para 67,5 MB), PSNR 44,6 dB
    e SSIM 0,9917 entre as duas saidas, e o QA aprovou as duas com os mesmos numeros. PRESET_FINAL
    volta a `medium` quando alguem quiser. O crf 17 nao e botao: e o alvo de qualidade do entregavel.

    `entradas`, `cadeias` e `fonte_v` sao as camadas de PNG do compor.py, que desde 18/11/2026
    entram NESTE filter_complex em vez de virar um arquivo intermediario. O pixel era codificado
    tres vezes para sair um criativo (clipe do trecho, composicao, passe final) e agora e duas.
    Medido em 18/11/2026 na copia do martelinho-04 (caixinha + chip, 43 s, 4 vCPU, libx264),
    alternando os dois caminhos duas vezes na mesma maquina compartilhada: composicao + passe
    final custava 164,6s e 119,0s, contra 125,3s e 93,0s num passe so, 24% e 22% menos. As
    entradas dos PNGs vem DEPOIS do pcm, senao o [1:a] do filtro de audio pega outro stream,
    calado, e o criativo sai com o audio errado sem erro nenhum do ffmpeg.
    Sem camada nenhuma `cadeias` vem vazio e o comando e o mesmo de antes, argumento por argumento.

    `entradas_audio` sao os arquivos da segunda trilha de audio (ver `filtro_audio`), e vem
    DEPOIS das camadas de PNG pela mesma razao que elas vem depois do pcm: o indice de cada
    stream no filter_complex e a ordem das entradas, e inverter as duas faria o `[2:a]` da
    musica cair num PNG, que nao tem audio, e o grafo morreria sem dizer por que. Sem musica
    nenhuma a lista vem vazia e o comando continua o mesmo, argumento por argumento."""
    partes = [afilt] + ([cadeias] if cadeias else []) + ["%s%s[vout]" % (fonte_v, vfilt)]
    return [ff, "-hide_banner", "-loglevel", "error", "-y", "-i", mudo, "-i", pcm] + list(entradas or []) + list(entradas_audio or []) + [
            "-filter_complex", ";".join(partes),
            "-map", "[vout]", "-map", "[aout]",
            "-threads", nucleos_ffmpeg(),
            "-c:v", "libx264", "-preset", os.environ.get("PRESET_FINAL", "veryfast"), "-crf", "17", "-pix_fmt", "yuv420p",
            "-profile:v", "high", "-level", "4.1",
            "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-movflags", "+faststart", "-shortest", saida]


def emendar(ff, clipes, lista, saida):
    """Escreve o concat.txt na ordem dada e devolve a linha do ffmpeg que emenda SEM recodificar.

    `concat` demuxer com `-c copy`: o pixel nao e tocado, so os pacotes sao costurados. E este
    caminho que faz reordenar blocos ser barato. Medido em 18/11/2026 no criativo de referencia
    (13 blocos, 74,3 s, 476 MiB de clipes): a emenda custa 1,5 s, contra 79,5 s para recodificar os
    13 blocos. Exige que todos os clipes tenham os MESMOS parametros de encode, que e justamente o
    que `argumentos_segmento` garante e o que a VERSAO_CACHE protege.

    A ordem das LINHAS e a unica coisa que a reordenacao muda: nenhum arquivo e renomeado nem
    reescrito, porque o nome do clipe e a assinatura do bloco e nao a posicao dele."""
    with io.open(lista, "w", encoding="utf-8") as f:
        f.write("".join("file '%s'\n" % c.replace("\\", "/").replace("'", "'\\''") for c in clipes))
    return [ff, "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0",
            "-i", lista, "-c", "copy", saida]


def emendar_xfade(ff, clipes, duracoes, xf, saida):
    u"""A emenda quando alguma junta CRUZA imagem: um filter_complex em vez do concat demuxer.

    Aqui a emenda deixa de ser stream copy e passa a recodificar, e nao ha como nao: cruzar duas
    imagens e escrever pixel novo. O consolo e que os clipes ja estao normalizados em `ultrafast
    crf 12`, entao e o encode mais barato do pipeline. Medido em 18/11/2026 no criativo
    o criativo de referencia copiado para /tmp (13 blocos, 74,2 s, 4 vCPU, maquina compartilhada com tres
    outros agentes, seis renders alternados): a emenda por copia custa 1,6 s, 1,5 s e 2,5 s, e com
    7 dissolucoes de 0,3 s ela custa 62,8 s, 66,6 s e 67,3 s. No render inteiro isso e 207,5 s
    contra 276,3 s com o cache frio, e 142,4 s contra 197,9 s com ele quente. Nao e de graca, mas
    e uma fracao do passe final e acontece uma vez por render.

    Cada junta e um elo da corrente: `xfade` quando ela cruza, e o filtro `concat` quando ela e
    corte seco ou desfoque. Corte seco no meio de dissolucoes continua corte seco; nada de fade de
    consolacao onde o operador nao pediu.

    O `offset` do xfade e contado no tempo do PRIMEIRO insumo daquele elo, que e a corrente
    acumulada: por isso o acumulador desconta a duracao de cada cruzamento ja feito. Com os blocos
    ja compensados no rabo (ver `segs_efetivos`), o offset cai exatamente no corte nominal.

    `duracoes` sao as duracoes EFETIVAS, as mesmas que foram para o `-t` de cada clipe. Duracao
    nominal aqui poria o offset `dur` antes do corte a cada junta, e o erro acumularia junta a
    junta."""
    entradas, cadeias = [], []
    for i, c in enumerate(clipes):
        entradas += ["-i", c]
        # settb=AVTB em TODA entrada antes de qualquer coisa. Medido em 18/11/2026: o filtro
        # `concat` devolve base de tempo 1/1000000 e a entrada crua chega em 1/15360, e o xfade da
        # junta seguinte morre com "First input link main timebase (1/1000000) do not match the
        # corresponding second input link xfade timebase (1/15360)" e grava um mp4 vazio. Dava
        # exatamente no caso que mais importa, dissolucao e corte seco na mesma emenda.
        cadeias.append("[%d:v]settb=AVTB[n%d]" % (i, i))
    rot, acum = "[n0]", float(duracoes[0])
    for i in range(1, len(clipes)):
        novo = "[v%d]" % i
        t = xf[i - 1] if i - 1 < len(xf) else None
        if t is None:
            cadeias.append("%s[n%d]concat=n=2:v=1:a=0%s" % (rot, i, novo))
            acum += float(duracoes[i])
        else:
            nome, dur = t
            cadeias.append("%s[n%d]xfade=transition=%s:duration=%s:offset=%s%s"
                           % (rot, i, nome, _n(dur), _n(round(acum - dur, 3)), novo))
            acum += float(duracoes[i]) - dur
        rot = novo
    return [ff, "-hide_banner", "-loglevel", "error", "-y"] + entradas + [
            "-filter_complex", ";".join(cadeias), "-map", rot, "-an",
            "-threads", nucleos_ffmpeg(),
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "12", "-pix_fmt", "yuv420p",
            "-profile:v", "high", "-level", "4.1", "-g", "60", "-keyint_min", "30",
            "-movflags", "+faststart", saida]


def plano_da_emenda(ff, clipes, segs, xf, lista, saida):
    u"""A linha do ffmpeg que emenda os clipes, pelo caminho mais barato que serve.

    Sem nenhuma junta que cruze imagem, e o `concat` demuxer com `-c copy` de sempre, argumento por
    argumento: corte seco e desfoque sao o caso de HOJE em todos os criativos da carteira, e eles
    tem de continuar custando 1,5 a 2,5 s. Uma dissolucao numa junta so ja leva a emenda inteira para
    filter_complex, porque o concat demuxer nao sabe cruzar nada."""
    if not any(xf):
        return emendar(ff, clipes, lista, saida)
    return emendar_xfade(ff, clipes, [float(s.get("duration") or 0) for s in segs], xf, saida)


# ---------- o cache dos clipes ----------
_REPO = None


def _achar_repo():
    u"""(construcao.edicao, motor.config) ou (None, None).

    Este script mora no repositorio `skills`, FORA do repo do sistema, e tem de continuar rodando
    sozinho. Mas a assinatura do cache nao pode ser reimplementada aqui: ela e a mesma que o
    documento de edicao grava por clipe (construcao/edicao.py), e se as duas divergirem o editor e
    o render discordam sobre o que mudou, o que e pior do que nao ter cache. Entao o cache existe
    quando o repo esta por perto e nao existe quando nao esta: sem ele o render e o de antes,
    clipe por posicao na pasta de trabalho, tudo recodificado.

    Quem chama de dentro do repo (o criativo_passo e a suite) ja tem o repo no sys.path. Quem chama
    de fora leva AGENTES_RAIZ no ambiente, que o p_renderizar poe. O cwd entra por ultimo porque o
    despachante roda com cwd no repo."""
    try:
        from construcao import edicao
        from motor import config
        return edicao, config
    except Exception:
        pass
    cands = [os.environ.get("AGENTES_RAIZ", "")]   # vazio = cai nos candidatos do cwd, abaixo
    p = os.getcwd()
    for _ in range(8):
        cands.append(p)
        pai = os.path.dirname(p)
        if pai == p: break
        p = pai
    for c in cands:
        if not c or not os.path.exists(os.path.join(c, "construcao", "edicao.py")): continue
        sys.path.insert(0, c)
        try:
            from construcao import edicao
            from motor import config
            return edicao, config
        except Exception:
            sys.path.remove(c)
    return None, None


def _do_repo():
    global _REPO
    if _REPO is None: _REPO = _achar_repo()
    return _REPO


def limites():
    u"""(teto do criativo em bytes, teto global em bytes, piso de disco livre em GB).

    Lidos do ambiente A CADA CHAMADA, nao no import: o despachante e o painel sao processos longos,
    e teto que so muda com reinicio nao serve de botao.

    Os padroes saem da medicao de 18/11/2026 no criativo de referencia (13 blocos, 74,3 s): os
    13 clipes somam 476 MiB (de 33 a 59 MiB cada) e o _render inteiro deu 1073 MiB, dos quais
    623 MiB eram o concat, o resultado.mp4 e o pcm da narracao, que nao sao cache e o render agora
    apaga sozinho. Em conta redonda: UM criativo com cache cheio ocupa ~1,1 GB, e guardar isso para
    uma carteira de N criativos pede N x 1,1 GB so de cache. Num disco de M GB que ja guarda as
    ofertas prontas, N passa de M/1,1 muito antes de a carteira ficar grande: dai os tres numeros.

      CACHE_TETO_MB=700        um jogo completo de clipes (476 MiB) mais uns quatro blocos de
                               historico de revisao (35 a 60 MiB cada). Dois jogos completos nao
                               cabem de proposito: o que vale guardar e o clipe que a revisao NAO
                               mexeu, e esse ja esta no jogo de agora.
      CACHE_TETO_GLOBAL_GB=8   8 GB dao uns 17 criativos com cache de clipes cheio (8 / 0,47 GB),
                               bem mais do que os que estao em revisao ao mesmo tempo, e cabem de
                               sobra no que resta de um disco cujo maior inquilino e o material das
                               ofertas, nao o cache. A carteira INTEIRA com cache nao caberia: e por
                               isso que existe teto em vez de cache livre.
      CACHE_MIN_LIVRE_GB=20    ACIMA dos APERTO_GB=15 do manutencao/limpar.py, que e o ponto em que
                               a limpeza diaria volta aos prazos curtos e comeca a apagar historico
                               de verdade. O cache e conveniencia: ele desiste antes de o sistema
                               ter de pagar com historico."""
    mb = float(os.environ.get("CACHE_TETO_MB", "700"))
    gb = float(os.environ.get("CACHE_TETO_GLOBAL_GB", "8"))
    piso = float(os.environ.get("CACHE_MIN_LIVRE_GB", "20"))
    return int(mb * 1024 * 1024), int(gb * 1024 * 1024 * 1024), piso


def cache_de(trabalho):
    u"""A pasta de cache dentro da pasta de trabalho do render (<criativo>/_render/_cache)."""
    return os.path.join(trabalho, PASTA_CACHE)


def nome_do_clipe(assinatura):
    u"""O nome do arquivo e a assinatura, nao a posicao do bloco.

    Com nome por posicao, reordenar os 13 blocos obrigaria a renomear 13 arquivos em cadeia (e no
    meio do caminho um nome sempre colide com o de outro), ou a guardar um de-para no indice. Com
    nome por assinatura, reordenar nao toca em um byte: muda so a ORDEM das linhas do concat.txt.
    Doze hexa do sha1 bastam: um criativo tem 13 a 20 blocos e cada criativo tem a pasta dele."""
    return "clip-%s.mp4" % assinatura[:12]


def assinatura_do_segmento(seg):
    u"""A assinatura de um bloco da timeline, pela MESMA funcao que o documento de edicao usa.

    Nao reimplementada aqui de proposito: e `construcao.edicao.assinatura`. O arredondamento em duas
    casas e o do documento (edicao._trilha_video grava dur e fonte_de arredondados), e sem ele o
    render e o editor chegariam a assinaturas diferentes para o mesmo bloco. Devolve None quando o
    repo nao esta por perto, e ai nao ha cache.

    Os tres campos de imagem do bloco entram pelo `imagem_do_segmento`, que tambem e do documento:
    sem eles o cache serviria um clipe de cor antiga para um bloco de cor nova e o nome do arquivo
    continuaria batendo, o que e pior do que nao ter cache. A VERSAO_CACHE subiu por isso."""
    ed, _cfg = _do_repo()
    if ed is None: return None
    return ed.assinatura(seg.get("path"), round(float(seg.get("start") or 0), 2),
                         round(float(seg.get("duration") or 0), 2), bool(seg.get("hdr")),
                         ed.imagem_do_segmento(seg))


def ler_indice(cache):
    u"""O indice do cache, ou um indice vazio quando ele nao existe, nao e json ou e de outra versao.

    Indice ilegivel nao derruba o render: vira cache vazio e tudo e recodificado, que e o que
    acontecia todo dia antes deste conserto. Perder tempo e aceitavel, perder o render nao."""
    try:
        with io.open(os.path.join(cache, INDICE_CACHE), encoding="utf-8") as f:
            d = json.load(f)
        if int(d.get("versao") or 0) != VERSAO_CACHE: return {"versao": VERSAO_CACHE, "itens": {}}
        itens = d.get("itens")
        return {"versao": VERSAO_CACHE, "itens": itens if isinstance(itens, dict) else {}}
    except Exception:
        return {"versao": VERSAO_CACHE, "itens": {}}


def gravar_indice(cache, ind):
    os.makedirs(cache, exist_ok=True)
    ind = {"versao": VERSAO_CACHE, "quando": time.strftime("%Y-%m-%d %H:%M"),
           "itens": ind.get("itens") or {}}
    with io.open(os.path.join(cache, INDICE_CACHE), "w", encoding="utf-8") as f:
        f.write(json.dumps(ind, ensure_ascii=False, indent=1))


def tamanho_do_cache(cd=None):
    u"""Bytes guardados: do cache de UM criativo (cd = a pasta do criativo) ou de todos (cd=None).

    O global soma as pastas que casam com <OFERTAS_DIR>/*/[*/]Criativos/*/_render/_cache. Nao e
    os.walk na raiz das ofertas de proposito: lá esta o material de TODAS as ofertas (entregaveis,
    mockups, paginas), ordens de grandeza mais arquivo do que os caches, e varrer tudo para somar o
    cache custaria mais do que o cache economiza."""
    if cd is not None:
        return _bytes_da_pasta(cache_de(os.path.join(cd, "_render")))
    return sum(_bytes_da_pasta(c) for c in _caches_do_disco())


def _bytes_da_pasta(p):
    try:
        return sum(os.path.getsize(os.path.join(r, a)) for r, _d, arqs in os.walk(p) for a in arqs)
    except OSError:
        return 0


def _caches_do_disco():
    _ed, cfg = _do_repo()
    if cfg is None: return []
    raiz = cfg.OFERTAS_DIR
    achados = []
    for prof in (("*",), ("*", "*")):            # ofertas/<oferta>/ e ofertas/CONSTRUCAO/<oferta>/
        achados += glob.glob(os.path.join(raiz, *(prof + ("Criativos", "*", "_render", PASTA_CACHE))))
    return sorted(set(achados))


def limpar_cache(cd):
    u"""Apaga o cache de clipes de UM criativo (cd = a pasta dele) e so ele.

    O resto do criativo (final.mp4, timeline, narracao, quadros/ do inventario) fica de pe: clipe de
    bloco e sempre regeravel a partir do take, o criativo nao. Devolve os bytes liberados."""
    c = cache_de(os.path.join(cd, "_render"))
    b = _bytes_da_pasta(c)
    shutil.rmtree(c, ignore_errors=True)
    return b


def plano_do_cache(trabalho, segs, cache):
    u"""Decide bloco a bloco se o clipe que ja existe serve, e devolve (itens, indice).

    Cada item e {"i", "seg", "assinatura", "arquivo", "reaproveita"}. Reaproveita quando a
    assinatura esta no indice E o arquivo esta no disco; qualquer diferenca nas duas pontas
    recodifica SO aquele bloco.

    A chave e a assinatura, nunca o numero do bloco: reordenar muda a posicao de todos os 13 e nao
    muda o conteudo de nenhum. O arquivo tambem se chama pela assinatura (ver `nome_do_clipe`).

    Entrada no indice cujo arquivo desapareceu do disco sai do indice aqui: o bloco e recodificado em
    vez de dar erro no concat, que e onde a falta apareceria, 80 s depois e sem dizer qual bloco.

    Dois blocos podem ter a MESMA assinatura (allow_repeats com a mesma janela do mesmo take): o
    segundo aponta para o mesmo arquivo e nao e recodificado em cima do primeiro.

    `cache=None` e o caminho de antes deste conserto: clip_NN.mp4 por posicao na pasta de trabalho,
    todos recodificados."""
    if cache is None:
        return ([{"i": i, "seg": s, "assinatura": None, "reaproveita": False,
                  "arquivo": os.path.join(trabalho, "clip_%02d.mp4" % i)}
                 for i, s in enumerate(segs, 1)], {})
    ind = ler_indice(cache)
    itens, prontos = [], set()
    for a in list(ind["itens"]):
        nome = (ind["itens"][a] or {}).get("arquivo") or nome_do_clipe(a)
        if not os.path.exists(os.path.join(cache, nome)): ind["itens"].pop(a)
    for i, s in enumerate(segs, 1):
        a = assinatura_do_segmento(s)
        arq = os.path.join(cache, nome_do_clipe(a))
        itens.append({"i": i, "seg": s, "assinatura": a, "arquivo": arq,
                      "reaproveita": a in ind["itens"] or a in prontos})
        prontos.add(a)
    return itens, ind


def _guardar_cache(cache, ind, agora, teto, teto_global):
    u"""Fecha o cache depois do render: carimba o uso dos clipes de agora, joga fora o orfao, apara
    pelo teto do criativo e pelo teto global, e grava o indice.

    Descarte pelo TEMPO DE ULTIMO USO, do mais antigo para o mais novo. O clipe que este render usou
    nunca e descartado: o teto governa o que FICA entre renders, e estourar o teto nao pode quebrar
    um render em curso. Criativo cujo jogo de clipes sozinho passa do teto fica acima dele ate a
    proxima revisao, de propria.

    Arquivo que esta na pasta e nao esta no indice e orfao de um render que morreu no meio: ele
    ocupa disco e nenhum descarte o alcanca, porque o descarte le o indice."""
    agora_t = time.time()
    for a in agora:
        try:
            ind["itens"][a] = {"arquivo": nome_do_clipe(a), "usado": agora_t,
                               "bytes": os.path.getsize(os.path.join(cache, nome_do_clipe(a)))}
        except OSError:
            ind["itens"].pop(a, None)
    nomes = set((v or {}).get("arquivo") or nome_do_clipe(a) for a, v in ind["itens"].items())
    for f in os.listdir(cache):
        if f != INDICE_CACHE and f not in nomes:
            try: os.remove(os.path.join(cache, f))
            except OSError: pass
    velhos = sorted((v for v in ((a, ind["itens"][a]) for a in ind["itens"]) if v[0] not in agora),
                    key=lambda v: (v[1] or {}).get("usado") or 0)
    total = _bytes_da_pasta(cache)
    for a, v in velhos:
        if total <= teto: break
        nome = (v or {}).get("arquivo") or nome_do_clipe(a)
        try: total -= os.path.getsize(os.path.join(cache, nome))
        except OSError: pass
        try: os.remove(os.path.join(cache, nome))
        except OSError: pass
        ind["itens"].pop(a, None)
    gravar_indice(cache, ind)
    _aparar_global(cache, teto_global)


def _aparar_global(poupar, teto_global):
    u"""O teto global, por cima do teto de cada criativo: sem ele, 17 criativos dentro do teto
    somariam 11 GB e o disco nao tem isso de sobra. Descarta do mais antigo para o mais novo, entre
    TODOS os criativos, e nao toca no cache que acabou de ser usado (`poupar`)."""
    caches = [c for c in _caches_do_disco() if os.path.abspath(c) != os.path.abspath(poupar)]
    total = sum(_bytes_da_pasta(c) for c in caches) + _bytes_da_pasta(poupar)
    if total <= teto_global: return
    fila = []
    for c in caches:
        ind = ler_indice(c)
        for a, v in (ind["itens"] or {}).items():
            fila.append(((v or {}).get("usado") or 0, c, a, (v or {}).get("arquivo") or nome_do_clipe(a)))
    for _usado, c, a, nome in sorted(fila):
        if total <= teto_global: break
        p = os.path.join(c, nome)
        try: total -= os.path.getsize(p)
        except OSError: pass
        try: os.remove(p)
        except OSError: pass
        ind = ler_indice(c); ind["itens"].pop(a, None); gravar_indice(c, ind)


def fonte(destino):
    """Copia as fontes para <destino>/fonts (todas as de assets/fonts e a Impact do Windows quando existe) e devolve
    o nome que substitui 'Impact' no .ass: a própria Impact no Windows, Anton no Linux."""
    os.makedirs(destino, exist_ok=True)
    for f in (ASSETS / "fonts").glob("*.ttf"): shutil.copy(f, os.path.join(destino, f.name))
    # So no Windows: no Linux "C:/Windows/Fonts/impact.ttf" e um caminho RELATIVO, resolvido contra o
    # diretorio de trabalho, e o Path.exists() levanta PermissionError (e nao False) quando a pasta
    # "C:" cai em lugar sem leitura. O despachante roda com cwd no repo e nunca viu isso; chamar o
    # script na mao de outro diretorio via o render morrer antes do primeiro trecho.
    impact = Path(os.environ.get("WINDIR", "C:/Windows")) / "Fonts" / "impact.ttf"
    if os.name == "nt" and impact.exists():
        shutil.copy(impact, os.path.join(destino, "impact.ttf")); return "Impact"
    return "Anton" if (ASSETS / "fonts" / "Anton-Regular.ttf").exists() else "Impact"


def renderizar(takes, timeline, narracao, legendas, saida, trabalho=None, composicao=None,
               transcricao=None):
    """Renderiza e SEMPRE imprime o relatorio de fases, inclusive quando o ffmpeg morre no meio.

    O relatorio existe para dizer onde o tempo foi, e e no render que travou ou demorou demais que
    isso mais importa. Imprimir so no fim do caminho feliz jogava fora justamente a medicao que
    interessa. Achado da revisao de 08/11/2026."""
    fases = []
    try:
        return _renderizar(takes, timeline, narracao, legendas, saida, trabalho, composicao,
                           transcricao, fases)
    finally:
        print(relatorio_fases(fases))


def _cache_do_render(trabalho):
    u"""A pasta de cache deste render, ou None quando nao ha cache.

    Duas razoes para nao haver: sem o repo por perto nao ha a assinatura do documento de edicao
    (ver `_achar_repo`), e com o disco abaixo do piso o cache NAO cresce, e ainda limpa o que ja
    tinha guardado. O piso usa o motor.config.livre_gb, que nunca levanta: caminho ilegivel devolve
    DESCONHECIDO_GB (1e6) e cai em folga, porque nao saber o espaco nao pode ser motivo de parar."""
    ed, cfg = _do_repo()
    c = cache_de(trabalho)
    if ed is None or cfg is None:
        print(u"CACHE: desligado (sem o repo por perto para a assinatura do documento de edição)")
        return None
    livre = cfg.livre_gb(trabalho)
    piso = limites()[2]
    if livre < piso:
        liberado = _bytes_da_pasta(c)
        shutil.rmtree(c, ignore_errors=True)
        print(u"CACHE: desligado (disco com %.1f GB livres, piso %.1f GB; liberados %.0f MB)"
              % (livre, piso, liberado / 1024.0 / 1024.0))
        return None
    os.makedirs(c, exist_ok=True)
    return c


def _renderizar(takes, timeline, narracao, legendas, saida, trabalho, composicao,
                transcricao, fases):
    ff = ffmpeg()
    for p in (takes, timeline, narracao, legendas):
        if not os.path.exists(p): sys.exit("entrada obrigatória não encontrada: " + p)
    cfg = json.load(io.open(timeline, encoding="utf-8"))
    segs = cfg.get("segments") or []
    if not segs: sys.exit("a timeline não contém segmentos")
    vistos = {}
    for s in segs: vistos[s["path"].lower()] = vistos.get(s["path"].lower(), 0) + 1
    rep = [k for k, n in vistos.items() if n > 1]
    if rep and not cfg.get("allow_repeats"): sys.exit("a timeline repete takes: " + ", ".join(rep))
    # ANTES de qualquer trabalho: transicao invalida reprovada aqui custa nada, e reprovada pelo
    # ffmpeg custa os 13 clipes ja codificados e uma mensagem que nao diz qual junta era
    xf, erros_trans = conferir_transicoes(segs, cfg.get("transicoes") or [])
    if erros_trans: sys.exit("; ".join(erros_trans))
    if any(xf):
        print(u"TRANSIÇÕES: %d juntas cruzam imagem (%s); a emenda recodifica"
              % (sum(1 for x in xf if x),
                 ", ".join("%d:%s %s s" % (i + 1, x[0], _n(x[1]))
                           for i, x in enumerate(xf) if x)))
    # ANTES de qualquer encode, pela mesma razao do `conferir_transicoes`: musica que nao existe
    # reprovada aqui custa nada. A transcricao e lida por ser onde a fala esta, e sem ela a trilha
    # que pede para abaixar sob a voz e recusada em vez de sair por cima dela em silencio.
    base_cfg = os.path.dirname(os.path.abspath(timeline))
    tr_doc = {}
    tr_json = transcricao or os.path.join(base_cfg, "transcricao.json")
    if os.path.exists(tr_json):
        try:
            tr_doc = json.load(io.open(tr_json, encoding="utf-8")) or {}
        except Exception as ex:
            print(u"AVISO: não consegui ler a transcrição %s (%s)" % (tr_json, ex))
    trilhas_audio, erros_audio = conferir_musica(cfg, base_cfg, tr_doc)
    if erros_audio: sys.exit("; ".join(erros_audio))
    janelas_fala = janelas_de_fala(tr_doc) if any(t["abaixar"] for t in trilhas_audio) else None
    if trilhas_audio:
        print(u"ÁUDIO: %d trilha(s) além da narração (%s); a narração continua sendo o eixo "
              u"(amix duration=first)"
              % (len(trilhas_audio), ", ".join(u"%s %s a %s" % (t["papel"],
                                                                os.path.basename(t["arquivo"]),
                                                                _n(t["volume"]))
                                               for t in trilhas_audio)))
    # daqui para baixo o render trabalha com as duracoes EFETIVAS: e o que entra no clipe, no `-t`
    # e na assinatura do cache. As nominais ficam no timeline.json, que e o eixo do audio.
    segs = segs_efetivos(segs, xf)
    trabalho = trabalho or tempfile.mkdtemp(prefix="criativo_")
    os.makedirs(trabalho, exist_ok=True)
    pcm = os.path.join(trabalho, "narracao_pcm.wav"); mudo = os.path.join(trabalho, "video_sem_audio.mp4"); tmp = os.path.join(trabalho, "resultado.mp4")
    _t = time.time()
    nome_fonte = fonte(os.path.join(trabalho, "fonts"))
    ass = io.open(legendas, encoding="utf-8-sig").read()
    if nome_fonte != "Impact": ass = re.sub(r"^(Style: [^,]*,)Impact,", r"\1%s," % nome_fonte, ass, flags=re.M)
    io.open(os.path.join(trabalho, "legendas.ass"), "w", encoding="utf-8-sig").write(ass)
    rodar([ff, "-hide_banner", "-loglevel", "error", "-y", "-i", narracao, "-map", "0:a:0", "-c:a", "pcm_s16le", "-ar", "44100", "-ac", "2", pcm], "falha ao preparar a narração PCM")
    fases.append((u"preparo", time.time() - _t))
    for i, s in enumerate(segs, 1):
        # antes de assinar: assinatura de um tempo negativo e assinatura valida de um render que vai
        # morrer, e ela ficaria guardada no indice apontando para um arquivo que nunca existiu
        if float(s["duration"]) <= 0 or float(s["start"]) < 0: sys.exit("tempo inválido no segmento %d" % i)
        if not os.path.exists(os.path.join(takes, s["path"])):
            sys.exit("take não encontrado no segmento %d: %s" % (i, os.path.join(takes, s["path"])))
    cache = _cache_do_render(trabalho)
    itens, ind = plano_do_cache(trabalho, segs, cache)
    clipes, recod = [], []
    for it in itens:
        clipes.append(it["arquivo"])
        if it["reaproveita"]: continue
        recod.append(it["i"])
        _fase(fases, u"trecho-%02d" % it["i"], rodar,
              argumentos_segmento(ff, os.path.join(takes, it["seg"]["path"]), it["seg"], it["arquivo"]),
              "falha ao renderizar o segmento %d (%s)" % (it["i"], it["seg"]["path"]))
    if cache:
        # o carimbo e o descarte vem ANTES da emenda: o concat le os arquivos, e um descarte que
        # apagasse um clipe desta lista apareceria como "falha ao concatenar", sem dizer o motivo
        _fase(fases, u"cache", _guardar_cache, cache, ind, set(i["assinatura"] for i in itens),
              limites()[0], limites()[1])
        print(u"CACHE: %d reaproveitados, %d recodificados (%s), %.0f MB guardados"
              % (len(itens) - len(recod), len(recod),
                 ", ".join(str(n) for n in recod) or u"nenhum", _bytes_da_pasta(cache) / 1024.0 / 1024.0))
    else:
        print(u"CACHE: desligado, %d recodificados" % len(recod))
    _fase(fases, u"concat" if not any(xf) else u"emenda-xfade", rodar,
          plano_da_emenda(ff, clipes, segs, xf, os.path.join(trabalho, "concat.txt"), mudo),
          "falha ao emendar os takes")
    entradas_cam, cadeias_cam, fonte_v = [], "", "[0:v]"
    if composicao and os.path.exists(composicao):
        # formatos e elementos (caixinha, tela verde, tela dividida, chip) entram aqui, antes das legendas
        import compor
        comp = json.load(io.open(composicao, encoding="utf-8"))
        if comp.get("camadas"):
            # o rabo de camadas de PNG nao vira mais arquivo: a cadeia de overlay vai para o
            # filter_complex do passe final, e com ela desaparece um encode do video inteiro que
            # era reencodado em seguida. Na copia do martelinho-04 (caixinha + chip, 43 s) a soma
            # da composicao com o passe final caiu de 164,6s para 125,3s, e de 119,0s para 93,0s na
            # repeticao, medido em 18/11/2026. O que precisa de filtro proprio com
            # outro video de entrada (fundo, pip, dividida, moldura, noticia) continua no compor.
            proprias, no_final = compor.camadas_para_o_final(comp)
            if proprias:
                composto = os.path.join(trabalho, "video_composto.mp4")
                _fase(fases, u"composicao", compor.aplicar, mudo, composto, {"camadas": proprias},
                      os.path.join(trabalho, "compor")); mudo = composto
            if no_final:
                itens_png = _fase(fases, u"camadas-png", compor.itens_png, no_final, os.path.join(trabalho, "compor"))
                entradas_cam, cadeias_cam, fonte_v = compor.filtro_png(itens_png, "[0:v]", 2, "[vcomp]")
    # a composicao entregava um arquivo yuv420p ao passe final; com a cadeia de overlay aqui dentro,
    # o grafo sai do overlay num formato com alfa e o gblur, o subtitles e o fade passam a trabalhar
    # nele. Devolver yuv420p na saida do overlay e o que o arquivo intermediario fazia de graca:
    # 16,3s contra 14,0s na fatia de 6 s usada para medir, em 18/11/2026.
    pre_v = "format=yuv420p," if cadeias_cam else ""
    vfilt = filtro_video(cfg, pre_v)
    # o indice da primeira trilha de musica e o primeiro stream livre: [0] o video, [1] a
    # narracao e [2..] os PNGs das camadas, quando ha camadas
    entradas_aud, afilt = filtro_audio(trilhas_audio, janelas_fala,
                                       2 + entradas_cam.count("-i"))
    antes = os.getcwd(); os.chdir(trabalho)   # subtitles= e fontsdir= relativos, como no .ps1
    try:
        _fase(fases, u"final", rodar,
              argumentos_final(ff, mudo, pcm, afilt, vfilt, tmp, entradas_cam, cadeias_cam,
                               fonte_v, entradas_aud), "falha na renderização final")
    finally:
        # voltar para um cwd que nao da mais para entrar nao pode jogar fora o render inteiro.
        # Medido em 18/11/2026: chamado com cwd em /root (o render roda como `agentes`, que nao le
        # /root), o os.chdir(antes) levantava PermissionError DEPOIS do passe final, e 259 s de
        # trabalho pronto iam embora sem o final.mp4 ser copiado uma unica vez. Nenhum caminho
        # daqui para baixo e relativo: o cwd nao importa mais.
        try: os.chdir(antes)
        except OSError as ex: print(u"AVISO: não consegui voltar para %s (%s); o render segue" % (antes, ex))
    os.makedirs(os.path.dirname(os.path.abspath(saida)) or ".", exist_ok=True)
    shutil.copy(tmp, saida)
    # os dois maiores arquivos da pasta de trabalho, e nenhum dos dois e cache: medido em 18/11/2026
    # no criativo de referencia, 499 MiB o concat e 110 MiB o resultado, de um _render de
    # 1073 MiB. O resultado.mp4 e copia byte a byte do final.mp4 que acabou de ser gravado, e o
    # video_sem_audio.mp4 se refaz em 1,5 s com `-c copy` a partir dos clipes do cache. Antes disto
    # quem apagava era o p_validar, apagando o cache junto.
    for p in (tmp, mudo, os.path.join(trabalho, "video_composto.mp4")):
        try: os.remove(p)
        except OSError: pass
    return saida


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--takes", required=True); ap.add_argument("--timeline", required=True); ap.add_argument("--narracao", required=True)
    ap.add_argument("--legendas", required=True); ap.add_argument("--saida", required=True); ap.add_argument("--trabalho"); ap.add_argument("--composicao")
    ap.add_argument("--transcricao")   # so para a musica abaixar sob a fala; o padrao e a do criativo
    a = ap.parse_args()
    print(renderizar(a.takes, a.timeline, a.narracao, a.legendas, a.saida, a.trabalho, a.composicao,
                     a.transcricao))


if __name__ == "__main__":
    main()
