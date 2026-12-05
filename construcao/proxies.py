# -*- coding: utf-8 -*-
u"""Proxies do editor de criativos: os arquivos leves que o navegador do operador carrega.

Por que existe: a VPS tem 4 nucleos, 7,9 GB e NENHUMA aceleracao de hardware. Medido em
18/11/2026: h264_nvenc morre com "Cannot load libcuda.so.1" e nao ha nvidia-smi; h264_vaapi
acha o /dev/dri/renderD128 e falha com "No VA display found". O render mediano de um criativo
e 498 s e uma revisao medida ao vivo custou 261 s. Previa por render, portanto, esta fora.

A saida e que o navegador do operador E a maquina local: a VPS serve a pagina e os arquivos
leves, e quem decodifica e desenha e o computador dele. Este modulo produz esses arquivos,
dentro de uma pasta `_proxy/` no proprio criativo:

  clip_NN.mp4      o bloco NN na altura 480, H.264 main, yuv420p, +faststart, MUDO
  narracao.m4a     a narracao ja tratada, AAC 96k
  take-<slug>.mp4  cada take da oferta na altura 480, para o operador escolher outro e ver antes
  onda.json        amplitude por 20 ms da narracao, lista de numeros de 0 a 1
  quadros/NN.jpg   primeiro quadro de cada bloco, largura 160, miniatura da linha de tempo

Quatro funcoes: `plano` so le e diz o que falta, `gerar` gera o que falta, `limpar` apaga a
pasta e `caminho_do_proxy` devolve o caminho relativo que vai no campo `proxy` do contrato
(edicao.json). `gerar` e idempotente e retomavel pela assinatura gravada no `_proxy/_indice.json`.

Mais duas, so de leitura, para quem carrega o editor: `estado` e `estado_do_clipe` dizem se um proxy
(ou uma miniatura) ainda e DO BLOCO que o documento tem hoje naquela posicao. Os arquivos sao nomeados
por posicao (clip_03.mp4, quadros/03.jpg), entao trocar o take do bloco 3 deixa um clip_03.mp4 que
mostra o take de antes; o nome nao denuncia isso, a assinatura do clipe no indice sim. Ver o bloco
"DUAS ASSINATURAS" abaixo.

O que o proxy NAO pode fazer e mentir sobre o enquadramento. Os takes desta carteira vem em
1080x1920, 576x1024 e tambem em 1920x1080, que e horizontal dentro de um programa vertical. Se
o proxy nao passar pela mesma cadeia FIT do render (scale com force_original_aspect_ratio=decrease
mais pad), a previa mostra uma coisa e o entregavel sai outra. Por isso a cadeia nao e escrita
aqui: e lida do renderizar.py da skill, e so as dimensoes mudam.
"""
from __future__ import unicode_literals
import hashlib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import time

from concurrent.futures import ThreadPoolExecutor

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)
from construcao import criativos as C
from construcao import edicao as E

PASTA = "_proxy"
INDICE = "_indice.json"
# Versao 2: os itens de bloco (clip_NN.mp4 e quadros/NN.jpg) ganham `assinatura_clipe`. O leitor decide
# POR ITEM e nao pela versao: um indice de versao 1 que passou por um gerar() novo e uma mistura, com
# o campo nos itens refeitos ou carimbados e sem ele nos que falharam.
VERSAO = 2

# O que `estado` devolve: este proxy corresponde ao bloco que o documento tem hoje?
VALE = "vale"                   # a assinatura do clipe gravada e a de agora
VELHO = "velho"                 # o bloco mudou (outro take, outra janela, outro hdr) depois que o proxy foi feito
DESCONHECIDO = "desconhecido"   # o indice nao diz: indice de antes do campo, ilegivel ou ausente
FALTA = "falta"                 # o arquivo nao esta no disco

# A tela do programa e 1080x1920; o proxy e a mesma tela na altura 480, que da 270 de largura
# (par, que o libx264 exige). Medido em 18/11/2026 no criativo de 13 blocos do 02-poda-fruteiras:
# 270x480 em crf 28 da de 100 a 249 kB por bloco, 2,5 MB nos 13, e a pasta inteira (13 blocos, 15
# takes, narracao, onda, 13 miniaturas) sao 22,1 MB, contra 107,3 MB do final.mp4 do mesmo
# criativo. O alvo e esse: a pasta trafega para o navegador a cada abertura do editor.
TELA = (1080, 1920)
ALTURA = 480
LARGURA = int(round(TELA[0] * ALTURA / float(TELA[1])) / 2) * 2

# crf 28 e preset veryfast: este arquivo nao e entregavel nenhum, e so o que o operador olha para
# decidir. O render final continua em crf 17 preset veryfast, intocado.
CRF = "28"
PRESET = "veryfast"

PASSO_ONDA = 0.020    # 20 ms por amostra, o que a trilha de audio do editor desenha
TAXA_ONDA = 8000      # a onda e envelope, nao audio: 8 kHz mono basta e decodifica em fracao de segundo
MINIATURA = 160       # largura da miniatura da linha de tempo

# No maximo 2 ffmpeg ao mesmo tempo, e o teto importa mais que o ganho. Medido em 18/11/2026 no
# criativo de 13 blocos: o conjunto dos blocos (13 clipes, 13 miniaturas, narracao e onda) custou
# 91,5 s com 1 por vez e 88,2 s com 2 (1,04x, ou seja NADA), e a pasta inteira, com os 15 proxies
# de take, caiu de 593,2 s para 469,6 s (1,26x). O motivo do ganho magro e que -threads e opcao de
# SAIDA: limita o libx264 e nao limita o decoder nem o grafo de filtros, que num take 1080x1920 sao
# a maior parte do custo, entao um ffmpeg so ja ocupa a maquina. 2 fica porque e de graca nos takes;
# subir para 4 tiraria a VPS dos outros agentes por um ganho que a medicao diz nao existir.
MAX_FFMPEG = int(os.environ.get("PROXY_FFMPEG", "2"))
# Cada encode pede 2 nucleos, o mesmo numero que o nucleos_ffmpeg() da skill usa, pelo mesmo motivo:
# o que se ganha deixando o x264 solto e troca de contexto, nao trabalho.
THREADS = os.environ.get("FFMPEG_THREADS", "2")

NARRACAO = "narracao_limpa.wav"


# ---------- a cadeia de filtros, lida do render e nao reescrita ----------
_CADEIAS = {}


def _cadeias():
    u"""TONEMAP, FIT e o filtro de audio, lidos do renderizar.py da skill.

    Lidos, nao copiados: o dia em que alguem mexer no tonemap do render, o proxy acompanha sozinho.
    A leitura e textual (regex) de proposito, para nao importar o modulo nem arrastar o
    _ferramentas, o argparse e o sys.exit dele para dentro do painel.

    O FIT do render e 1080x1920 na mao; aqui as duas dimensoes sao trocadas pelas do proxy e o
    resto da cadeia (flags=lanczos, o pad centrado, o setsar=1) vem igual."""
    if not _CADEIAS:
        p = os.path.join(C.SCRIPTS, "renderizar.py")
        try:
            with io.open(p, encoding="utf-8") as f:
                txt = f.read()
        except IOError:
            raise RuntimeError(u"renderizar.py da skill nao foi encontrado em %s" % p)
        def pega(rotulo, padrao):
            m = re.search(padrao, txt, re.M)
            if not m:
                raise RuntimeError(u"nao achei %s no renderizar.py: a cadeia do proxy sairia "
                                   u"diferente da do render" % rotulo)
            return m.group(1)
        fit = pega("FIT", r'^FIT\s*=\s*"([^"]+)"')
        fit = fit.replace(str(TELA[0]), str(LARGURA)).replace(str(TELA[1]), str(ALTURA))
        _CADEIAS["tonemap"] = pega("TONEMAP", r'^TONEMAP\s*=\s*"([^"]+)"')
        _CADEIAS["trinta"] = pega("TRINTA", r'^TRINTA\s*=\s*"([^"]+)"')
        _CADEIAS["fit"] = fit
        # a cadeia da narracao virou a constante TRATAMENTO_VOZ em 18/11/2026, quando o passe
        # final ganhou a mistura com a trilha de musica: o `afilt = "..."` que estava aqui dentro do
        # `_renderizar` deixou de existir. O conteudo e o mesmo, letra por letra, e por isso a
        # assinatura dos proxies de narracao ja gerados continua valendo.
        _CADEIAS["audio"] = pega("o filtro de audio", r'^TRATAMENTO_VOZ\s*=\s*"\[1:a\](.+?)"')
    return _CADEIAS


def cadeia_video(hdr):
    u"""A cadeia de video do proxy, na mesma ordem do argumentos_segmento() do render: fps na frente
    (o take e 60 fps e o tonemap nao precisa ver o quadro que vai ser descartado), tonemap quando
    HDR, FIT no fim. Sem o tonemap um take HDR sai lavado."""
    c = _cadeias()
    if hdr:
        return ",".join([c["trinta"], c["tonemap"], c["fit"]])
    return ",".join([c["trinta"], c["fit"], "format=yuv420p"])


# ---------- utilidades ----------
def _n(v):
    return ("%.3f" % float(v)).rstrip("0").rstrip(".")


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


def _marca(caminho):
    u"""A identidade de um arquivo de origem para a assinatura: tamanho e mtime, nao o sha1 do
    conteudo. Medido em 18/11/2026 na pasta de takes do criativo de 13 blocos: 419 MB em 15 takes,
    e `sha1sum` neles custa 2,3 s com o cache quente, mais do que gerar metade dos proxies. Takes
    nao sao editados no lugar, sao substituidos, e substituir muda tamanho ou mtime."""
    try:
        s = os.stat(caminho)
        return "%d:%d" % (s.st_size, int(s.st_mtime))
    except OSError:
        return ""


def _assinatura(*partes):
    return hashlib.sha1("|".join(str(x) for x in partes).encode("utf-8")).hexdigest()


# ---------- DUAS ASSINATURAS, DUAS PERGUNTAS ----------
# Cada proxy de bloco guarda no `_indice.json` as duas, lado a lado, e uma NAO substitui a outra:
#
#   `assinatura`        take + marca (tamanho e mtime) + janela + cadeia do ffmpeg + crf.
#                       Pergunta: "o ARQUIVO DE ORIGEM mudou, ou a receita do ffmpeg?". E o que
#                       `gerar` usa para decidir o que refazer, e a unica que enxerga um take
#                       REGRAVADO NO MESMO NOME (mesmo arquivo, mesma janela, mesmo hdr: o clipe do
#                       documento nao muda, o conteudo do take sim). Barata de calcular, que e o
#                       motivo da marca (ver `_marca`).
#   `assinatura_clipe`  `edicao.assinatura(arquivo, fonte_de, dur, hdr)`, a MESMA que cada clipe do
#                       documento de edicao carrega, importada e nao reescrita.
#                       Pergunta: "ESTE PROXY CORRESPONDE A ESTE BLOCO?". E a que `estado` compara.
#                       Nao enxerga take regravado, e nao precisa: quem decide o que gerar e a outra.
#
# Por que a segunda existe: clip_03.mp4 e quadros/03.jpg sao nomeados por POSICAO. Trocar o take do
# bloco 3, ou deslizar a janela dentro do take, muda o conteudo daquela posicao e o arquivo segue com o
# nome antigo e o conteudo antigo. A `assinatura` de cima nao ajuda quem carrega o editor: ela nasce da
# timeline.json e do disco (marca), que o editor nao tem; o editor tem o documento, com a assinatura de
# cada clipe. Entre a troca e o proximo `gerar` e que o proxy mente, e e nessa janela que o editor
# precisa saber.
#
# A MINIATURA: escolhi REGISTRAR a assinatura do clipe no indice, no item `quadros/NN.jpg`, e nao
# nomear o jpg por assinatura. O editor pede `_proxy/quadros/NN.jpg` por posicao (painel/estatico/
# editor.js `capa`, painel/editor.py `_item_video`), e o contrato do documento tambem e posicional
# (`proxy: "_proxy/clip_NN.mp4"`): renomear quebraria a pagina que ja esta de pe e deixaria um jpg
# orfao por troca. Registrar muda o indice e nada mais, e a miniatura, que e o primeiro quadro do
# proprio clip_NN.mp4, mente exatamente quando o clip mente: guarda a MESMA assinatura de clipe.
def assinatura_do_clipe(seg, inv):
    u"""A assinatura do clipe (`edicao.assinatura`) do segmento `seg` da timeline.json.

    `inv` e {path: dict} do takes.json (`edicao._takes`). Tem de dar o MESMO valor que o documento
    (`edicao.derivar`) calcula para o clipe, e so da se a entrada for preparada igual: o documento
    arredonda fonte_de e dur em 2 casas ANTES de assinar (a `assinatura` de cima usa 3), e marca hdr
    quando o trecho OU o inventario do take diz hdr. Verificado em 18/11/2026 num segmento com start
    4,123456 e duration 1,0049: o documento assina 4.12 e 1.00, e o valor cru daria 4.123 e 1.005.

    A cadeia do ffmpeg continua seguindo `seg["hdr"]` sozinho, como o render (renderizar.py:56). As
    duas so divergem num criativo antigo com o trecho sem hdr e o inventario com: a primeira edicao
    salva escreve o hdr no trecho e as duas passam a concordar."""
    hdr = bool(seg.get("hdr") or (inv.get(seg.get("path")) or {}).get("hdr"))
    # A IMAGEM entra aqui desde 18/11/2026, e a falta dela era um defeito silencioso: mudar o
    # enquadramento de um bloco (tirar a tarja de um take horizontal, por exemplo) deixava esta
    # assinatura identica, o editor dizia que o proxy continuava valendo, e a previa mostrava com
    # confianca o quadro velho enquanto o render ja entregava o novo. Quem mentia era a previa,
    # que e justamente onde o operador decide se gostou do enquadramento.
    #
    # imagem_do_segmento devolve None quando os tres campos estao neutros ou ausentes, e ai o
    # sha1 e byte a byte o de antes: abrir o painel e nao mexer em nada nao envelhece 47 proxies.
    return E.assinatura(seg.get("path"), round(float(seg.get("start") or 0), 2),
                        round(float(seg.get("duration") or 0), 2), hdr,
                        E.imagem_do_segmento(seg))


def pasta(cd):
    return os.path.join(cd, PASTA)


def caminho_do_proxy(cd, clipe):
    u"""O caminho relativo que vai no campo `proxy` de um clipe do edicao.json.

    Relativo ao criativo de proposito: o contrato grava "_proxy/clip_01.mp4" e quem resolve isso e
    quem serve a pasta. `cd` entra para a assinatura ficar igual as outras tres funcoes daqui.

    Aceita o clipe do contrato (dict com `id`), o id solto ("c01", "a01") ou o numero do bloco.
    Clipe de audio (id que comeca com "a", ou trilha de tipo audio) e sempre a narracao, porque na
    previa a trilha de narracao e uma so."""
    if isinstance(clipe, dict):
        ident = clipe.get("id") or ""
        if (clipe.get("tipo") or "") == "audio" or str(ident).startswith("a"):
            return "%s/narracao.m4a" % PASTA
    else:
        ident = clipe
    if isinstance(ident, int):
        n = ident
    else:
        d = re.sub(r"[^0-9]", "", str(ident))
        if not d:
            raise ValueError(u"nao da para achar o numero do bloco em %r" % (clipe,))
        n = int(d)
    return "%s/clip_%02d.mp4" % (PASTA, n)


# ---------- o plano ----------
def _tarefa(arquivo, tipo, assinatura, cmd, depende=None, origem=None, clipe=None):
    u"""`clipe` e a assinatura do clipe do bloco (so clip_NN.mp4 e quadros/NN.jpg tem). Ver o bloco
    "DUAS ASSINATURAS" acima."""
    return {"arquivo": arquivo, "tipo": tipo, "assinatura": assinatura, "cmd": cmd,
            "depende": depende, "origem": origem, "clipe": clipe}


def _ff():
    return C.ffmpeg_cmd()


def _base_video(saida):
    return ["-threads", THREADS, "-c:v", "libx264", "-preset", PRESET, "-crf", CRF,
            "-pix_fmt", "yuv420p", "-profile:v", "main", "-level", "3.1",
            "-g", "60", "-keyint_min", "30", "-movflags", "+faststart", saida]


def _tarefas(cd, od):
    u"""Tudo o que a pasta _proxy/ deveria ter, em duas ondas: a onda 0 e ffmpeg pesado (blocos,
    narracao, takes) e a onda 1 depende dela (a miniatura sai do proprio proxy do bloco, que e 270
    de largura e ja esta no disco, em vez de decodificar o take outra vez).

    Os blocos vem ANTES dos takes na lista de proposito. Medido em 18/11/2026 no criativo de 13
    blocos: os blocos e o audio ficam prontos em 88,2 s e os 15 proxies de take levam o total a
    469,6 s, porque proxy de take percorre o take inteiro e nao um trecho de 6 s. A ordem da lista e
    a ordem em que o pool pega as tarefas, entao quem abrir o editor enquanto a geracao roda acha o
    que a previa precisa primeiro e espera a biblioteca de takes depois."""
    pr = pasta(cd)
    tl = _ler(os.path.join(cd, "timeline.json"), {}) or {}
    td = C.takes_dir(od)
    inv = E._takes(cd)
    out = []

    for i, seg in enumerate(tl.get("segments") or [], 1):
        rel = seg.get("path") or ""
        take = os.path.join(td, rel)
        cad = cadeia_video(bool(seg.get("hdr")))
        arq = "clip_%02d.mp4" % i
        ass = _assinatura(rel, _marca(take), _n(seg.get("start") or 0),
                          _n(seg.get("duration") or 0), cad, CRF)
        cmd = [_ff(), "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
               "-ss", _n(seg.get("start") or 0), "-i", take,
               "-t", _n(seg.get("duration") or 0), "-an", "-vf", cad] + _base_video(
            os.path.join(pr, arq))
        clipe = assinatura_do_clipe(seg, inv)
        out.append(_tarefa(arq, "clipe", ass, cmd, origem=take, clipe=clipe))
        # A miniatura e o PRIMEIRO quadro do bloco, entao nasce da mesma assinatura do bloco: trocar
        # o take de um bloco tem de refazer os dois, e so os dois. E guarda a mesma assinatura de
        # CLIPE do bloco, porque mente exatamente quando o clip_NN.mp4 mente.
        q = "quadros/%02d.jpg" % i
        out.append(_tarefa(q, "quadro", _assinatura(ass, "q", MINIATURA),
                           [_ff(), "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
                            "-i", os.path.join(pr, arq), "-frames:v", "1",
                            "-vf", "scale=%d:-2:flags=lanczos" % MINIATURA,
                            "-q:v", "4", os.path.join(pr, q)], depende=arq, clipe=clipe))

    wav = os.path.join(cd, NARRACAO)
    if os.path.exists(wav):
        afilt = _cadeias()["audio"]
        ass = _assinatura(NARRACAO, _marca(wav), afilt, "aac96k")
        out.append(_tarefa("narracao.m4a", "narracao", ass,
                           [_ff(), "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
                            "-i", wav, "-vn", "-af", afilt, "-c:a", "aac", "-b:a", "96k",
                            "-ar", "44100", "-movflags", "+faststart",
                            os.path.join(pr, "narracao.m4a")], origem=wav))
        out.append(_tarefa("onda.json", "onda",
                           _assinatura(NARRACAO, _marca(wav), PASSO_ONDA, TAXA_ONDA),
                           ["onda", wav, os.path.join(pr, "onda.json")], origem=wav))

    for t in C.takes(od):
        rel = t.get("path") or ""
        take = os.path.join(td, rel)
        cad = cadeia_video(bool(t.get("hdr")))
        arq = "take-%s.mp4" % C.slug(os.path.splitext(rel)[0])
        ass = _assinatura(rel, _marca(take), cad, CRF)
        out.append(_tarefa(arq, "take", ass,
                           [_ff(), "-hide_banner", "-loglevel", "error", "-nostdin", "-y",
                            "-i", take, "-an", "-vf", cad] + _base_video(os.path.join(pr, arq)),
                           origem=take))
    return out


def plano(cd, od):
    u"""O que `gerar` faria, sem gerar nada. Leitura pura: nao cria nem a pasta _proxy/.

    Devolve {"gerar": [...], "manter": [...], "faltam": [...]}, cada item com arquivo, tipo e
    assinatura. `faltam` sao os blocos cujo take nao esta no disco, que viram falha registrada."""
    pr = pasta(cd)
    ind = (_ler(os.path.join(pr, INDICE), {}) or {}).get("itens") or {}
    fazer, manter, faltam = [], [], []
    for t in _tarefas(cd, od):
        item = {"arquivo": t["arquivo"], "tipo": t["tipo"], "assinatura": t["assinatura"]}
        if t["origem"] and not os.path.exists(t["origem"]):
            faltam.append(dict(item, origem=t["origem"]))
            continue
        atual = ind.get(t["arquivo"]) or {}
        if atual.get("assinatura") == t["assinatura"] and os.path.exists(
                os.path.join(pr, t["arquivo"])):
            manter.append(item)
        else:
            fazer.append(item)
    return {"gerar": fazer, "manter": manter, "faltam": faltam}


# ---------- o leitor: este proxy e deste bloco? ----------
def estado(cd, arquivo, assinatura_do_clipe):
    u"""Este arquivo da pasta _proxy/ corresponde ao clipe de assinatura `assinatura_do_clipe`?

    `arquivo` e relativo a _proxy/ ("clip_03.mp4", "quadros/03.jpg"). Devolve VALE, VELHO,
    DESCONHECIDO ou FALTA. Leitura pura: nao gera, nao cria pasta, nao corrige o indice.

    Responde so a segunda pergunta ("e deste bloco?"). VALE NAO garante que o take de origem nao foi
    regravado no mesmo nome: isso e da `assinatura` de tamanho e data, que mora no `plano`.

    DESCONHECIDO e a resposta honesta quando o indice nao diz: de antes do campo, ilegivel ou
    ausente. Quem le deve tratar como "nao sei", e nao como VALE nem como VELHO."""
    if not os.path.isfile(os.path.join(pasta(cd), arquivo)):
        return FALTA
    ind = _ler(os.path.join(pasta(cd), INDICE), {})
    itens = ind.get("itens") if isinstance(ind, dict) else None
    item = (itens or {}).get(arquivo) if isinstance(itens, dict) else None
    gravada = item.get("assinatura_clipe") if isinstance(item, dict) else None
    if not gravada or not assinatura_do_clipe:
        return DESCONHECIDO
    return VALE if gravada == assinatura_do_clipe else VELHO


def estado_do_clipe(cd, clipe):
    u"""`estado` do proxy e da miniatura de um clipe de VIDEO do documento de edicao (o que carrega
    `id` e `assinatura`). Devolve {"proxy": ..., "quadro": ...}.

    Clipe de audio nao tem bloco nem miniatura: caminho_do_proxy devolve a narracao e aqui levanta
    ValueError, em vez de responder VALE sobre um arquivo que nunca teve assinatura de clipe."""
    rel = caminho_do_proxy(cd, clipe)[len(PASTA) + 1:]
    m = re.match(r"^clip_(\d+)\.mp4$", rel)
    if not m:
        raise ValueError(u"estado_do_clipe e so para clipe de bloco; %r e %s" % (clipe.get("id"), rel))
    ass = (clipe or {}).get("assinatura")
    return {"proxy": estado(cd, rel, ass),
            "quadro": estado(cd, "quadros/%02d.jpg" % int(m.group(1)), ass)}


# ---------- a onda ----------
def _onda(wav, saida):
    u"""Amplitude por 20 ms da narracao, lista de 0 a 1, para a trilha de audio do editor.

    Sai do PCM decodificado, nao do astats do ffmpeg: astats por janela exige um filtro por janela
    e um parse de log, e a narracao tem 74 s, ou seja 3.710 janelas. Decodificar em 8 kHz mono da
    1,2 MB de bytes e o maximo por janela sai em Python em milissegundos."""
    p = subprocess.run([_ff(), "-hide_banner", "-loglevel", "error", "-nostdin", "-i", wav,
                        "-vn", "-ac", "1", "-ar", str(TAXA_ONDA), "-f", "s16le", "-"],
                       stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p.returncode or not p.stdout:
        raise RuntimeError((p.stderr or b"")[-500:].decode("utf-8", "replace") or u"ffmpeg calado")
    import array
    a = array.array("h")
    bruto = p.stdout
    a.frombytes(bruto[:len(bruto) - (len(bruto) % 2)])
    janela = int(TAXA_ONDA * PASSO_ONDA)
    # O numero de amostras vem da duracao, nao do que o decoder devolveu: o editor desenha a onda
    # contra a regua do programa, e um quadro de sobra desalinharia o fim da trilha.
    n = int(round(len(a) / float(janela)))
    fora = []
    for i in range(n):
        p0 = i * janela
        trecho = a[p0:p0 + janela]
        fora.append(round(max(abs(v) for v in trecho) / 32768.0, 4) if len(trecho) else 0.0)
    _gravar(saida, fora)


# ---------- gerar ----------
def _rodar(t):
    if t["cmd"][0] == "onda":
        _onda(t["cmd"][1], t["cmd"][2])
        return
    d = os.path.dirname(t["cmd"][-1])
    if d:
        # exist_ok porque duas tarefas da mesma onda escrevem em quadros/ ao mesmo tempo: sem isto
        # a segunda morria com "[Errno 17] File exists" e a miniatura virava falha fantasma.
        os.makedirs(d, exist_ok=True)
    p = subprocess.run(t["cmd"], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    if p.returncode or not os.path.exists(t["cmd"][-1]) or not os.path.getsize(t["cmd"][-1]):
        # O ffmpeg com -y ja escreveu cabecalho quando falha no meio, e um proxy truncado faz a
        # previa tocar meio bloco sem avisar ninguem.
        try:
            os.remove(t["cmd"][-1])
        except OSError:
            pass
        raise RuntimeError((p.stderr or b"")[-500:].decode("utf-8", "replace") or
                           u"ffmpeg saiu %d sem mensagem" % p.returncode)


def gerar(cd, od, forcar=False):
    u"""Gera o que falta da pasta _proxy/ e devolve o que gerou.

    Idempotente e retomavel: arquivo cujo `_indice.json` tem a assinatura de agora e que esta no
    disco nao e refeito. `forcar=True` refaz tudo. Take que nao existe vira falha registrada no
    indice, nunca excecao: num criativo de 13 blocos, um take renomeado derrubava o lote inteiro e
    deixava a pasta pela metade, sem dizer qual bloco era o problema.

    Devolve {"gerados", "mantidos", "falhas", "segundos", "bytes"}."""
    t0 = time.time()
    pr = pasta(cd)
    if not os.path.isdir(pr):
        os.makedirs(pr)
    velho = _ler(os.path.join(pr, INDICE), {}) or {}
    ind = {} if forcar else dict(velho.get("itens") or {})
    tarefas = _tarefas(cd, od)
    gerados, mantidos, falhas = [], [], []

    fila = []
    for t in tarefas:
        if t["origem"] and not os.path.exists(t["origem"]):
            falhas.append({"arquivo": t["arquivo"],
                           "motivo": u"arquivo de origem nao existe: %s" % os.path.basename(
                               t["origem"])})
            continue
        atual = ind.get(t["arquivo"]) or {}
        if (not forcar and atual.get("assinatura") == t["assinatura"]
                and os.path.exists(os.path.join(pr, t["arquivo"]))):
            mantidos.append(t["arquivo"])
            if t["clipe"] and atual.get("assinatura_clipe") != t["clipe"]:
                # Indice de antes do campo (ou o hdr do inventario mudou): a `assinatura` bate, ou seja,
                # o proxy foi feito deste take, desta janela e desta cadeia, que e o que o clipe diz.
                # Carimba sem gastar um ffmpeg. O criativo 90-fase0-trocar-take tem um indice versao 1
                # (18/11/2026 16:23) com 47 itens: 13 clipes, 13 miniaturas, 19 takes, narracao e onda.
                # Refaze-los so por falta do campo custaria a pasta inteira (469,6 s medidos em
                # 18/11/2026 no criativo de 13 blocos e 15 takes) para aprender o que o indice ja prova.
                ind[t["arquivo"]] = dict(atual, assinatura_clipe=t["clipe"])
        else:
            fila.append(t)

    # O bloco que falhou leva a miniatura dele embora, calada: a onda 1 nao roda um ffmpeg contra
    # um arquivo que nao existe, e a lista de falhas aponta o bloco uma vez so, com o motivo de
    # verdade, em vez de repetir o mesmo defeito em dois nomes.
    caidos = set(f["arquivo"] for f in falhas)

    def onda(tarefas_da_onda):
        if not tarefas_da_onda:
            return
        with ThreadPoolExecutor(max_workers=max(1, MAX_FFMPEG)) as pool:
            for t, erro in zip(tarefas_da_onda, pool.map(_tentar, tarefas_da_onda)):
                if erro:
                    falhas.append({"arquivo": t["arquivo"], "motivo": erro})
                    caidos.add(t["arquivo"])
                    ind.pop(t["arquivo"], None)
                else:
                    gerados.append(t["arquivo"])
                    ind[t["arquivo"]] = {"assinatura": t["assinatura"],
                                         "bytes": os.path.getsize(os.path.join(pr, t["arquivo"]))}
                    if t["clipe"]:
                        ind[t["arquivo"]]["assinatura_clipe"] = t["clipe"]

    onda([t for t in fila if not t["depende"]])
    onda([t for t in fila if t["depende"] and t["depende"] not in caidos])

    nomes = set(t["arquivo"] for t in tarefas)
    for a in list(ind):
        if a not in nomes:
            ind.pop(a)                      # bloco que saiu da timeline nao segue no indice
    bytes_ = sum(os.path.getsize(os.path.join(raiz, a))
                 for raiz, _, arqs in os.walk(pr) for a in arqs)
    _gravar(os.path.join(pr, INDICE),
            {"versao": VERSAO, "quando": time.strftime("%Y-%m-%d %H:%M"), "itens": ind,
             "falhas": {f["arquivo"]: f["motivo"] for f in falhas}})
    return {"gerados": gerados, "mantidos": mantidos, "falhas": falhas,
            "segundos": round(time.time() - t0, 2), "bytes": bytes_}


def _tentar(t):
    try:
        _rodar(t)
        return None
    except Exception as ex:
        return u"%s" % ex


def limpar(cd):
    u"""Apaga a pasta _proxy/ e so ela. O resto do criativo (final.mp4, timeline, narracao,
    quadros/ do inventario) fica de pe: proxy e sempre regeravel, o criativo nao."""
    shutil.rmtree(pasta(cd), ignore_errors=True)
