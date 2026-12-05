# -*- coding: utf-8 -*-
u"""Edição da página de venda de um app (o upsell), que não é a página da casa.

O `editar_pagina.py` assume o template da casa em cada função: dois planos com dois checkouts, a
matemática dos seis bônus, o pulso nos mockups, os cards com as classes de lá. Uma página de app
não tem nada disso, e mexer naquele módulo para servir aos dois quebraria as doze ofertas que já
usam. Então aqui é outro módulo, e ele parte de premissas diferentes:

- **uma oferta, um checkout**, sem plano básico e completo, sem âncora de bônus;
- a página pode vir de fora (a do Consultor da Reforma veio de um clone de WordPress), então a cor
  não está só no HTML: está também no CSS por elemento, que este módulo alcança;
- o bloco se liga e desliga, não se apaga: o Elementor identifica cada um por `data-id`;
- e a copy de app tem frase proibida por norma, que a tela avisa antes de salvar.

A fonte da verdade é o próprio arquivo, como no editor da casa. Não há JSON intermediário: o que
está na página é o que a tela mostra.
"""
import io
import json
import os
import re
import shutil
from html.parser import HTMLParser

from construcao import idiomas as I

PAGINA_REL = os.path.join(u"Upsell", u"pagina")
ARQ = u"index.html"
BACKUP = u"_original"
PALETA = u"paleta.json"
MARCA_INI = u"<!-- painel: head extra -->"
MARCA_FIM = u"<!-- /painel: head extra -->"
ESTILO_OFF = u'<style id="lt-blocos-off">[data-lt-off="1"]{display:none!important}</style>'

CHECKOUT_HOSTS = (u"pay.hotmart.com", u"pay.wiapy.com", u"pay.kiwify", u"checkout.", u"pay.")
HEX = re.compile(r"#[0-9A-Fa-f]{6}\b")
IGNORAR_TEXTO = {u"script", u"style", u"noscript", u"title"}

# as frases que a norma não deixa entrar numa página de app, e as duas que precisam estar
PROIBIDAS = [
    (u"exatidão", r"\b(exat[ao]s?|precis[ao]s?|garantid[ao]s?|sem erro|infalível|à prova de falhas)\b"),
    (u"orçamento", r"\b(orçamento|aprovação do pedido|vale como contrato)\b"),
    (u"substitui o profissional", r"\b(substitui (?:o|a) \w+|dispensa conferir|dispensa o \w+)\b"),
    (u"norma não lida", r"\b(segue a norma|norma ABNT|aprovado por|certificado pela ABNT)\b"),
    (u"número sem base", r"\b(economize \d+ ?%|em \d+ (?:minutos|segundos)|\d+ ?% de economia)\b"),
    (u"segurança absoluta", r"\b(100 ?% seguros?|nunca vaza|invulnerável)\b"),
]
EXIGIDAS = [
    (u"estimativa", r"\bestimativa"),
    (u"disclaimer do rodapé", r"\bnão (?:é|constitui|substitui)\b"),
]


# ---------------------------------------------------------------- caminhos

def pasta_pagina(pasta):
    return os.path.join(pasta, PAGINA_REL)


def caminho(pasta):
    return os.path.join(pasta_pagina(pasta), ARQ)


def existe(pasta):
    return os.path.exists(caminho(pasta))


def _css_externo(pasta):
    u"""Os CSS que a página usa e onde a cor literal costuma morar."""
    base = pasta_pagina(pasta)
    achados = []
    for raiz, dirs, arquivos in os.walk(base):
        # a copia de seguranca fica dentro da propria pasta: sem podar aqui, a segunda
        # edicao repintaria o backup junto e o restaurar devolveria a pagina ja alterada
        dirs[:] = [d for d in dirs if d != BACKUP]
        for a in arquivos:
            if a.endswith(u".css") and not a.startswith(u"_"):
                achados.append(os.path.join(raiz, a))
    return sorted(achados)


RX_LINK = re.compile(r"<link\b[^>]*>", re.I)
RX_REL_CSS = re.compile(r"rel=[\"']?stylesheet", re.I)
RX_HREF = re.compile(r"href=[\"']([^\"']+)[\"']", re.I)


def _css_carregado(pasta):
    u"""Os .css que o index.html de fato carrega, na ordem dos <link>.

    E daqui que sai a contagem de cores da tela: contar todo .css da pasta faz o `vendor/`, que e o
    tema clonado e quase nunca pinta nada, inflar o numero que o operador le. A pintura e outra
    coisa: `aplicar_cores` continua usando `_css_externo`, porque a cor literal mora no CSS por
    elemento e precisa ser alcancada mesmo onde a pagina nao carrega.
    """
    base = pasta_pagina(pasta)
    achados = []
    for tag in RX_LINK.findall(_ler(caminho(pasta))):
        if not RX_REL_CSS.search(tag):
            continue
        m = RX_HREF.search(tag)
        if not m:
            continue
        href = m.group(1).split(u"?")[0].split(u"#")[0]
        if href.startswith((u"http", u"//", u"data:")):
            continue
        alvo = os.path.normpath(os.path.join(base, href.replace(u"/", os.sep)))
        if os.path.isfile(alvo) and alvo not in achados:
            achados.append(alvo)
    return achados


def _ler(p):
    with io.open(p, encoding="utf-8", errors="replace") as f:
        return f.read()


def _gravar(p, t):
    with io.open(p, "w", encoding="utf-8", newline="\n") as f:
        f.write(t)


def _guardar_original(pasta):
    u"""Cópia de segurança na primeira edição: é o que o `restaurar` devolve."""
    destino = os.path.join(pasta_pagina(pasta), BACKUP)
    if os.path.exists(destino):
        return False
    os.makedirs(destino)
    shutil.copy2(caminho(pasta), os.path.join(destino, ARQ))
    pal = os.path.join(pasta_pagina(pasta), PALETA)
    if os.path.isfile(pal):
        shutil.copy2(pal, os.path.join(destino, PALETA))
    for c in _css_externo(pasta):
        rel = os.path.relpath(c, pasta_pagina(pasta)).replace(os.sep, u"__")
        shutil.copy2(c, os.path.join(destino, rel))
    return True


def restaurar(pasta):
    destino = os.path.join(pasta_pagina(pasta), BACKUP)
    if not os.path.isdir(destino):
        return False
    shutil.copy2(os.path.join(destino, ARQ), caminho(pasta))
    guardada = os.path.join(destino, PALETA)
    if os.path.isfile(guardada):
        shutil.copy2(guardada, os.path.join(pasta_pagina(pasta), PALETA))
    for c in _css_externo(pasta):
        rel = os.path.relpath(c, pasta_pagina(pasta)).replace(os.sep, u"__")
        guardado = os.path.join(destino, rel)
        if os.path.exists(guardado):
            shutil.copy2(guardado, c)
    return True


def criar(pasta, template):
    u"""Põe a página do template dentro da oferta. Não sobrescreve o que já existe."""
    if existe(pasta):
        return False, u"a página do app já existe"
    if not os.path.exists(os.path.join(template, ARQ)):
        return False, u"não achei o %s no template %s" % (ARQ, template)
    destino = pasta_pagina(pasta)
    if os.path.isdir(destino):
        shutil.rmtree(destino)
    shutil.copytree(template, destino, ignore=shutil.ignore_patterns(
        u"INFO.md", u".gitignore", u"*-personalizado.*", u"copy.json", u"cores.json", u"aplicar.py"))
    return True, u"página criada a partir do template"


# ---------------------------------------------------------------- leitura

class _Varredura(HTMLParser):
    u"""Uma passada só pelo HTML: textos com o bloco a que pertencem, e os blocos de primeiro nível."""

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.pilha = []          # (tag, data-id ou None)
        self.fora = 0
        self.textos = []         # (bloco_id, tag, texto)
        self.blocos = []         # {id, rotulo, desligado}
        self._por_id = {}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in IGNORAR_TEXTO:
            self.fora += 1
        bid = None
        if a.get("data-element_type") == "container" or (a.get("data-id") and "e-con" in (a.get("class") or "")):
            bid = a.get("data-id")
            if bid and not any(p[1] for p in self.pilha):      # só o de primeiro nível
                self._por_id[bid] = {"id": bid, "rotulo": u"", "desligado": a.get("data-lt-off") == "1"}
                self.blocos.append(self._por_id[bid])
            elif bid:
                bid = None
        self.pilha.append((tag, bid))

    def handle_endtag(self, tag):
        if tag in IGNORAR_TEXTO and self.fora:
            self.fora -= 1
        for i in range(len(self.pilha) - 1, -1, -1):
            if self.pilha[i][0] == tag:
                del self.pilha[i:]
                break

    def handle_data(self, texto):
        if self.fora:
            return
        t = texto.strip()
        if len(t) < 3 or not re.search(r"[A-Za-zÀ-ÿ]", t):
            return
        bloco = next((b for _, b in reversed(self.pilha) if b), u"")
        tag = self.pilha[-1][0] if self.pilha else u""
        self.textos.append((bloco, tag, t))
        if bloco and bloco in self._por_id and not self._por_id[bloco]["rotulo"]:
            self._por_id[bloco]["rotulo"] = t[:70]


def _checkout_atual(html):
    achados = re.findall(r'href="(https?://[^"]+)"', html)
    cand = [u for u in achados if any(h in u for h in CHECKOUT_HOSTS)]
    return cand[0] if cand else u""


def ler(pasta):
    u"""Tudo o que a tela mostra, tirado do próprio arquivo."""
    if not existe(pasta):
        return None
    html = _ler(caminho(pasta))
    v = _Varredura()
    v.feed(html)

    vistos, textos = set(), []
    for bloco, tag, t in v.textos:
        if t in vistos:
            continue
        vistos.add(t)
        textos.append({"id": u"t%03d" % (len(textos) + 1), "bloco": bloco, "tag": tag,
                       "texto": t, "vezes": html.count(t)})

    # dois numeros por cor, e os dois sao necessarios: `vezes` conta tudo que a pagina carrega,
    # porque e dai que o repintar por clique sabe o que consegue alcancar (a cor do Elementor mora
    # no css por elemento, dentro do vendor/); `na_pagina` conta so o index.html, porque e esse o
    # numero honesto para quem olha a tela e pergunta "esta cor pinta esta pagina?".
    cores, na_pagina = {}, {}
    for alvo in [caminho(pasta)] + _css_carregado(pasta):
        proprio = alvo == caminho(pasta)
        for m in HEX.finditer(_ler(alvo)):
            c = m.group(0).upper()
            cores[c] = cores.get(c, 0) + 1
            if proprio:
                na_pagina[c] = na_pagina.get(c, 0) + 1

    imgs = set()
    for m in re.finditer(r'(?:src|srcset|url\()[=("\'\s]*([^"\'\s,)]+\.(?:png|jpe?g|webp|gif|svg|mp4))', html):
        if not m.group(1).startswith(("http", "data:")):
            imgs.add(m.group(1))

    for b in v.blocos:
        b["tem_cta"] = _tem_cta(html, _bloco(html, b["id"])[1])

    m = re.search(re.escape(MARCA_INI) + r"(.*?)" + re.escape(MARCA_FIM), html, re.S)
    pid = re.search(r"fbq\(\s*['\"]init['\"]\s*,\s*['\"]([0-9]+)['\"]", html)

    return {
        "checkout": _checkout_atual(html),
        "pixel_id": pid.group(1) if pid else u"",
        "head_extra": (m.group(1).strip() if m else u""),
        "textos": textos,
        "cores": [{"cor": c, "vezes": n, "na_pagina": na_pagina.get(c, 0)}
                  for c, n in sorted(cores.items(), key=lambda x: -x[1])],
        "imagens": sorted(imgs),
        "blocos": v.blocos,
        "avisos": conferir_copy(u" ".join(t["texto"] for t in textos)),
        "tem_backup": os.path.isdir(os.path.join(pasta_pagina(pasta), BACKUP)),
    }


# ---------------------------------------------------------------- escrita

def paleta(pasta):
    u"""As seis cores nomeadas da pagina, cada uma com quantas vezes aparece no que a pagina carrega.

    Pasta sem `paleta.json` devolve `[]`: pagina antiga, ou template que nao traz o arquivo. A lista
    completa das outras cores continua vindo pelo `ler()`, que e onde o operador acha as raras.
    """
    p = os.path.join(pasta_pagina(pasta), PALETA)
    if not os.path.isfile(p):
        return []
    try:
        itens = json.loads(_ler(p)).get(u"paleta") or []
    except ValueError:
        return []
    # a contagem sai do proprio `ler()`, para nao haver duas contas da mesma coisa no modulo
    conta = dict((c[u"cor"], c) for c in (ler(pasta) or {}).get(u"cores", []))
    saida = []
    for i in itens:
        c = conta.get((i.get(u"cor") or u"").upper(), {})
        saida.append(dict({u"rotulo": u""}, **dict(i, vezes=c.get(u"vezes", 0),
                                                   na_pagina=c.get(u"na_pagina", 0))))
    return saida


def salvar_paleta(pasta, mapa):
    u"""{"fundo": "#112233"}: traduz o id para a cor de hoje e repinta pelo `aplicar_cores`.

    Guarda a cor nova no `paleta.json` da pasta, para a segunda edicao partir do estado novo em vez
    de procurar uma cor que nao esta mais la. Id desconhecido e ignorado; cor invalida levanta
    `ValueError`, que e o `aplicar_cores` recusando.
    """
    itens = paleta(pasta)
    if not itens:
        return 0
    por_id = dict((i[u"id"], i) for i in itens)
    cores = {}
    for ident, nova in (mapa or {}).items():
        if ident in por_id and nova:
            cores[por_id[ident][u"cor"]] = nova
    if not cores:
        return 0
    n = aplicar_cores(pasta, cores)
    if not n:
        # nao repintou nada (a cor nao esta escrita em lugar nenhum): guardar a cor nova faria o
        # campo apontar para o que nao existe e nunca mais alcancar a cor de verdade
        return 0
    novos = [{u"id": i[u"id"], u"rotulo": i.get(u"rotulo", u""),
              u"cor": cores.get(i[u"cor"], i[u"cor"])} for i in itens]
    _gravar(os.path.join(pasta_pagina(pasta), PALETA),
            json.dumps({u"paleta": novos}, ensure_ascii=False, indent=2) + u"\n")
    return n


def salvar_oferta(pasta, checkout=u"", pixel_id=u"", head_extra=None):
    u"""Um checkout (vale para todos os botões), o id do pixel e um bloco livre no <head>."""
    _guardar_original(pasta)
    html = _ler(caminho(pasta))
    mudou = []

    checkout = (checkout or u"").strip()
    if checkout:
        atual = _checkout_atual(html)
        if atual and atual != checkout:
            html = html.replace(atual, checkout)
            mudou.append(u"checkout")
        elif not atual:
            return False, u"não achei nenhum link de checkout nesta página para trocar"

    pixel_id = (pixel_id or u"").strip()
    if pixel_id:
        atual = re.search(r"fbq\(\s*['\"]init['\"]\s*,\s*['\"]([0-9]+)['\"]", html)
        if atual and atual.group(1) != pixel_id:
            html = html.replace(atual.group(1), pixel_id)
            mudou.append(u"pixel")

    if head_extra is not None:
        bloco = MARCA_INI + u"\n" + head_extra.strip() + u"\n" + MARCA_FIM
        if re.search(re.escape(MARCA_INI) + r".*?" + re.escape(MARCA_FIM), html, re.S):
            html = re.sub(re.escape(MARCA_INI) + r".*?" + re.escape(MARCA_FIM), lambda _: bloco, html, flags=re.S)
        else:
            html = re.sub(r"(<head[^>]*>)", lambda m: m.group(1) + u"\n" + bloco, html, count=1)
        mudou.append(u"head")

    _gravar(caminho(pasta), html)
    return True, u", ".join(mudou) or u"nada mudou"


MARCA_CTA = u'data-lt-cta="1"'
RX_CTA = re.compile(r"<a\b[^>]*data-lt-cta=\"1\"[^>]*>.*?</a>", re.S)


def _bloco(html, bloco_id):
    u"""(inicio, fim) do bloco com esse `data-id`, contando as divs; (-1, -1) se nao achar.

    O fim e logo depois do `</div>` que fecha o bloco, que e onde um CTA livre entra: fora do bloco
    e antes do proximo, para nao herdar o fundo nem o espacamento de dentro dele.
    """
    m = re.search(r"<([a-zA-Z][\w-]*)\b[^>]*data-id=\"%s\"[^>]*>" % re.escape(bloco_id), html)
    if not m:
        return -1, -1
    # a tag sai do proprio casamento: a varredura que desenha a lista de blocos aceita qualquer
    # elemento com data-element_type=container, e procurar so por <div> fazia a aba oferecer um
    # botao para um <section> que esta funcao nao achava
    tag = m.group(1)
    nivel = 1
    for t in re.finditer(r"<%s\b[^>]*>|</%s>" % (re.escape(tag), re.escape(tag)), html[m.end():], re.I):
        nivel += 1 if not t.group(0).startswith(u"</") else -1
        if nivel == 0:
            return m.start(), m.end() + t.end()
    return -1, -1


def _tem_cta(html, fim):
    return fim > 0 and html[fim:fim + 24].lstrip().startswith(u"<a " + MARCA_CTA)


def inserir_cta(pasta, bloco_id, idioma=u"pt"):
    u"""Poe um CTA logo depois do bloco, com o checkout que a pagina ja usa e o texto do idioma.

    O `idioma` vem de quem chama (o ticket sabe, a pagina nao): a aba passa o do ticket e o fluxo
    passa o da oferta. `data-lt-cta="1"` e o que torna o tirar exato e o inserido invisivel para o
    resto do editor.
    """
    html = _ler(caminho(pasta))
    ini, fim = _bloco(html, bloco_id)
    if fim < 0:
        return False, u"n\u00e3o achei o bloco %s na p\u00e1gina" % bloco_id
    checkout = _checkout_atual(html)
    if not checkout:
        return False, u"a p\u00e1gina ainda n\u00e3o tem checkout: salve a oferta primeiro"
    if _tem_cta(html, fim):
        return False, u"j\u00e1 h\u00e1 um CTA inserido depois deste bloco"
    novo = u'<a %s class="cta sm" href="%s">%s</a>' % (MARCA_CTA, checkout, I.dados(idioma)["cta_app"])
    _guardar_original(pasta)
    _gravar(caminho(pasta), html[:fim] + novo + html[fim:])
    return True, u"CTA posto depois do bloco %s" % bloco_id


def remover_cta(pasta, bloco_id):
    u"""Tira o CTA que este modulo poe depois do bloco. Nao toca nos CTAs que vieram do template."""
    html = _ler(caminho(pasta))
    ini, fim = _bloco(html, bloco_id)
    if fim < 0:
        return False, u"n\u00e3o achei o bloco %s na p\u00e1gina" % bloco_id
    m = RX_CTA.match(html[fim:])
    if not m:
        return False, u"n\u00e3o h\u00e1 CTA inserido depois deste bloco"
    _guardar_original(pasta)
    _gravar(caminho(pasta), html[:fim] + html[fim + m.end():])
    return True, u"CTA tirado de depois do bloco %s" % bloco_id


def trocar_textos(pasta, pares):
    u"""[(original, novo)]. Troca todas as ocorrências, que é o que se quer nos botões."""
    _guardar_original(pasta)
    html = _ler(caminho(pasta))
    faltando, n = [], 0
    for velho, novo in pares:
        if not novo or novo == velho:
            continue
        if velho not in html:
            faltando.append(velho[:40])
            continue
        html = html.replace(velho, novo)
        n += 1
    if faltando:
        return 0, faltando
    _gravar(caminho(pasta), html)
    return n, []


COPY = u"copy.json"
# Travessao e hifen cercado de espaco: a casa nao usa nenhum dos dois em pagina de vendas.
RX_TRAVESSAO = re.compile(u"\u2014|\u2013| - ")


def copy_json(pasta):
    u"""Os textos da pagina **viva** no formato do copy.json do template, e grava o arquivo.

    O template traz um copy.json com os textos dele, mas o `criar()` nao o copia para a oferta, e
    copiar nao resolveria: depois da primeira troca os `original` de la deixam de casar com a
    pagina. Entao o inventario sai da propria pagina, que e a fonte da verdade deste modulo.
    """
    d = ler(pasta)
    if not d:
        return {u"textos": [], u"links": []}
    html = _ler(caminho(pasta))
    # texto que o parser desfez a entidade (&amp; vira &) nao esta literal no HTML, entao nenhuma
    # troca o alcanca. Entra em `nao_editaveis` para quem escreve a copy saber que ele existe, e
    # fica fora de `textos`, onde um `novo` preenchido travaria as outras trocas, que sao tudo ou nada.
    textos, nao_editaveis = [], []
    for t in d[u"textos"]:
        item = {u"id": t[u"id"], u"onde": t[u"tag"], u"vezes": t[u"vezes"],
                u"original": t[u"texto"], u"novo": u""}
        (textos if t[u"vezes"] else nao_editaveis).append(item)
    vistos, links = set(), []
    for h in re.findall(r"<a\b[^>]*href=\"([^\"]+)\"", html):
        if h in vistos or not any(k in h for k in CHECKOUT_HOSTS):
            continue
        vistos.add(h)
        links.append({u"id": u"l%03d" % (len(links) + 1), u"onde": u"a[href]",
                      u"vezes": html.count(u'href="%s"' % h), u"original": h, u"novo": u""})
    saida = {u"textos": textos, u"links": links, u"nao_editaveis": nao_editaveis}
    _gravar(os.path.join(pasta_pagina(pasta), COPY),
            json.dumps(saida, ensure_ascii=False, indent=1) + u"\n")
    return saida


def aplicar_copy(pasta):
    u"""Aplica os `novo` do copy.json da pasta. Devolve (trocas, recusados).

    Recusa, e nao grava nada se houver uma recusa so: `novo` igual ao `original` (isso e ruido, nao
    edicao), travessao ou hifen cercado de espaco, palavra da lista de proibidas, e original que nao
    esta mais na pagina. A regra mora aqui, e nao no prompt do passo, porque prompt erra: a pagina
    nao pode receber o erro mesmo quando quem escreveu a copy se distraiu.
    """
    p = os.path.join(pasta_pagina(pasta), COPY)
    if not os.path.isfile(p):
        return 0, []
    try:
        d = json.loads(_ler(p))
    except ValueError:
        return 0, [{u"id": COPY, u"por_que": u"n\u00e3o \u00e9 JSON v\u00e1lido"}]
    html = _ler(caminho(pasta))
    pares, recusados = [], []
    for item in (d.get(u"textos") or []) + (d.get(u"links") or []):
        novo = (item.get(u"novo") or u"").strip()
        if not novo:
            continue
        velho = item.get(u"original") or u""
        ident = item.get(u"id") or u"?"
        proibidas = [a for a in conferir_copy(novo) if a[u"tipo"] == u"proibida"]
        if novo == velho:
            por_que = u"igual ao original"
        elif RX_TRAVESSAO.search(novo):
            por_que = u"travess\u00e3o ou h\u00edfen cercado de espa\u00e7o"
        elif proibidas:
            por_que = u"palavra proibida (%s): %s" % (proibidas[0][u"o_que"],
                                                      proibidas[0][u"onde"] or u"?")
        elif velho not in html:
            por_que = u"o original n\u00e3o est\u00e1 mais na p\u00e1gina"
        else:
            pares.append((velho, novo))
            continue
        recusados.append({u"id": ident, u"por_que": por_que})
    if recusados:
        return 0, recusados
    n, faltando = trocar_textos(pasta, pares)
    if faltando:
        return 0, [{u"id": u"?", u"por_que": u"n\u00e3o achei na p\u00e1gina: " + f} for f in faltando]
    return n, []


def aplicar_cores(pasta, mapa):
    u"""{"#AABBCC": "#112233"}. Alcança o HTML e o CSS por elemento, que é onde a cor mora."""
    mapa = {k.upper(): v for k, v in (mapa or {}).items() if v and v.upper() != k.upper()}
    if not mapa:
        return 0
    for v in mapa.values():
        if not re.match(r"^#[0-9A-Fa-f]{6}$", v):
            raise ValueError(u"cor inválida: %s" % v)
    _guardar_original(pasta)
    n = 0
    for alvo in [caminho(pasta)] + _css_externo(pasta):
        t = _ler(alvo)
        antes = t
        for velha, nova in mapa.items():
            t = re.sub(re.escape(velha), nova, t, flags=re.I)
        if t != antes:
            _gravar(alvo, t)
            n += 1
    return n


def desligar_blocos(pasta, ids_desligados):
    u"""Liga e desliga por `data-id`. Não apaga nada: o bloco volta com um clique."""
    _guardar_original(pasta)
    html = _ler(caminho(pasta))
    fora = set(ids_desligados or [])

    def marca(m):
        tag, did = m.group(0), m.group(1)
        tag = re.sub(r'\s+data-lt-off="[01]"', u"", tag)
        if did in fora:
            tag = tag[:-1].rstrip() + u' data-lt-off="1">'
        return tag

    html = re.sub(r'<[a-z]+[^>]*\bdata-id="([^"]+)"[^>]*>', marca, html)
    if ESTILO_OFF not in html:
        html = re.sub(r"(</head>)", lambda m: ESTILO_OFF + u"\n" + m.group(1), html, count=1)
    _gravar(caminho(pasta), html)
    return len(fora)


def receber_imagem(pasta, destino, dados):
    u"""Troca um arquivo de mídia pelo mesmo nome: a página não muda, só a imagem."""
    destino = (destino or u"").replace(u"\\", u"/").lstrip(u"/")
    if u".." in destino or not destino:
        return None, u"caminho inválido"
    alvo = os.path.join(pasta_pagina(pasta), destino.replace(u"/", os.sep))
    if not os.path.abspath(alvo).startswith(os.path.abspath(pasta_pagina(pasta))):
        return None, u"caminho fora da pasta da página"
    if not os.path.exists(alvo):
        return None, u"essa página não usa o arquivo %s" % destino
    if not dados:
        return None, u"arquivo vazio"
    guardado = os.path.join(pasta_pagina(pasta), BACKUP, u"midia__" + destino.replace(u"/", u"__"))
    if not os.path.exists(guardado):
        os.makedirs(os.path.dirname(guardado), exist_ok=True)
        shutil.copy2(alvo, guardado)
    with io.open(alvo, "wb") as f:
        f.write(dados)
    return destino, None


def conferir_copy(texto):
    u"""O que a norma não deixa dizer numa página de app, e as duas coisas que precisam estar."""
    t = texto or u""
    avisos = []
    for rotulo, rx in PROIBIDAS:
        achados = re.findall(rx, t, re.I)
        if achados:
            achados = [a if isinstance(a, str) else a[0] for a in achados]
            avisos.append({"tipo": u"proibida", "o_que": rotulo,
                           "onde": u", ".join(sorted(set(achados))[:3])})
    for rotulo, rx in EXIGIDAS:
        if not re.search(rx, t, re.I):
            avisos.append({"tipo": u"faltando", "o_que": rotulo, "onde": u""})
    return avisos
