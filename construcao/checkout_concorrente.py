# -*- coding: utf-8 -*-
"""O checkout do concorrente, visitado como um navegador comum, para modelar os order bumps dele.

    python3 checkout_concorrente.py <oferta_dir>
    python3 checkout_concorrente.py --reusar <oferta_dir>     oferta já construída (refazer-bumps) ou tradução (levar-idioma): ver reusar()

A página de vendas dele já está salva crua em pagina.html (na pasta da concepção do garimpo, ou em
00-origem/ quando a construção a copiou). Daqui saem os links das plataformas de checkout conhecidas,
e cada um é visitado uma vez, com cabeçalhos de navegador:

    <oferta_dir>/00-origem/checkout/NN-<dominio>.html   o checkout como o comprador o vê
    <oferta_dir>/00-origem/checkout/_lista.txt          n, url, arquivo e tamanho, ou o motivo de faltar
    <oferta_dir>/00-origem/checkout/_bumps.json         os bumps dele como fato, lidos por código (checkout_bumps.py)

Medido em 8 plataformas: 6 respondem a um GET simples (o bump vem no HTML ou num JSON embutido, com o
nome, o status ativo, o preço e a url da capa) e 2 recusam com 403. Recusa e erro de rede NÃO derrubam
o passo: entram no _lista.txt com o motivo, e quem lê a pasta trabalha com o que veio. Rodar de novo
não baixa outra vez o que já está gravado.
"""
import io, json, os, re, shutil, sys, time, urllib.parse
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from garimpo.baixar_pagina import baixar
from motor import config
from construcao import checkout_bumps

# Os domínios medidos. Responderam 200: cakto, hotmart, wiapy, processamentoseguro, mycartpanda, kiwify.
# Responderam 403 (ficam anotados como pendência, sem navegador headless no servidor): kirvano, wiven.
PLATAFORMAS = (u"pay.cakto.com.br", u"pay.hotmart.com", u"pay.wiapy.com",
               u"checkout.processamentoseguro.shop", u"mycartpanda.com", u"pay.kiwify.com.br",
               u"pay.kirvano.com", u"checkout.wiven.com.br")
MAX = 8                                  # uma página de vendas não tem mais checkouts do que isto
PASTA_CHECKOUT = os.path.join("00-origem", "checkout")
PAUSA = 0.4                              # entre uma visita de verdade e a próxima
_URL = re.compile(r"https?://[^\s\"'<>()\[\]{}\\]+", re.I)
_FIM = u".,;:!?"                         # pontuação que gruda no fim de uma url escrita no meio do texto
_NOME = re.compile(r"[^a-z0-9.-]+")


def _dominio(url):
    """O host do link, sem porta e em minúsculas ('pay.cakto.com.br')."""
    return urllib.parse.urlparse(url).netloc.split(u"@")[-1].split(u":")[0].lower()


def _de_plataforma(url):
    d = _dominio(url)
    return any(d == p or d.endswith(u"." + p) for p in PLATAFORMAS)


def _chave(url):
    """O que faz dois links serem o mesmo checkout: host e caminho, sem query nem barra no fim. Na Hotmart o
    ?off= fica: é ele que separa o checkout do básico do checkout do completo no mesmo produto."""
    p = urllib.parse.urlparse(url)
    chave = _dominio(url) + u"/" + p.path.strip(u"/")
    if _dominio(url) == u"pay.hotmart.com":
        off = urllib.parse.parse_qs(p.query).get("off")
        if off and off[0]: chave += u"?off=" + off[0]
    return chave


_RX_JSON = re.compile(r"<script[^>]*type=[\"']application/json[\"'][^>]*>(.*?)</script>", re.S | re.I)


def _ocultos(html):
    """Quantas vezes cada checkout aparece dentro de bloco marcado como invisível no JSON do construtor de página
    ("visivel": false no __PV_DATA__). Nasceu do popup de upgrade que vem pronto no modelo do construtor: os
    mesmos dois links pay.kirvano.com, de outro produto, aparecem iguais em dezenas de páginas de concorrentes
    diferentes, sempre escondidos."""
    cont = {}

    def andar(o, oculto, prof=0):
        if prof > 60: return
        if isinstance(o, dict):
            oculto = oculto or o.get("visivel") is False or o.get("visible") is False or o.get("hidden") is True
            for v in o.values(): andar(v, oculto, prof + 1)
        elif isinstance(o, list):
            for v in o: andar(v, oculto, prof + 1)
        elif oculto and isinstance(o, str):
            for bruto in _URL.findall(o):
                url = bruto.rstrip(_FIM)
                if _de_plataforma(url): cont[_chave(url)] = cont.get(_chave(url), 0) + 1

    for m in _RX_JSON.finditer(html or u""):
        try: andar(json.loads(m.group(1)), False)
        except ValueError: continue
    return cont


def links(html):
    """Os links de checkout que aparecem no html, na ordem da página e sem repetir. Fica de fora o link sem
    caminho ('https://pay.hotmart.com' numa lista de prefixos de um script) e o que só existe em bloco
    invisível da página (_ocultos)."""
    texto = (html or u"").replace(u"\\/", u"/").replace(u"&amp;", u"&")
    achados = []
    for bruto in _URL.findall(texto):
        url = bruto.rstrip(_FIM)
        if not url or not _de_plataforma(url): continue
        p = urllib.parse.urlparse(url)
        if not p.path.strip(u"/") and not p.query: continue
        achados.append(url)
    vezes = {}
    for url in achados: vezes[_chave(url)] = vezes.get(_chave(url), 0) + 1
    ocultos = _ocultos(html) if achados else {}
    vistos, saida = set(), []
    for url in achados:
        chave = _chave(url)
        if chave in vistos: continue
        vistos.add(chave)
        if ocultos.get(chave, 0) >= vezes[chave]: continue     # só aparece escondido: não é checkout desta página
        saida.append(url)
    return saida


def _gravar(caminho, texto):
    tmp = caminho + u".tmp"
    with io.open(tmp, "w", encoding="utf-8") as f: f.write(texto)
    os.replace(tmp, caminho)


def _motivo(e):
    """Por que o checkout não veio, em uma linha (403 da Kirvano e da Wiven, timeout, DNS)."""
    codigo = getattr(e, "code", None)
    if codigo: return u"HTTP %s (%s)" % (codigo, getattr(e, "reason", u"") or type(e).__name__)
    return u"%s: %s" % (type(e).__name__, e)


def baixar_todos(destino, ls, baixador=None):
    """Visita cada link e grava o html; devolve os arquivos que existem no fim, e escreve o _lista.txt.

    `baixador` entra por parâmetro para o teste não tocar na rede; o padrão é a visita da casa.
    """
    baixador = baixador or baixar
    pausa = PAUSA if baixador is baixar else 0      # baixador injetado não espera
    os.makedirs(destino, exist_ok=True)
    linhas, arquivos = [], []
    for i, url in enumerate(ls[:MAX], 1):
        nome = u"%02d-%s.html" % (i, _NOME.sub(u"-", _dominio(url)) or u"checkout")
        alvo = os.path.join(destino, nome)
        if not os.path.exists(alvo):
            try:
                html = baixador(url)
            except Exception as e:
                linhas.append(u"%02d\t%s\t(não veio)\t%s" % (i, url, _motivo(e)))
                continue
            _gravar(alvo, html)
            if pausa: time.sleep(pausa)
        arquivos.append(nome)
        linhas.append(u"%02d\t%s\t%s\t%d bytes" % (i, url, nome, os.path.getsize(alvo)))
    _gravar(os.path.join(destino, "_lista.txt"), u"\n".join(linhas) + u"\n")
    return arquivos


def _da_entrada(oferta_dir, campo):
    """Os valores de entrada[campo] dos tickets desta oferta, sem repetir, na ordem dos arquivos da fila."""
    fila, raiz = config.FILA_DIR, config.OFERTAS_DIR
    alvo = os.path.normcase(os.path.normpath(os.path.abspath(oferta_dir)))
    saida = []
    if not os.path.isdir(fila): return saida
    for f in sorted(os.listdir(fila)):
        if not f.endswith(".json"): continue
        try:
            with io.open(os.path.join(fila, f), encoding="utf-8") as fh: t = json.load(fh)
        except Exception:
            continue
        if not isinstance(t, dict) or not t.get("oferta"): continue
        p = os.path.normcase(os.path.normpath(os.path.abspath(os.path.join(raiz, t["oferta"]))))
        if p != alvo: continue
        d = (t.get("entrada") or {}).get(campo) or u""
        if d and d not in saida: saida.append(d)
    return saida


def _concepcoes(oferta_dir):
    """As pastas de concepção dos tickets desta oferta (é lá que o garimpo deixou o pagina.html)."""
    return _da_entrada(oferta_dir, "concepcao_dir")


def origens(oferta_dir):
    """As pastas de origem desta oferta quando ela é tradução (o origem_dir que o levar_idioma grava na entrada).
    O caminho gravado é absoluto; a mesma pasta dentro de OFERTAS_DIR/CONSTRUCAO vale primeiro (fila e ofertas
    copiadas para outro lugar continuam achando a origem certa)."""
    out = []
    for d in _da_entrada(oferta_dir, "origem_dir"):
        for c in (os.path.join(config.OFERTAS_DIR, "CONSTRUCAO", os.path.basename(os.path.normpath(d))), d):
            if os.path.isdir(c) and c not in out: out.append(c); break
    return out


def salvo(oferta_dir):
    """O checkout dele já foi visitado nesta pasta: a visita grava o _lista.txt sempre, até quando nada veio."""
    return os.path.exists(os.path.join(oferta_dir, PASTA_CHECKOUT, "_lista.txt"))


def pagina_html(oferta_dir):
    """O pagina.html cru do concorrente: na própria oferta, ou na pasta da concepção do ticket."""
    p = os.path.join(oferta_dir, "00-origem", "pagina.html")
    if os.path.exists(p): return p
    for d in _concepcoes(oferta_dir):
        q = os.path.join(d, "pagina.html")
        if os.path.exists(q): return q
    return u""


def _fato(oferta_dir):
    """Grava o _bumps.json (o fato que o passo bumps e o painel leem). Erro na leitura não derruba o passo:
    o checkout_bumps grava o estado erro_extrator, e o que escapar disso só vira linha no log."""
    try:
        print(checkout_bumps.resumo(checkout_bumps.gravar(oferta_dir)))
    except Exception as ex:
        print(u"_bumps.json não gravado: %s: %s" % (type(ex).__name__, ex))


def herdar_operador(oferta_dir):
    """Tradução: o que o operador informou do checkout dele na origem (o _bumps_operador.json) vale aqui também, porque
    o concorrente é o mesmo; o passo bumps modela os bumps dele no idioma e na moeda desta pasta. A pasta que já tem o
    seu fica com o seu. Devolve a origem de onde copiou, ou None."""
    if checkout_bumps.ler_operador(oferta_dir) is not None: return None
    for o in origens(oferta_dir):
        if checkout_bumps.ler_operador(o) is None: continue
        destino = os.path.join(oferta_dir, PASTA_CHECKOUT)
        os.makedirs(destino, exist_ok=True)
        shutil.copy2(os.path.join(o, PASTA_CHECKOUT, checkout_bumps.OPERADOR), os.path.join(destino, checkout_bumps.OPERADOR))
        print(u"os bumps dele que o operador informou na origem %s valem aqui também" % o)
        return o
    return None


def reusar(oferta_dir, baixador=None):
    """O bumps-checkout de uma oferta JÁ construída (fluxo refazer-bumps) ou traduzida (levar-idioma): a rede só quando
    nada está salvo.
    (0) tradução sem o que o operador informou do checkout dele: o da origem vem junto (herdar_operador);
    (1) checkout salvo nesta pasta: nada é visitado, só o fato é relido (o extrator pode ter melhorado);
    (2) tradução sem checkout salvo: copia o 00-origem/checkout da origem (a página dele é a mesma) e relê o fato;
    (3) nada salvo aqui nem na origem: a visita de sempre (main). Devolve 0 sempre, como o main."""
    destino = os.path.join(oferta_dir, PASTA_CHECKOUT)
    herdar_operador(oferta_dir)
    if salvo(oferta_dir):
        print(u"checkout já salvo em %s: nenhum link visitado, só o fato relido" % destino)
        _fato(oferta_dir)
        return 0
    for o in origens(oferta_dir):
        if not salvo(o): continue
        shutil.copytree(os.path.join(o, PASTA_CHECKOUT), destino, dirs_exist_ok=True)
        print(u"checkout copiado da origem %s: nenhum link visitado" % o)
        _fato(oferta_dir)
        return 0
    print(u"nenhum checkout salvo nesta pasta%s: visitando os links da página dele" % (u" nem na origem" if origens(oferta_dir) else u""))
    return main(oferta_dir, baixador)


def main(oferta_dir, baixador=None):
    """Acha o pagina.html da origem, extrai os links de checkout, visita cada um e grava o fato dos bumps.
    Devolve 0 sempre: oferta sem checkout acessível é um resultado, não uma falha, e o fluxo segue sem order bump.
    """
    destino = os.path.join(oferta_dir, "00-origem", "checkout")
    p = pagina_html(oferta_dir)
    if not p:
        os.makedirs(destino, exist_ok=True)
        _gravar(os.path.join(destino, "_lista.txt"), u"(sem pagina.html do concorrente: nada a visitar)\n")
        print(u"sem pagina.html do concorrente; nenhum checkout visitado")
        _fato(oferta_dir)
        return 0
    with io.open(p, encoding="utf-8", errors="replace") as f: html = f.read()
    ls = links(html)
    if not ls:
        os.makedirs(destino, exist_ok=True)
        _gravar(os.path.join(destino, "_lista.txt"),
                u"(nenhum link de checkout conhecido em %s)\n" % os.path.basename(p))
        print(u"nenhum link de checkout conhecido em %s" % p)
        _fato(oferta_dir)
        return 0
    arquivos = baixar_todos(destino, ls, baixador)
    print(u"%d link(s) de checkout, %d arquivo(s) em %s" % (len(ls), len(arquivos), destino))
    _fato(oferta_dir)
    return 0


if __name__ == "__main__":
    if len(sys.argv) == 3 and sys.argv[1] == "--reusar":
        sys.exit(reusar(sys.argv[2]))
    sys.exit(main(sys.argv[1]))
