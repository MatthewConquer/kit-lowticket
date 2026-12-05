# -*- coding: utf-8 -*-
u"""A previa do Banco de UGC: a miniatura e o video leve que o operador olha antes de escolher a boca.

Por que existe: a lista da aba de criativos (painel/tela_criativos.py, `_bloco_ugc`) mostrava o nome
do arquivo, a cena, a duracao e a resolucao. A duracao e a resolucao estao ali por medicao (26 dos 50
tem menos de 59,5 s e 14 dos 50 sao 404x720, pequenos demais para anuncio), ou seja, aquela linha
existe para o operador acertar ANTES de gastar meia hora de ticket. Quem e a pessoa, porem, ele
escolhia no escuro, pelo nome do arquivo. Esta previa e a continuacao da mesma ideia.

Dois arquivos por UGC, numa pasta `_previa/` dentro do proprio banco:

  <nome>.jpg   o quadro de 1,0 s, altura 192, miniatura da linha
  <nome>.mp4   o UGC inteiro na altura 360, H.264 main, yuv420p, +faststart, MUDO

Quatro funcoes no espirito do construcao/proxies.py: `plano` so le e diz o que falta, `gerar` gera o
que falta e devolve o que gerou, `limpar` apaga a pasta e `caminhos` da os caminhos de um item. Mais
tres para a tela: `disponiveis` (quem tem previa agora), `disparar` (geracao em segundo plano, que
leva minutos) e `relatorio` (o que a ultima rodada fez). `gerar` e idempotente e retomavel pela
assinatura gravada no `_previa/_indice.json`.

O QUE ESTA PREVIA NAO FAZ, e de proposito: nao aplica a cadeia de enquadramento do render (o FIT com
pad que o proxies.py le do renderizar.py). O proxy de take tem de mentir o minimo sobre o entregavel;
aqui e o contrario, porque o operador escolhe o UGC pela PROPORCAO dele. Normalizar um 404x720 para
a tela 9:16 do programa faria os 14 pequenos aparecerem com o mesmo quadro dos bons, que e justamente
a informacao que a linha da lista existe para dar.
"""
from __future__ import unicode_literals
import hashlib
import io
import json
import os
import shutil
import subprocess
import threading
import time

from construcao import banco_ugc as B
from construcao import criativos as C

PASTA = u"_previa"
INDICE = u"_indice.json"
RELATORIO = u"_relatorio.json"
MARCA = u"_gerando"
VERSAO = 1

# A altura do video leve. O cartao da lista tem 248 px de largura e a miniatura dentro dele mede
# 34x60: 360 de altura e um exagero deliberado de 6x para o operador poder olhar de perto sem a
# previa virar um borrao, e ainda assim custa pouco. Medido em 25/11/2026 no banco real, um UGC de
# 60 s em 1080x1920: INTEIRO na altura 360, crf 30 preset veryfast, 8,7 s de encode e 602 kB. E por
# isso que o video e o UGC inteiro e nao um trecho: cortar em 8 s economizava 7 s e 500 kB por item
# (medido: 1,3 s e 98 kB) e tirava do operador justamente o que ele quer ver, a pessoa falando ate
# o fim, que e onde um UGC desanda.
ALTURA = 360
ALTURA_MINIATURA = 192

# crf 30 e preset veryfast: isto nao e entregavel nenhum, e so o que o operador olha para decidir.
# Um passo acima do crf 28 dos proxies de take, porque aqui o arquivo cobre o UGC inteiro (60 s) e
# nao um bloco de 6 s.
CRF = "30"
PRESET = "veryfast"

# O quadro da miniatura NAO e o 0. Medido em 25/11/2026 nos 50 UGC reais: nenhum tem o quadro 0
# escuro (a luminancia media mais baixa e 88,9 de 255, no carro-f-adulto-05) e nenhum tem o quadro de
# 1,0 s escuro, ou seja, neste banco os dois serviriam. 1,0 s fica porque custa o mesmo (0,25 s de
# ffmpeg medidos, o -ss antes do -i busca pelo keyframe) e protege o dia em que entrar um UGC com
# fade-in ou com o primeiro quadro preto, que e o defeito classico de material baixado.
INSTANTE = 1.0

# Um ffmpeg por vez, e isto NAO e falta de tentativa. O proxies.py mediu em 18/11/2026: dois ffmpeg
# em paralelo deram 1,04x, ou seja nada, porque -threads e opcao de SAIDA e nao limita o decoder nem
# o grafo de filtros, entao um ffmpeg sozinho ja ocupa a VPS de 4 nucleos. O ganho mediu-se apenas
# nos proxies de take (1,26x) por causa da mistura de tarefas curtas e longas, que aqui nao existe:
# as 50 sao todas do mesmo tamanho.
THREADS = os.environ.get("FFMPEG_THREADS", "2")


def pasta():
    return os.path.join(B.raiz(), PASTA)


def caminhos(arquivo):
    u"""Os caminhos dos dois arquivos de previa de um UGC, RELATIVOS a OFERTAS_DIR.

    Relativos de proposito: e o que a rota /arq/ do painel quer, porque ela serve qualquer arquivo
    sob OFERTAS_DIR (painel/servidor.py, `caminho_seguro`), e o banco esta sob OFERTAS_DIR. Assim a
    tela nao precisa saber onde o banco mora nem montar rota nova."""
    base = os.path.splitext(arquivo)[0]
    return {u"miniatura": u"%s/%s/%s.jpg" % (B.PASTA, PASTA, base),
            u"video": u"%s/%s/%s.mp4" % (B.PASTA, PASTA, base)}


def _absoluto(rel_de_ofertas):
    return os.path.join(B.config.OFERTAS_DIR, *rel_de_ofertas.split(u"/"))


# ---------- utilidades, do mesmo desenho do construcao/proxies.py ----------
def _ler(p, padrao=None):
    try:
        with io.open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return padrao


def _gravar(p, d):
    d_ = os.path.dirname(p)
    if d_:
        os.makedirs(d_, exist_ok=True)
    with io.open(p, "w", encoding="utf-8") as f:
        f.write(json.dumps(d, ensure_ascii=False, indent=1))


def _marca_do_arquivo(caminho):
    u"""A identidade da origem para a assinatura: tamanho e mtime, NAO o sha1 do conteudo. O
    proxies.py mediu em 18/11/2026: sha1 de 419 MB custa 2,3 s com o cache quente, mais do que gerar
    metade das previas. UGC nao e editado no lugar, e substituido, e substituir muda tamanho ou
    mtime (e o _banco.json do banco_ugc decide a remedicao pelo mesmo par, pelo mesmo motivo)."""
    try:
        s = os.stat(caminho)
        return "%d:%d" % (s.st_size, int(s.st_mtime))
    except OSError:
        return ""


def _assinatura(*partes):
    return hashlib.sha1(u"|".join(str(x) for x in partes).encode("utf-8")).hexdigest()


# ---------- as tarefas ----------
def _cadeia_video():
    u"""scale=-2:360 e nada mais: a altura manda e a largura sai da proporcao do arquivo, arredondada
    para par (o libx264 exige). Sem pad e sem force_original_aspect_ratio, justamente para a largura
    DENUNCIAR o formato do arquivo.

    No banco de hoje as seis resolucoes sao todas quase 9:16 (404x720 da 0,561 e 1080x1920 da 0,5625),
    entao as larguras saem iguais e isso NAO e normalizacao: a diferenca que o operador ve no 404x720
    e a definicao, que aparece porque 404 de largura esticada ao tamanho do cartao borra e 1080 nao.
    Quem cair no banco fora do 9:16 (um UGC horizontal, por exemplo) aparece horizontal na lista, com
    a largura dele, e nao com tarja preta dos lados fingindo caber no programa."""
    return u"scale=-2:%d" % ALTURA


def _tarefas():
    u"""Os dois itens de cada UGC do banco, com a assinatura de cada um.

    A miniatura sai da ORIGEM e nao do video leve, diferente do proxies.py, que tira a miniatura do
    proprio proxy para nao decodificar o take outra vez. Aqui decodificar um quadro da origem custa
    0,25 s (medido em 25/11/2026), e em troca os dois itens ficam independentes: um video leve que
    falhou nao leva a miniatura embora, e quem abrir a tela no meio da geracao ja ve a cara da
    pessoa, que e o que ele veio ver, antes de o video estar pronto."""
    cad = _cadeia_video()
    fora = []
    for arquivo, dado in sorted(B.inventario().items()):
        origem = os.path.join(B.raiz(), dado.get(u"pasta") or u"", arquivo)
        base = os.path.splitext(arquivo)[0]
        marca = _marca_do_arquivo(origem)
        jpg = base + u".jpg"
        fora.append({
            u"arquivo": jpg, u"tipo": u"miniatura", u"ugc": arquivo, u"origem": origem,
            u"assinatura": _assinatura(arquivo, marca, INSTANTE, ALTURA_MINIATURA),
            u"cmd": [C.ffmpeg_cmd(), "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
                     "-ss", str(INSTANTE), "-i", origem, "-frames:v", "1",
                     "-vf", "scale=-2:%d" % ALTURA_MINIATURA, "-q:v", "4",
                     os.path.join(pasta(), jpg)]})
        mp4 = base + u".mp4"
        fora.append({
            u"arquivo": mp4, u"tipo": u"video", u"ugc": arquivo, u"origem": origem,
            u"assinatura": _assinatura(arquivo, marca, cad, CRF, PRESET),
            u"cmd": [C.ffmpeg_cmd(), "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
                     "-i", origem, "-an", "-vf", cad, "-threads", THREADS,
                     "-c:v", "libx264", "-preset", PRESET, "-crf", CRF,
                     "-pix_fmt", "yuv420p", "-profile:v", "main", "-level", "3.1",
                     "-movflags", "+faststart", os.path.join(pasta(), mp4)]})
    return fora


def plano():
    u"""O que `gerar` faria, sem gerar nada. Leitura pura: nao cria nem a pasta _previa/.

    Devolve {"gerar": [...], "manter": [...], "faltam": [...]}, cada item com arquivo, tipo, ugc e
    assinatura. `faltam` sao os UGC cujo arquivo sumiu do disco entre o _banco.json e agora."""
    pr = pasta()
    ind = (_ler(os.path.join(pr, INDICE), {}) or {}).get(u"itens") or {}
    fazer, manter, faltam = [], [], []
    for t in _tarefas():
        item = {k: t[k] for k in (u"arquivo", u"tipo", u"ugc", u"assinatura")}
        if not os.path.exists(t[u"origem"]):
            faltam.append(dict(item, origem=t[u"origem"]))
            continue
        atual = ind.get(t[u"arquivo"]) or {}
        if (atual.get(u"assinatura") == t[u"assinatura"]
                and os.path.exists(os.path.join(pr, t[u"arquivo"]))):
            manter.append(item)
        else:
            fazer.append(item)
    return {u"gerar": fazer, u"manter": manter, u"faltam": faltam}


def disponiveis():
    u"""{arquivo do UGC: `caminhos`} de quem tem A MINIATURA E O VIDEO no disco agora.

    Os dois, e nao o indice: a tela precisa do que da para servir neste segundo, inclusive no meio de
    uma geracao. Quem tem so a miniatura espera a rodada terminar e aparece com o marcador, em vez de
    ganhar um <video> que o navegador vai buscar e nao encontrar."""
    fora = {}
    pr = pasta()
    if not os.path.isdir(pr):
        return fora
    tem = set(os.listdir(pr))
    for arquivo in B.inventario():
        base = os.path.splitext(arquivo)[0]
        if base + u".jpg" in tem and base + u".mp4" in tem:
            fora[arquivo] = caminhos(arquivo)
    return fora


def caminho_absoluto(arquivo, qual=u"video"):
    u"""O caminho no disco de um dos dois arquivos de previa de um UGC."""
    return _absoluto(caminhos(arquivo)[qual])


# ---------- gerar ----------
def _rodar(t):
    alvo = t[u"cmd"][-1]
    d = os.path.dirname(alvo)
    if d:
        os.makedirs(d, exist_ok=True)
    p = subprocess.run(t[u"cmd"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p.returncode or not os.path.exists(alvo) or not os.path.getsize(alvo):
        # O ffmpeg com -y ja escreveu cabecalho quando falha no meio, e um video truncado faz a
        # previa tocar meio UGC sem avisar ninguem.
        try:
            os.remove(alvo)
        except OSError:
            pass
        raise RuntimeError((p.stderr or b"")[-500:].decode("utf-8", "replace")
                           or u"ffmpeg saiu %d sem mensagem" % p.returncode)


def gerar(forcar=False):
    u"""Gera o que falta da pasta _previa/ e devolve o que gerou.

    Idempotente e retomavel: item cuja assinatura esta no `_indice.json` e cujo arquivo esta no disco
    nao e refeito. `forcar=True` refaz tudo. UGC que nao decodifica vira falha registrada, nunca
    excecao que derruba o lote: no banco real sao 50, e um arquivo ruim deixaria a pasta pela metade
    sem dizer qual era o problema (o proxies.py aprendeu isso com um take renomeado).

    Um ffmpeg por vez, de proposito; ver THREADS no topo.

    Devolve {"gerados", "mantidos", "falhas", "segundos", "bytes"}."""
    t0 = time.time()
    pr = pasta()
    os.makedirs(pr, exist_ok=True)
    velho = _ler(os.path.join(pr, INDICE), {}) or {}
    ind = {} if forcar else dict(velho.get(u"itens") or {})
    tarefas = _tarefas()
    gerados, mantidos, falhas = [], [], []

    for t in tarefas:
        if not os.path.exists(t[u"origem"]):
            falhas.append({u"arquivo": t[u"arquivo"],
                           u"motivo": u"o arquivo do UGC nao esta mais no banco: %s" % t[u"ugc"]})
            ind.pop(t[u"arquivo"], None)
            continue
        atual = ind.get(t[u"arquivo"]) or {}
        if (not forcar and atual.get(u"assinatura") == t[u"assinatura"]
                and os.path.exists(os.path.join(pr, t[u"arquivo"]))):
            mantidos.append(t[u"arquivo"])
            continue
        try:
            _rodar(t)
        except Exception as ex:
            falhas.append({u"arquivo": t[u"arquivo"], u"motivo": u"%s" % ex})
            ind.pop(t[u"arquivo"], None)
            continue
        gerados.append(t[u"arquivo"])
        ind[t[u"arquivo"]] = {u"assinatura": t[u"assinatura"],
                              u"bytes": os.path.getsize(os.path.join(pr, t[u"arquivo"]))}

    nomes = set(t[u"arquivo"] for t in tarefas)
    for a in list(ind):
        if a not in nomes:
            ind.pop(a)              # UGC que saiu do banco nao segue no indice
    bytes_ = sum(os.path.getsize(os.path.join(raiz, a))
                 for raiz, _, arqs in os.walk(pr) for a in arqs)
    _gravar(os.path.join(pr, INDICE),
            {u"versao": VERSAO, u"quando": time.strftime("%Y-%m-%d %H:%M"), u"itens": ind,
             u"falhas": {f[u"arquivo"]: f[u"motivo"] for f in falhas}})
    return {u"gerados": gerados, u"mantidos": mantidos, u"falhas": falhas,
            u"segundos": round(time.time() - t0, 2), u"bytes": bytes_}


def limpar():
    u"""Apaga a pasta _previa/ e so ela. Os videos do banco e o _banco.json ficam de pe: previa e
    sempre regeravel, UGC nao (vem de compra ou de gravacao)."""
    shutil.rmtree(pasta(), ignore_errors=True)


# ---------- a geracao em segundo plano ----------
def gerando():
    return os.path.isfile(os.path.join(pasta(), MARCA))


def relatorio():
    return _ler(os.path.join(pasta(), RELATORIO))


def disparar():
    u"""Dispara `gerar` numa thread e volta na hora. Devolve (resultado, erro).

    Nao espera, do mesmo jeito que o `editor_salvar.regerar` faz com os proxies do editor: o banco
    real inteiro (50 UGC, 100 arquivos) custou 478,7 s e 25,8 MB, medidos em 25/11/2026, ou seja uns
    9,6 s por UGC, e nenhuma requisicao de navegador espera isso. Quem conta o que ficou pronto e a
    propria tela, pelo `disponiveis` e pelo `relatorio`."""
    if not os.path.isdir(B.raiz()):
        return None, u"o Banco de UGC não existe nesta máquina"
    if gerando():
        return None, u"as prévias do banco já estão sendo geradas: espere terminar"
    p = plano()
    os.makedirs(pasta(), exist_ok=True)
    with io.open(os.path.join(pasta(), MARCA), "w", encoding="utf-8") as f:
        f.write(time.strftime("%Y-%m-%d %H:%M:%S"))

    def rodar():
        r = {}
        try:
            r = gerar()
        except Exception as ex:
            r = {u"gerados": [], u"mantidos": [], u"segundos": 0, u"bytes": 0,
                 u"falhas": [{u"arquivo": u"", u"motivo": u"%s" % ex}]}
        finally:
            try:
                _gravar(os.path.join(pasta(), RELATORIO),
                        dict(r, quando=time.strftime("%Y-%m-%d %H:%M")))
            finally:
                try:
                    os.remove(os.path.join(pasta(), MARCA))
                except OSError:
                    pass

    threading.Thread(target=rodar, daemon=True).start()
    return {u"faltam": len(p[u"gerar"])}, None
