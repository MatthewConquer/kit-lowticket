# -*- coding: utf-8 -*-
u"""O banco de UGC da casa: quem são, quanto duram, em que resolução.

O NOME do arquivo é o esquema (<cena>-<sexo>-<faixa>-<NN>[-fiverr].mp4), e é por ele que a tela filtra
sem abrir CSV nenhum. Foi para isso que a nomenclatura de máquina foi escolhida em 15/11.

Duração e resolução NÃO saem dos CSV: o _INDICE.csv traz a duração do arquivo ORIGINAL, antes do corte
de 60 s, e estaria errada para 24 dos 50. Saem de ffprobe uma vez e ficam em _banco.json ao lado das
pastas, porque medir os 50 a cada abertura de tela levaria dezenas de segundos.

O banco não é uniforme, medido em 16/11: duração de 21,6 s a 60,0 s e seis resoluções, de 404x720 a
1080x1920. Por isso `listar` tem `minimo_s`: a tela precisa esconder o que não cabe na narração.
"""
import io
import json
import os
import re
import subprocess

from motor import config

PASTA = u"Banco de UGC"
CACHE = u"_banco.json"

CENAS = (u"rua", u"carro", u"colo", u"saude", u"casa", u"trab")
SEXOS = (u"f", u"m")
FAIXAS = (u"jovem", u"adulto", u"30", u"40", u"50")

_RX = re.compile(r"^(?P<cena>[a-z]+)-(?P<sexo>[fm])-(?P<faixa>[a-z0-9]+)-(?P<n>\d+)(?P<marca>-fiverr)?\.mp4$")


def raiz():
    return os.path.join(config.OFERTAS_DIR, PASTA)


def partes(arquivo):
    u"""As partes do nome, ou None quando o arquivo não segue o esquema do banco."""
    m = _RX.match(arquivo or u"")
    if not m:
        return None
    d = m.groupdict()
    if d[u"cena"] not in CENAS or d[u"faixa"] not in FAIXAS:
        return None
    return {u"cena": d[u"cena"], u"sexo": d[u"sexo"], u"faixa": d[u"faixa"], u"n": d[u"n"],
            u"marca": bool(d[u"marca"])}


def _medir(caminho):
    u"""(largura, altura, duração) por ffprobe. Trocado nos testes."""
    p = subprocess.run(
        [u"ffprobe", u"-v", u"error", u"-select_streams", u"v:0",
         u"-show_entries", u"stream=width,height", u"-show_entries", u"format=duration",
         u"-of", u"default=nw=1:nk=1", caminho],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    vals = [v for v in (p.stdout or u"").split() if v]
    try:
        return int(vals[0]), int(vals[1]), float(vals[2])
    except (IndexError, ValueError):
        return 0, 0, 0.0


def _varrer():
    u"""(pasta, arquivo, caminho) de cada mp4 do banco, em ordem.

    Pasta que comeca com sublinhado nao e cena: e maquinaria do proprio banco, como o
    _previa/ do construcao/previa_ugc.py. E ela guarda os arquivos com o MESMO nome dos
    UGC (saude-f-30-02.mp4), entao sem esta linha cada UGC apareceria duas vezes no
    inventario, uma delas apontando para a propria previa.
    """
    r = raiz()
    if not os.path.isdir(r):
        return []
    fora = []
    for pasta in sorted(os.listdir(r)):
        d = os.path.join(r, pasta)
        if not os.path.isdir(d) or pasta.startswith(u"_"):
            continue
        for arquivo in sorted(os.listdir(d)):
            if arquivo.lower().endswith(u".mp4"):
                fora.append((pasta, arquivo, os.path.join(d, arquivo)))
    return fora


def inventario(forcar=False):
    u"""O que se sabe de cada UGC. Mede só quem ainda não foi medido."""
    cache = os.path.join(raiz(), CACHE)
    antigo = {}
    if not forcar and os.path.exists(cache):
        try:
            with io.open(cache, encoding="utf-8") as f:
                antigo = json.load(f)
        except ValueError:
            antigo = {}
    novo, mudou = {}, False
    for pasta, arquivo, caminho in _varrer():
        p = partes(arquivo)
        if not p:
            continue
        st = os.stat(caminho)
        mtime, tam = int(st.st_mtime), st.st_size
        guardado = antigo.get(arquivo)
        # mtime e tamanho, e nao a presenca de uma duracao: o operador pode cortar um UGC e subir por
        # cima com o mesmo nome, e ai a duracao velha faria o conferir_par aprovar um par impossivel.
        if guardado and guardado.get(u"mtime") == mtime and guardado.get(u"tam") == tam:
            novo[arquivo] = guardado
            continue
        larg, alt, dur = _medir(caminho)
        novo[arquivo] = {u"pasta": pasta, u"cena": p[u"cena"], u"sexo": p[u"sexo"],
                         u"faixa": p[u"faixa"], u"largura": larg, u"altura": alt, u"duracao": dur,
                         u"mtime": mtime, u"tam": tam}
        mudou = True
    if (mudou or set(novo) != set(antigo)) and os.path.isdir(raiz()):
        with io.open(cache, "w", encoding="utf-8") as f:
            f.write(json.dumps(novo, ensure_ascii=False, indent=1, sort_keys=True))
    return novo


def _item(arquivo, dado):
    d = dict(dado)
    d[u"arquivo"] = arquivo
    d[u"caminho"] = os.path.join(raiz(), dado.get(u"pasta") or u"", arquivo)
    return d


def listar(cena=None, sexo=None, faixa=None, minimo_s=0.0):
    u"""Os UGC que servem ao filtro. minimo_s é a duração da narração: o que não cabe não aparece."""
    fora = []
    for arquivo, dado in sorted(inventario().items()):
        if cena and dado.get(u"cena") != cena:
            continue
        if sexo and dado.get(u"sexo") != sexo:
            continue
        if faixa and dado.get(u"faixa") != faixa:
            continue
        if minimo_s and (dado.get(u"duracao") or 0.0) < minimo_s:
            continue
        fora.append(_item(arquivo, dado))
    return fora


def achar(arquivo):
    dado = inventario().get(arquivo)
    return _item(arquivo, dado) if dado else None
