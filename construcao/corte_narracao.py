# -*- coding: utf-8 -*-
u"""Encurtar um criativo: tirar PALAVRAS da narracao, e deixar imagem e legenda seguirem sozinhas.

O FATO QUE GOVERNA TUDO: o eixo do tempo e o audio da narracao, e ele e indivisivel. O
`timeline_calc.montar` tira a duracao de cada trecho de onde a ultima palavra dele termina
(`cortes[i] = palavras[ate_palavra-1]["end"]`) e o `legendas.ass` sai da MESMA fonte, alinhado
palavra a palavra. Video e legenda compartilham um eixo so, e o eixo e a fala.

Por isso:

  - nao existe "tirar 2 segundos de imagem". A imagem anda com a palavra, entao tirar imagem sem
    tirar fala desloca tudo o que vem adiante. O pedido de cortar so o video e RECUSADO (MSG_EIXO),
    porque o programa ficaria mais curto que a narracao e o `-shortest` do passe final cortaria a
    fala, em silencio, no fim do video.
  - a unidade e a palavra INTEIRA. Intervalo em segundos e aceito, porque e assim que o operador
    ve na tela, mas e convertido para palavra, e um instante que cai dentro de uma palavra e
    recusado em vez de arredondado. Esses segundos sao contados no PROGRAMA, o mesmo eixo da
    transcricao; o `cortes_de_programa` do documento de edicao traz `clipe` junto com de/ate, entao
    quem converter de la soma o inicio daquele clipe no programa antes de chamar aqui.

O que esta peca faz, de uma vez, para o eixo nunca ficar meio reescrito:

  1. remonta o narracao_limpa.wav sem os trechos removidos (atrim + concat), guardando o anterior
     como narracao_limpa-vK.wav;
  2. reescreve a transcricao.json no eixo novo (este e o arquivo que governa legenda, cortes,
     hook_fim e duracao total: errado ali, tudo desanda em silencio);
  3. renumera os `ate_palavra` do casamento.json e tira o trecho que ficou sem palavra;
  4. APAGA o timeline.json (guardado como timeline-vK.json). O `conferir_timeline` so le o
     casamento quando a timeline nao existe ("timeline que ja existe manda"), entao deixar a velha
     no disco entregaria um video com as duracoes do eixo antigo.

Dali em diante o fluxo revisar-criativo roda sem alteracao: `legendas` regera o .ass do eixo novo,
`renderizar` recalcula a timeline do casamento, `validar` fotografa.

O QUE ESTA PECA NAO MEXE: a copy.txt. Ela e conteudo aprovado, e o gerar_legendas alinha copy com
transcricao por difflib, entao a frase removida do audio continuando na copy volta como bloco de
0,05 s por palavra na juncao. Quem chama recebe `texto_removido` e `aviso` justamente para tirar a
frase da copy (ou pedir ao operador) antes de regerar a legenda.

A juncao do audio segue o limpar_respiros.py, que e o unico outro codigo do sistema que corta este
wav: guarda GUARDA de silencio de cada lado do corte (os 25 ms do `--guarda-ms`, que e a margem
preservada antes do ataque da palavra seguinte) e poe uma rampa de FADE (os 6 ms do `--fade-ms`) nas
duas bordas. A guarda nunca entra na palavra vizinha nem deixa pedaco da palavra removida no ar: ela
so aproveita o silencio que ja existia ali.

MEDIDO em 18/11/2026, no criativo de referencia (232 palavras, 74,17 s),
tirando 10 palavras do meio ("voltaje en la toma con el aparato conectado, despues revisa", de 32,68
a 35,48 s):

  - o wav foi de 74,1719 s a 71,3719 s, com 0,0 ms de erro contra o esperado: o atrim corta em
    amostra, e uma amostra a 44,1 kHz e 23 us;
  - o maior salto entre amostras vizinhas na juncao e 149 COM a rampa de 6 ms, contra 992 na mesma
    juncao SEM rampa e 7054 no maior salto do corpo do audio (pico do sinal: 30705). Com a rampa a
    juncao cai em zero (...16, 10, 5, 0, 1, 2, 1...), que e o que tira o estalo;
  - as 99 palavras antes do corte ficaram com os tempos identicos e as 123 seguintes deslocaram com
    erro 0,0 ms.
"""
from __future__ import unicode_literals
import os
import shutil
import subprocess

from construcao import criativos as C
from construcao import timeline_calc as TC

GUARDA = 0.025      # silencio preservado de cada lado do corte: o --guarda-ms do limpar_respiros
FADE = 0.006        # rampa nas bordas do corte: o --fade-ms do limpar_respiros
TOL_PALAVRA = 0.05  # segundo a menos de TOL_PALAVRA de uma borda de palavra E aquela borda: a
                    # transcricao e a timeline gravam tempo em 2 casas e o painel mostra em 1, entao
                    # abaixo disso nao ha pedido, ha arredondamento. Em palavra curta a janela de
                    # "meio da palavra" encolhe junto (FATIA_MEIO) para uma palavra inteira nunca
                    # caber dentro da tolerancia.
FATIA_MEIO = 0.4    # a tolerancia nunca passa de 40% da palavra, de cada lado. Medido no criativo
                    # o criativo de referencia: palavra mais curta 0,040 s, mediana 0,260 s. Sem este teto,
                    # os 50 ms engoliriam a palavra de 40 ms inteira e "meio da palavra" nunca
                    # existiria para ela; com ele, ainda sobram 8 ms de meio naquela palavra.

MSG_EIXO = (u"não existe cortar só o vídeo: o eixo do tempo é o áudio da narração, e imagem e "
            u"legenda andam com a palavra. Tirar imagem sem tirar fala desloca tudo o que vem "
            u"adiante, deixa o programa mais curto que a narração e o -shortest do passe final "
            u"corta a fala no fim. Encurtar o criativo é remover palavras.")

NOMES_V = (u"narracao_limpa-v%d.wav", u"transcricao-v%d.json", u"casamento-v%d.json",
           u"timeline-v%d.json")


class Recusado(Exception):
    u"""O corte mente sobre o eixo, ou o criativo nao tem de onde cortar. Nada foi gravado.

    E o canal unico de erro desta peca, inclusive para falha do ffmpeg: a remontagem acontece antes
    de qualquer arquivo ser movido, entao em todos os casos a garantia e a mesma, o criativo fica
    como estava. Excecao propria, e nao a do `edicao`, para cortar sem o documento de edicao
    carregado (e porque aquele modulo tem outro dono)."""


# ---------- leitura ----------
def _entradas(casamento):
    if isinstance(casamento, dict):
        return casamento.get(u"segments") or casamento.get(u"trechos") or []
    return casamento or []


def _duracao(wav):
    u"""Duracao do audio pelo ffprobe. 0.0 quando o arquivo nao serve, e quem chama recusa."""
    try:
        p = subprocess.run([u"ffprobe", u"-v", u"error", u"-show_entries", u"format=duration",
                            u"-of", u"default=nw=1:nk=1", wav], capture_output=True, text=True)
        return float((p.stdout or u"0").strip() or 0)
    except (OSError, ValueError):
        return 0.0


# ---------- os intervalos ----------
def _tol(w):
    return min(TOL_PALAVRA, max(0.0, float(w[u"end"]) - float(w[u"start"])) * FATIA_MEIO)


def _palavra_em(palavras, t, inicio, i):
    u"""O indice (1 em diante) da palavra em que o segundo `t` encosta.

    `inicio` True: `t` abre o corte, e encosta na palavra que comeca ali (ou na seguinte, se `t`
    cair no silencio). False: `t` fecha o corte, e encosta na palavra que acaba ali (ou na
    anterior). `t` DENTRO de uma palavra e recusa, nao arredondamento."""
    if t is None:
        raise Recusado(u"intervalo %d: diga de_palavra/ate_palavra, ou de/ate em segundos" % i)
    try:
        t = float(t)
    except (TypeError, ValueError):
        raise Recusado(u"intervalo %d: %r não é um segundo nem um número de palavra" % (i, t))
    for j, w in enumerate(palavras, 1):
        s, e, g = float(w[u"start"]), float(w[u"end"]), _tol(w)
        if s + g < t < e - g:
            raise Recusado(u"intervalo %d: %.2f s cai no meio da palavra %d (\"%s\", de %.2f s a "
                           u"%.2f s). A unidade do eixo é a palavra inteira: diga de_palavra e "
                           u"ate_palavra, ou um segundo que caia na borda de uma palavra."
                           % (i, t, j, w.get(u"word"), s, e))
    if inicio:
        for j, w in enumerate(palavras, 1):
            if float(w[u"start"]) >= t - _tol(w):
                return j
        raise Recusado(u"intervalo %d: %.2f s está depois da última palavra da narração" % (i, t))
    for j in range(len(palavras), 0, -1):
        if float(palavras[j - 1][u"end"]) <= t + _tol(palavras[j - 1]):
            return j
    raise Recusado(u"intervalo %d: %.2f s está antes da primeira palavra da narração" % (i, t))


def _inteiro(v, i, campo):
    try:
        return int(v)
    except (TypeError, ValueError):
        raise Recusado(u"intervalo %d: %s vale %r, e tem de ser o número de uma palavra" % (i, campo, v))


def _normalizar(intervalos, palavras):
    u"""Os intervalos como pares (de, ate) de palavra, 1 em diante, inclusivos. Recusa aqui, antes
    de qualquer arquivo: e esta funcao que guarda o eixo."""
    n = len(palavras)
    if not n:
        raise Recusado(u"a transcrição não tem palavras: não há eixo de onde cortar")
    if not intervalos:
        raise Recusado(u"nenhum intervalo para cortar")
    pares = []
    for i, x in enumerate(intervalos, 1):
        if isinstance(x, (list, tuple)):
            x = {u"de_palavra": x[0], u"ate_palavra": x[1]}
        if not isinstance(x, dict):
            raise Recusado(u"intervalo %d: %r não é um intervalo" % (i, x))
        if x.get(u"so_video") or x.get(u"video_apenas") or (u"audio" in x and not x[u"audio"]):
            raise Recusado(MSG_EIXO)
        if x.get(u"de_palavra") is not None or x.get(u"ate_palavra") is not None:
            de = _inteiro(x.get(u"de_palavra"), i, u"de_palavra")
            ate = _inteiro(x.get(u"ate_palavra"), i, u"ate_palavra")
        else:
            de = _palavra_em(palavras, x.get(u"de"), True, i)
            ate = _palavra_em(palavras, x.get(u"ate"), False, i)
        if de < 1 or ate > n:
            raise Recusado(u"intervalo %d: vai da palavra %d à %d, e a narração tem %d palavras"
                           % (i, de, ate, n))
        if ate < de:
            raise Recusado(u"intervalo %d: vai da palavra %d à %d, de trás para frente" % (i, de, ate))
        pares.append((de, ate))
    for i in range(1, len(pares)):
        if pares[i][0] <= pares[i - 1][1]:
            if pares[i][0] < pares[i - 1][0]:
                raise Recusado(u"os intervalos estão fora de ordem: o %d começa na palavra %d e o "
                               u"%d já começava na %d. Eles entram na ordem da narração."
                               % (i + 1, pares[i][0], i, pares[i - 1][0]))
            raise Recusado(u"os intervalos %d e %d se sobrepõem na palavra %d: cada palavra sai uma "
                           u"vez só" % (i, i + 1, pares[i][0]))
    if sum(a - d + 1 for d, a in pares) >= n:
        raise Recusado(u"o corte deixaria o programa sem nenhuma palavra: são %d palavras na "
                       u"narração e o pedido tira todas" % n)
    return pares


# ---------- o audio ----------
def _janelas(palavras, pares, total):
    u"""Os trechos de audio a remover, em segundos.

    A borda nunca entra na palavra vizinha nem deixa pedaco da palavra removida no ar: a guarda so
    aproveita o silencio que existia entre as duas palavras. Quando nao ha silencio (o whisper
    devolve fim igual ao inicio seguinte, que e o comum em fala corrida) o corte encosta na borda e
    quem cuida do estalo e a rampa de FADE."""
    n = len(palavras)
    out = []
    for de, ate in pares:
        a = float(palavras[de - 1][u"start"])
        b = float(palavras[ate - 1][u"end"])
        esq = float(palavras[de - 2][u"end"]) if de > 1 else 0.0
        dir_ = float(palavras[ate][u"start"]) if ate < n else total
        esq = min(esq, a)
        dir_ = max(dir_, b)
        out.append((esq + min(GUARDA, max(0.0, a - esq)), dir_ - min(GUARDA, max(0.0, dir_ - b))))
    return out


def _pedacos(janelas, total):
    u"""O complemento das janelas dentro de [0, total]: o que fica, na ordem."""
    out = []
    cursor = 0.0
    for a, b in janelas:
        if a > cursor:
            out.append((cursor, a))
        cursor = max(cursor, b)
    if total > cursor:
        out.append((cursor, total))
    return out


def _remontar(entrada, saida, pedacos, total):
    u"""atrim de cada pedaco, rampa nas bordas que nasceram do corte, concat."""
    if not pedacos:
        raise Recusado(u"o corte não deixaria nenhum áudio")
    filtros = []
    for k, (a, b) in enumerate(pedacos):
        d = b - a
        f = [u"[0:a]atrim=start=%.6f:end=%.6f" % (a, b), u"asetpts=N/SR/TB"]
        if a > 0.0001 and d > FADE:
            f.append(u"afade=t=in:st=0:d=%.4f" % FADE)
        if b < total - 0.0001 and d > FADE:
            f.append(u"afade=t=out:st=%.6f:d=%.4f" % (d - FADE, FADE))
        filtros.append(u",".join(f) + u"[p%d]" % k)
    cadeia = (u";".join(filtros) + u";" + u"".join(u"[p%d]" % k for k in range(len(pedacos)))
              + u"concat=n=%d:v=0:a=1[fim]" % len(pedacos))
    cmd = [C.ffmpeg_cmd(), u"-hide_banner", u"-loglevel", u"error", u"-y", u"-i", entrada,
           u"-filter_complex", cadeia, u"-map", u"[fim]", u"-c:a", u"pcm_s16le", saida]
    p = subprocess.run(cmd, capture_output=True)
    if p.returncode or not (os.path.exists(saida) and os.path.getsize(saida) > 0):
        try:
            os.remove(saida)
        except OSError:
            pass
        raise Recusado(u"o ffmpeg não conseguiu remontar a narração: %s"
                       % (p.stderr or b"").decode(u"utf-8", u"replace")[-400:])


# ---------- o eixo novo ----------
def _removidas(pares):
    return sorted(set(i for de, ate in pares for i in range(de, ate + 1)))


def nova_transcricao(tr, pares, janelas):
    u"""A transcricao no eixo novo: sem as palavras removidas, com as outras deslocadas.

    Funcao pura. O deslocamento de uma palavra e a soma das janelas que acabaram antes dela: palavra
    que fica nunca cai DENTRO de uma janela, porque a janela e limitada pelas bordas das palavras
    vizinhas (ver `_janelas`)."""
    fora = set(_removidas(pares))
    cortes = sorted(janelas)

    def desloca(t):
        s = 0.0
        for a, b in cortes:
            if t >= b:
                s += b - a
            elif t > a:
                s += t - a
        return round(t - s, 3)

    novo = dict(tr)
    segs = []
    i = 0
    for seg in (tr.get(u"segments") or []):
        ws = []
        for w in (seg.get(u"words") or []):
            i += 1
            if i in fora:
                continue
            w2 = dict(w)
            w2[u"start"] = max(0.0, desloca(float(w[u"start"])))
            w2[u"end"] = max(w2[u"start"], desloca(float(w[u"end"])))
            ws.append(w2)
        if not ws:
            continue
        s2 = dict(seg)
        s2[u"words"] = ws
        s2[u"start"] = ws[0][u"start"]
        s2[u"end"] = ws[-1][u"end"]
        s2[u"text"] = u" ".join((w.get(u"word") or u"").strip() for w in ws)
        segs.append(s2)
    novo[u"segments"] = segs
    removido = sum(b - a for a, b in cortes)
    novo[u"duration"] = round(max(0.0, float(tr.get(u"duration") or 0) - removido), 3)
    return novo


def renumerar_casamento(casamento, pares, n, modo=u"remover"):
    u"""Os `ate_palavra` nos indices novos. Devolve (casamento, trechos removidos).

    O trecho que ficou sem nenhuma palavra sai, porque o `timeline_calc.montar` exige que cada
    trecho cubra palavras NOVAS: um trecho de duracao zero reprovaria o render depois de o corte ja
    estar gravado. Com modo="recusar" ele e recusa em vez de remocao, que e o que quem opera pelo
    documento de edicao precisa: ali a transicao esta amarrada a um PAR de ids de clipe, e perder um
    clipe em silencio quebraria a transicao sem ninguem ver."""
    fora = set(_removidas(pares))
    novo_indice = {}
    k = 0
    for i in range(1, n + 1):
        if i in fora:
            continue
        k += 1
        novo_indice[i] = k
    saida, vazios = [], []
    anterior = 0
    for idx, e in enumerate(_entradas(casamento), 1):
        try:
            ate = int(e[u"ate_palavra"])
        except (KeyError, TypeError, ValueError):
            raise Recusado(u"trecho %d do casamento não tem ate_palavra" % idx)
        vivas = [i for i in range(anterior + 1, ate + 1) if i not in fora]
        anterior = ate
        if not vivas:
            vazios.append(idx)
            continue
        t = dict(e)
        t[u"ate_palavra"] = novo_indice[vivas[-1]]
        saida.append(t)
    if vazios and modo == u"recusar":
        raise Recusado(u"o corte tira todas as palavras do trecho %s do casamento: um trecho sem "
                       u"palavra não tem duração. Remova o trecho junto com as palavras."
                       % u", ".join(u"%d" % v for v in vazios))
    if not saida:
        raise Recusado(u"o corte não deixaria nenhum trecho no casamento")
    if isinstance(casamento, dict):
        d = dict(casamento)
        d[u"segments" if casamento.get(u"segments") is not None else u"trechos"] = saida
        return d, vazios
    return saida, vazios


def casamento_do_timeline(timeline, palavras):
    u"""Um casamento tirado da timeline, para o criativo que nunca teve casamento.json.

    O casamento nasceu em 08/11/2026 com o `timeline_calc`; criativo de antes so tem timeline.json,
    e e justamente quem mais vai ser encurtado. Cada corte da timeline e levado para a palavra cujo
    fim esta mais perto dele; nos criativos antigos esse corte nao cai exatamente no fim de uma
    palavra (o mesmo motivo que o `edicao_operar._base` documenta), entao a timeline recalculada
    pode deslocar a borda de um trecho por alguns centesimos. O eixo e a palavra: e o corte que se
    muda para a borda, nunca a borda para o corte."""
    segs = timeline.get(u"segments") or []
    n = len(palavras)
    if not segs or not n:
        raise Recusado(u"a timeline não tem trechos de onde tirar um casamento")
    out = []
    acum = 0.0
    anterior = 0
    for i, s in enumerate(segs, 1):
        acum += float(s.get(u"duration") or 0)
        if i == len(segs):
            ate = n
        else:
            ate = min(range(1, n + 1), key=lambda j: abs(float(palavras[j - 1][u"end"]) - acum))
            ate = max(ate, anterior + 1)
            ate = min(ate, n - (len(segs) - i))
        if ate <= anterior:
            raise Recusado(u"a timeline tem mais trechos (%d) que a narração tem palavras (%d)"
                           % (len(segs), n))
        out.append({u"ate_palavra": ate, u"path": s.get(u"path"),
                    u"start": round(float(s.get(u"start") or 0), 2)})
        anterior = ate
    return out


# ---------- gravar ----------
def _proximo_k(cd):
    u"""O K do versionamento, o mesmo indice do `criativos._nova_revisao` (o do final-vK.mp4): o
    numero da revisao que esta nascendo. Se algum dos quatro nomes daquele K ja existir, anda para o
    proximo livre, para dois cortes seguidos nunca escreverem um por cima do outro."""
    meta = C._json(os.path.join(cd, u"meta.json"), {}) or {}
    k = len(meta.get(u"revisoes") or []) + 1
    while any(os.path.exists(os.path.join(cd, nome % k)) for nome in NOMES_V):
        k += 1
    return k


def cortar(cd, intervalos, trechos_vazios=u"remover"):
    u"""Encurta o criativo em `cd` removendo as palavras de `intervalos`. Devolve o que mudou.

    `intervalos`: lista de {"de_palavra": i, "ate_palavra": j} (1 em diante, inclusivos) ou
    {"de": s, "ate": s} em segundos, em ordem e sem se sobrepor. Qualquer recusa acontece ANTES de
    o primeiro arquivo ser escrito ou movido.

    Reescreve narracao_limpa.wav, transcricao.json e casamento.json, apaga timeline.json, e guarda
    os quatro anteriores como <nome>-vK."""
    wav = os.path.join(cd, u"narracao_limpa.wav")
    trp = os.path.join(cd, u"transcricao.json")
    casp = os.path.join(cd, u"casamento.json")
    tlp = os.path.join(cd, u"timeline.json")
    if trechos_vazios not in (u"remover", u"recusar"):
        raise Recusado(u"trechos_vazios vale %r, e só existe \"remover\" ou \"recusar\"" % trechos_vazios)
    if not (os.path.exists(wav) and os.path.getsize(wav) > 0):
        raise Recusado(u"esse criativo não tem narracao_limpa.wav: não há áudio para cortar")
    tr = C._json(trp)
    palavras = TC._palavras(tr or {})
    if not palavras:
        raise Recusado(u"esse criativo não tem transcricao.json com palavras: sem ela não há eixo")
    pares = _normalizar(intervalos, palavras)
    total = _duracao(wav)
    fim_fala = float(palavras[-1][u"end"])
    if total <= 0:
        raise Recusado(u"não consegui ler a duração do narracao_limpa.wav")
    if total < fim_fala - 0.05:
        raise Recusado(u"o narracao_limpa.wav tem %.2f s e a transcrição vai até %.2f s: os dois não "
                       u"são o mesmo áudio, e cortar assim desalinharia a narração inteira"
                       % (total, fim_fala))
    cas = C._json(casp)
    derivado = False
    if not _entradas(cas):
        tl = C._json(tlp) or {}
        if not tl.get(u"segments"):
            raise Recusado(u"esse criativo não tem casamento.json nem timeline.json: sem um dos dois "
                           u"a imagem não se recalcula no eixo novo")
        cas = casamento_do_timeline(tl, palavras)
        derivado = True
    cas_novo, vazios = renumerar_casamento(cas, pares, len(palavras), trechos_vazios)
    janelas = _janelas(palavras, pares, total)
    tr_novo = nova_transcricao(tr, pares, janelas)
    removido = sum(b - a for a, b in janelas)
    fora = _removidas(pares)
    texto = u" ".join((palavras[i - 1].get(u"word") or u"").strip() for i in fora)

    # daqui para baixo escreve. A remontagem vem primeiro, num arquivo novo: se o ffmpeg falhar,
    # nada foi movido e o criativo fica como estava.
    tmp = os.path.join(cd, u"_narracao_corte.wav")
    _remontar(wav, tmp, _pedacos(janelas, total), total)
    dur = _duracao(tmp)
    if dur > 0:
        tr_novo[u"duration"] = round(max(dur, tr_novo[u"segments"][-1][u"end"]), 3)
    k = _proximo_k(cd)
    guardados = {}
    try:
        # a ordem guarda o que se copia antes do que se move, e deixa o par de renames do wav para o
        # fim: entre tirar o narracao_limpa.wav do lugar e por o novo no lugar dele o criativo esta
        # sem narracao, e esse e o unico instante que uma falha aqui nao sabe desfazer
        shutil.copy(trp, os.path.join(cd, NOMES_V[1] % k))
        guardados[u"transcricao.json"] = NOMES_V[1] % k
        if os.path.exists(casp):
            shutil.copy(casp, os.path.join(cd, NOMES_V[2] % k))
            guardados[u"casamento.json"] = NOMES_V[2] % k
        if os.path.exists(tlp):
            # move, nao copia: a timeline tem de SAIR para o render recalcular do casamento novo
            shutil.move(tlp, os.path.join(cd, NOMES_V[3] % k))
            guardados[u"timeline.json"] = NOMES_V[3] % k
        shutil.move(wav, os.path.join(cd, NOMES_V[0] % k))
        guardados[u"narracao_limpa.wav"] = NOMES_V[0] % k
        shutil.move(tmp, wav)
        C._salvar(trp, tr_novo)
        C._salvar(casp, cas_novo)
    finally:
        if os.path.exists(tmp):
            os.remove(tmp)
    return {u"k": k, u"guardados": guardados, u"palavras_removidas": fora, u"texto_removido": texto,
            u"intervalos": [{u"de_palavra": d, u"ate_palavra": a, u"de": round(j[0], 3),
                             u"ate": round(j[1], 3), u"removido_s": round(j[1] - j[0], 3)}
                            for (d, a), j in zip(pares, janelas)],
            u"removido_s": round(removido, 3), u"duracao_antes": round(total, 3),
            u"duracao_depois": round(dur or (total - removido), 3),
            u"palavras_antes": len(palavras), u"palavras_depois": len(palavras) - len(fora),
            u"trechos_removidos": vazios, u"casamento_derivado": derivado,
            u"resumo": u"corte: %d palavra(s), %.2f s" % (len(fora), removido),
            u"aviso": (u"a copy.txt continua dizendo \"%s\": tire a frase de lá antes de regerar a "
                       u"legenda, senão o alinhamento a devolve como bloco de 0,05 s por palavra"
                       % texto)}
