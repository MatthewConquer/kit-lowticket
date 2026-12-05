# -*- coding: utf-8 -*-
u"""Arquivar uma oferta que ja esta no ar: tirar o intermediario pesado e deixar o produto.

A conta que decide isto e por PECA, e quem instalou faz a dele. Pesos tipicos de UMA oferta:
o PNG de uma pagina de entregavel pesa alguns MB, e um entregavel de 30 paginas passa de
200 MB; dentro de CONSTRUCAO/ as fatias grandes sao, em ordem, Entregavel/, Criativos/,
Bonus/, Mockups/ e Depoimentos/, todas na casa das centenas de MB por oferta. Do outro lado
da balanca, src/ + docs/ de uma oferta cabem em menos de um MB e sao a RECEITA que gera todo
esse PNG, e o PDF montado, na casa das dezenas de MB, e o PRODUTO que o comprador baixa.
Multiplique o peso da peca pelo numero de ofertas que voce tem no ar e compare com o seu
disco: a partir de algumas dezenas de ofertas no ar, o PNG intermediario passa a ser a maior
fatia da pasta, e a receita que sabe gerar tudo de novo e uma fracao de um por cento dela.

Daqui sai o desenho inteiro: a saida e reproduzivel, a receita e o produto nao. Entao o que
sai e PNG de pagina, mockup, depoimento, take e narracao; o que nunca sai e PDF, pagina/,
src/, docs/ e os arquivos de controle da raiz.

Duas funcoes, e a primeira nao apaga nada: `planejar` so conta e pesa, `executar` apaga as
categorias pedidas por chave. A passada real e sempre a mao, pelo painel, com o plano na
frente: nada aqui roda sozinho nem em segundo plano.
"""
from __future__ import unicode_literals
import io
import json
import os
import time

from motor import config

MANIFESTO = "_arquivado.json"

# Pastas da raiz da oferta que nao sao tocadas por nenhuma categoria: a receita (src, docs) e a
# pagina que o comprador abre. src/ + docs/ nao chegam a um MB e geram todo o PNG da oferta.
PASTAS_INTOCAVEIS = ("src", "docs", "pagina")
# Arquivos de controle que o motor e o painel leem para saber o que a oferta e.
ARQUIVOS_INTOCAVEIS = ("entrega.md", "meta.json", "_qa.json", "_qa.md", MANIFESTO)
# Extensoes que ficam dentro de Mockups/ e Depoimentos/: a escolha e o inventario, nao a imagem.
TEXTO = (".json", ".md")

CATEGORIAS = (
    ("entregavel_png", u"Páginas do entregável (PNG)", True),
    ("bonus_png", u"Páginas dos bônus (PNG)", True),
    ("mockups", u"Mockups", True),
    ("depoimentos", u"Depoimentos", True),
    ("takes", u"Takes de UGC", True),
    ("wav", u"Narração limpa (.wav)", True),
    # O unico que nasce desmarcado: o final.mp4 pode ser a peca que esta rodando no anuncio agora.
    # Sao 2,7 GB em 29 arquivos, pouco peso para o risco de tirar um criativo do ar.
    ("criativos_finais", u"Criativos finais (final.mp4)", False),
)

TITULOS = {c: t for c, t, _ in CATEGORIAS}
PADROES = {c: p for c, _, p in CATEGORIAS}

SEM_PDF = (u"o livro não foi montado: sem nenhum PDF na oferta, o PNG É o produto, "
           u"não é intermediário")


class Recusado(Exception):
    u"""A oferta nao passou numa das tres travas. Nenhum arquivo foi tocado."""


def peso(b):
    u"""Bytes em texto curto, com virgula decimal, como o resto do painel escreve numero."""
    for lim, suf in ((1e9, "GB"), (1e6, "MB"), (1e3, "kB")):
        if b >= lim:
            return (u"%.1f %s" % (b / lim, suf)).replace(".", ",")
    return u"%d B" % b


def _partes(rel):
    return rel.replace(os.sep, "/").split("/")


def _protegido(rel):
    u"""O que nunca sai, nem se a chave da categoria vier na lista.

    Esta e a lista de negacao do documento, e ela e conferida DENTRO do executar, arquivo por
    arquivo, nao so na hora de montar a categoria: a categoria pode mudar de seletor um dia, e
    o que protege o produto tem de valer de qualquer jeito. O PDF e o caso vivo disso: ele mora
    dentro de Entregavel/, do lado dos PNG que saem.
    """
    p = _partes(rel)
    nome = p[-1].lower()
    if nome.endswith(".pdf"):
        return True
    if p[0].lower() in PASTAS_INTOCAVEIS:
        return True
    if nome in ARQUIVOS_INTOCAVEIS or nome.startswith("persona."):
        return True
    if len(p) == 1 and (nome.endswith(".md") or nome.endswith(".json")):
        # qualquer .md ou .json na raiz da oferta: o inventario, a procedencia, os precos
        return True
    return False


def _chave_do(rel):
    u"""A categoria de um arquivo, ou None se ele nao e arquivavel por nenhuma."""
    p = _partes(rel)
    topo = p[0].lower()
    nome = p[-1].lower()
    ext = os.path.splitext(nome)[1]
    if topo == "entregavel":
        return "entregavel_png" if ext == ".png" else None
    if topo == "bonus":
        return "bonus_png" if ext == ".png" else None
    if topo in ("mockups", "depoimentos"):
        return None if ext in TEXTO else ("mockups" if topo == "mockups" else "depoimentos")
    if topo == "criativos":
        if len(p) > 2 and p[1].lower() == "takes":
            return "takes"
        if ext == ".wav" and nome.startswith("narracao_limpa"):
            return "wav"
        if nome == "final.mp4":
            return "criativos_finais"
    return None


def _varrer(pasta):
    u"""(por_chave, tem_pdf). Uma unica caminhada: a oferta grande tem 19 mil arquivos."""
    por_chave = {c: [] for c, _, _ in CATEGORIAS}
    tem_pdf = False
    for raiz, _, arqs in os.walk(pasta):
        for a in arqs:
            cheio = os.path.join(raiz, a)
            rel = os.path.relpath(cheio, pasta)
            if a.lower().endswith(".pdf"):
                tem_pdf = True
            if _protegido(rel):
                continue
            k = _chave_do(rel)
            if k:
                por_chave[k].append(cheio)
    return por_chave, tem_pdf


def _tamanho(caminho):
    try:
        return os.path.getsize(caminho)
    except OSError:
        return 0


def parece_oferta(pasta):
    u"""Trava 2: pasta vazia ou caminho errado nao e oferta.

    Basta um dos tres sinais, porque oferta em idioma novo nasce sem o meta.json do garimpo e
    oferta antiga pode nao ter ENTREGA.md ainda. Os tres juntos nao existem em nenhuma pasta
    que nao seja oferta.
    """
    return (os.path.isfile(os.path.join(pasta, "ENTREGA.md"))
            or os.path.isfile(os.path.join(pasta, "meta.json"))
            or os.path.isdir(os.path.join(pasta, "src")))


def _conferir(pasta):
    u"""As travas 1 e 2, antes de qualquer leitura de arquivo. Devolve o caminho resolvido."""
    p = os.path.realpath(pasta)
    raiz = os.path.realpath(config.OFERTAS_DIR)
    # realpath nos dois lados: sem isso um caminho com ".." no meio comeca com a raiz certa e
    # termina em outro disco. A raiz em si nao e uma oferta, e uma oferta e uma pasta dentro dela.
    if p == raiz or not p.startswith(raiz + os.sep):
        raise Recusado(u"%s está fora de OFERTAS_DIR (%s)" % (p, raiz))
    if not os.path.isdir(p):
        raise Recusado(u"%s não existe" % p)
    if not parece_oferta(p):
        raise Recusado(u"%s não parece uma oferta (sem ENTREGA.md, sem meta.json e sem src/)" % p)
    return p


def planejar(pasta):
    u"""As categorias arquivaveis desta oferta, com peso e contagem. NAO apaga nada.

    E o primeiro clique do painel, e e leitura pura: nenhum caminho daqui chama remove. Quem
    confere isso e o teste que conta arquivos e bytes antes e depois.

    Devolve [{"chave", "titulo", "arquivos", "bytes", "padrao", "impedimento"}], na ordem de
    CATEGORIAS. A contagem usa o mesmo filtro do executar, entao o peso que o operador le e o
    peso que vai sair de verdade.
    """
    pasta = os.path.abspath(pasta)
    por_chave, tem_pdf = _varrer(pasta) if os.path.isdir(pasta) else ({c: [] for c, _, _ in CATEGORIAS}, False)
    saida = []
    for chave, titulo, padrao in CATEGORIAS:
        arqs = por_chave[chave]
        imp = None
        if chave in ("entregavel_png", "bonus_png") and not tem_pdf:
            imp = SEM_PDF
        saida.append({"chave": chave, "titulo": titulo, "arquivos": len(arqs),
                      "bytes": sum(_tamanho(a) for a in arqs),
                      "padrao": padrao, "impedimento": imp})
    return saida


def executar(pasta, chaves):
    u"""Apaga SO as categorias pedidas por chave. Escreve o manifesto. Devolve o que saiu.

    Tres travas, nesta ordem, e nenhuma delas apaga nada antes de decidir:
      1. so dentro de config.OFERTAS_DIR, comparado por realpath (os ".." nao passam);
      2. so pasta que parece oferta (ENTREGA.md, meta.json ou src/);
      3. entregavel_png e bonus_png sao recusadas se a oferta nao tem nenhum PDF: se o livro
         nunca foi montado, o PNG e o produto. E isto que protege a versao traduzida que ainda
         nao foi lancada.
    Chave que nao existe e ignorada em silencio, para um formulario velho ou um nome trocado
    nunca apagar a categoria errada.

    Devolve {"quando", "arquivos", "bytes", "categorias": [...], "recusadas": [...],
    "falhas": [...]}. Arquivar duas vezes nao da erro: a segunda passada acha zero arquivo e
    acrescenta uma entrada nova ao manifesto.
    """
    p = _conferir(pasta)
    por_chave, tem_pdf = _varrer(p)
    pedidas = [c for c in chaves if c in TITULOS]
    cats, recusadas, falhas = [], [], []
    for chave, titulo, _ in CATEGORIAS:
        if chave not in pedidas:
            continue
        if chave in ("entregavel_png", "bonus_png") and not tem_pdf:
            recusadas.append({"chave": chave, "titulo": titulo, "motivo": SEM_PDF})
            continue
        n = b = 0
        for a in por_chave[chave]:
            rel = os.path.relpath(a, p)
            if _protegido(rel):                  # cinto e suspensorio: o varrer ja filtrou
                continue
            t = _tamanho(a)
            try:
                os.remove(a)
            except OSError as ex:
                falhas.append(u"%s: %s" % (rel, ex))
                continue
            n += 1
            b += t
        cats.append({"chave": chave, "titulo": titulo, "arquivos": n, "bytes": b})
    res = {"quando": time.strftime("%Y-%m-%d %H:%M:%S"),
           "arquivos": sum(c["arquivos"] for c in cats),
           "bytes": sum(c["bytes"] for c in cats),
           "categorias": cats, "recusadas": recusadas, "falhas": falhas}
    _anotar(p, res)
    return res


def _anotar(pasta, res):
    u"""Acrescenta a passada ao _arquivado.json da raiz da oferta.

    Manifesto ilegivel (meio escrito, editado a mao) nao vira excecao depois de o arquivo ja ter
    saido: o que foi apagado foi apagado, e perder a anotacao e menos grave do que estourar na
    cara do operador sem dizer o que aconteceu. A passada velha, nesse caso, fica em
    _arquivado-quebrado.json.
    """
    alvo = os.path.join(pasta, MANIFESTO)
    m = {"passadas": []}
    if os.path.exists(alvo):
        try:
            with io.open(alvo, encoding="utf-8") as f:
                velho = json.load(f)
            if isinstance(velho.get("passadas"), list):
                m = velho
        except (ValueError, OSError):
            try:
                os.rename(alvo, os.path.join(pasta, "_arquivado-quebrado.json"))
            except OSError:
                pass
    m["passadas"].append(res)
    try:
        with io.open(alvo, "w", encoding="utf-8") as f:
            f.write(json.dumps(m, ensure_ascii=False, indent=2))
    except OSError:
        pass


def resumo(res):
    u"""Uma linha para o aviso do painel e para o telegram. Usa a chave, nao o titulo: e a chave
    que aparece no manifesto e nas caixas do formulario, e e por ela que o operador procura."""
    partes = [u"%s: %d arquivo(s), %s" % (c["chave"], c["arquivos"], peso(c["bytes"]))
              for c in res["categorias"]]
    if res["recusadas"]:
        partes.append(u"recusadas: " + u", ".join(c["chave"] for c in res["recusadas"]))
    if res["falhas"]:
        partes.append(u"%d falha(s)" % len(res["falhas"]))
    return u"%s liberado(s) em %d arquivo(s)%s" % (peso(res["bytes"]), res["arquivos"],
                                                   (u" · " + u" · ".join(partes)) if partes else u"")
