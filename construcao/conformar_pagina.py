# -*- coding: utf-8 -*-
"""Conforma a página montada ao template de página que o operador escolheu: CSS igual ao do template (só o :root e as
regras injetadas do painel ficam), plano completo antes do básico, e relatório do que ainda diverge (seções, slots de
imagem).

    python3 conformar_pagina.py <pasta da construção> [--template <caminho do index.html>]

Qual template: o --template, quando vem; senão o nome gravado em <pasta>/pagina/TEMPLATE.txt pelo passo pagina-html
(o template que o operador escolheu na skill paginas-de-vendas); senão a variável de ambiente TEMPLATE_PAGINA; senão,
havendo um único template instalado na skill, esse. Sem nenhum deles o script só avisa que não achou o template e sai
com 0: a página não é alterada.

Roda depois do passo pagina-html e depois de montar-pagina. Idempotente. Também corrige páginas antigas em que o branco
tinha virado variável de bloco (--cta-cor etc.): volta para var(--white).
Numa tradução, sai com código 1 se a página ainda mostrar foto de depoimento da origem (gente de outro país).
"""
import io, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor import config
from construcao import editar_pagina as EP
from construcao import depoimentos_pagina as DP
from construcao import idiomas as I

TEMPLATES = os.path.join(config.SKILLS_DIR, "paginas-de-vendas", "templates")
ESCOLHA = os.path.join("pagina", "TEMPLATE.txt")   # o nome do template, gravado pelo passo pagina-html


def _index(nome):
    nome = (nome or u"").strip().strip("/\\")
    return os.path.join(TEMPLATES, nome, "index.html") if nome else u""


def template_da_pasta(pasta=None):
    """O index.html do template escolhido pelo operador, ou "" quando não há como saber qual é.

    Nenhum nome de template vive chumbado aqui: os templates são da skill paginas-de-vendas, e qual deles esta oferta
    usa é escolha do operador. A ordem é a do mais específico para o mais geral."""
    nome = u""
    if pasta:
        try: nome = io.open(os.path.join(pasta, ESCOLHA), encoding="utf-8").read().strip().splitlines()[0]
        except Exception: nome = u""
    nome = nome or os.environ.get("TEMPLATE_PAGINA", u"")
    if not nome and os.path.isdir(TEMPLATES):
        sos = [d for d in sorted(os.listdir(TEMPLATES)) if os.path.isfile(_index(d))]
        if len(sos) == 1: nome = sos[0]
    return _index(nome)
INJETADAS = (u".marquee .a4-livre{height:var(--alt,500px)}@media(max-width:640px){.marquee .a4-livre{height:var(--altm,400px)}}",)
ERRO_DEPOIMENTO = u"ERRO depoimentos:"   # aviso que faz o script sair com 1 (o passo do fluxo falha)


def _bloco_div(html, inicio):
    """Devolve (ini, fim) do <div ...> que começa em `inicio`, com aninhamento."""
    i = inicio; prof = 0
    for m in re.finditer(r"<div\b[^>]*>|</div>", html[inicio:]):
        if m.group(0).startswith("</"): prof -= 1
        else: prof += 1
        if prof == 0: return inicio, inicio + m.end()
    return inicio, len(html)


def _secoes(html):
    """Classes das seções, sem o bloco de depoimentos (inserido pelo conformar, não está no template)."""
    return [re.search(r'class="([^"]*)"', t).group(1) for t in re.findall(r"<section[^>]*>", html)
            if 'class="' in t and 'id="depoimentos"' not in t]


# Texto fixo dos CTAs dos planos (regra do operador, 21/09/2026), por idioma da página (<html lang=...>)
CTAS = dict((c, {"completo": I.dados(c)["cta_completo"], "basico": I.dados(c)["cta_basico"]}) for c in I.CODIGOS)


# O selo leva o cadeado nas DUAS pontas (regra do operador, 01/10/2026): o olho lê a pílula inteira
SELO_HERO = {"pt": u"\U0001F512 COMPRA 100% SEGURA E PROTEGIDA \U0001F512", "es": u"\U0001F512 COMPRA 100% SEGURA Y PROTEGIDA \U0001F512",
             "fr": u"\U0001F512 ACHAT 100% SÛR ET PROTÉGÉ \U0001F512", "en": u"\U0001F512 100% SAFE AND SECURE PURCHASE \U0001F512"}


def selo_do_hero(html, avisos):
    """A pílula do hero (<span class="selo-hero">) tem texto fixo, no idioma da página."""
    texto = SELO_HERO.get(idioma_da_pagina(html), SELO_HERO["pt"])
    m = re.search(r'(<span class="selo-hero"[^>]*>)(.*?)(</span>)', html, re.S)
    if not m: return html
    atual = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", m.group(2))).strip()
    if atual == texto: return html
    avisos.append(u"selo do hero: '%s' -> '%s'" % (atual[:40], texto))
    return html[:m.start()] + m.group(1) + texto + m.group(3) + html[m.end():]


RX_NUM = re.compile(r"(\d{1,3}(?:[.,]\d{3})*(?:[.,]\d{2})|\d+(?:[.,]\d+)?)")


def _numero(texto):
    """Último número de um texto de preço ('Valor total: US$139.90' -> 139.90)."""
    ns = RX_NUM.findall(texto or u"")
    if not ns: return None
    n = ns[-1].replace(",", ".")
    if n.count(".") > 1: n = n.replace(".", "", n.count(".") - 1)
    try: return float(n)
    except ValueError: return None


# Frase abaixo do preço do plano completo, por idioma da página: pagamento único e a economia.
# O português fica de fora dela e da faixa do topo (a página brasileira vende em parcelas e não leva faixa imposta).
PLANO_COMPLETO = {
    "es": (u"Pago único", u"Ahorras %s"),
    "fr": (u"Paiement unique", u"Vous économisez %s"),
    "en": (u"One-time payment", u"You save %s"),
}

# Onde o símbolo entra no número: antes com espaço (US$ 12.00), depois com espaço (12,00 €) ou colado ($12.00).
FORMATO_PRECO = {"pt": u"%(simbolo)s %(valor)s", "es": u"%(simbolo)s %(valor)s",
                 "fr": u"%(valor)s %(simbolo)s", "en": u"%(simbolo)s%(valor)s"}


def preco_no_idioma(codigo, valor):
    """Um número virado texto de preço: símbolo e separador decimal saem da tabela de idiomas."""
    d = I.dados(codigo)
    n = u"%.2f" % valor
    if d["decimal"] == "virgula": n = n.replace(u".", u",")
    return FORMATO_PRECO.get(codigo, FORMATO_PRECO["pt"]) % {"simbolo": d["simbolo"], "valor": n}


def frase_do_plano_completo(html, avisos):
    """Abaixo do preço do plano completo, o pagamento único e a economia (valor total menos preço), no idioma da página."""
    cod = idioma_da_pagina(html)
    if cod not in PLANO_COMPLETO: return html
    m = re.search(r'<div class="plan full[^"]*"', html)
    if not m: return html
    i0, i1 = _bloco_div(html, m.start()); card = html[i0:i1]
    mp = re.search(r'(<p class="was">(.*?)</p>\s*<p class="price">(.*?)</p>\s*)(<p\b(?![^>]*class=)[^>]*>)(.*?)(</p>)', card, re.S)
    if not mp: avisos.append(u"plano completo: não achei a frase abaixo do preço"); return html
    total, preco = _numero(re.sub(r"<[^>]+>", "", mp.group(2))), _numero(re.sub(r"<[^>]+>", "", mp.group(3)))
    if total is None or preco is None or total <= preco: avisos.append(u"plano completo: não deu para calcular a economia"); return html
    unico, modelo = PLANO_COMPLETO[cod]
    economia = modelo % preco_no_idioma(cod, total - preco)
    novo = u"%s<br><b>\u2713 %s</b>" % (unico, economia)
    if mp.group(5) == novo: return html
    card2 = card[:mp.start(5)] + novo + card[mp.end(5):]
    avisos.append(u"plano completo (%s): frase abaixo do preço -> %s" % (cod, economia))
    return html[:i0] + card2 + html[i1:]


# Faixa de urgência do topo, por idioma da página; a data do dia entra depois, no <span class="hoy">.
FAIXA = {
    "es": u"\u26a1 OFERTA ESPECIAL DISPONIBLE SOLO HOY",
    "fr": u"\u26a1 OFFRE SPÉCIALE DISPONIBLE AUJOURD'HUI SEULEMENT",
    "en": u"\u26a1 SPECIAL OFFER AVAILABLE TODAY ONLY",
}
# o emoji da direita vem DEPOIS do </span>: dentro dele, o script que escreve a data o apagaria
FAIXA_DATA = u" <span class=\"hoy\" id=\"hoje\">%s</span> \u26a1"
JS_HOY = (u'<script id="js-hoy">document.querySelectorAll(".hoy").forEach(function(s){var d=new Date();'
          u's.textContent=("0"+d.getDate()).slice(-2)+"/"+("0"+(d.getMonth()+1)).slice(-2)+"/"+d.getFullYear();});</script>')


RX_HOJE = re.compile(r"document\.getElementById\((['\"])hoje\1\)\.textContent\s*=")


def js_resiliente(html, avisos):
    """Script herdado das páginas: `document.getElementById('hoje').textContent=` estoura quando o elemento não existe e
    derruba tudo que vem depois no mesmo <script> (o carrossel de depoimentos, por exemplo). Fica guardado."""
    novo, n = RX_HOJE.subn(u"(document.getElementById('hoje')||{}).textContent=", html)
    if n: avisos.append(u"script: %d acesso(s) a #hoje guardado(s)" % n)
    return novo


RX_BARRA = re.compile(r'(<div class="bar"[^>]*>)(.*?)(</div>)', re.S)
RX_EMOJI = re.compile(u"[\U0001F300-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF]")


def emoji_nas_duas_pontas(html, avisos):
    """Toda barra de urgência termina com o mesmo emoji com que começa (regra do operador, 01/10/2026).

    A regra NÃO escolhe o emoji: repete o que o agente já pôs na esquerda. No acervo havia 🔥, ⚡ e 🎹,
    e 18 redações diferentes da segunda barra; fixar um emoji aqui apagaria a escolha de copy. Barra
    sem emoji nenhum fica como está, porque pôr um é decisão de copy, não de formato.

    O emoji entra depois de todo o conteúdo, inclusive do <span> da data da primeira barra, e antes de
    nada se o conteúdo termina em pontuação (o ponto final fica onde está)."""
    def troca(m):
        dentro = m.group(2)
        texto = re.sub(r"<[^>]+>", u"", dentro)
        e = RX_EMOJI.search(texto.strip()[:4] or u"")
        if not e: return m.group(0)                       # sem emoji à esquerda: não há o que repetir
        if RX_EMOJI.search(texto.rstrip()[-4:] or u""): return m.group(0)   # já tem à direita
        avisos.append(u"barra de urgência: emoji %s também à direita" % e.group(0))
        return m.group(1) + dentro.rstrip() + u" " + e.group(0) + m.group(3)
    return RX_BARRA.sub(troca, html)


# Garantia: o prazo é 30 dias em toda página (regra do operador, 01/10/2026). A troca é só dentro da
# janela de uma frase que fala de garantia, porque o levantamento das 46 páginas achou "120 fichas" e
# "90 diagnósticos" na vizinhança, e 7 páginas em que o <h2>, o texto e o FAQ diziam prazos diferentes
# entre si: por isso a correção varre a página inteira, lugar por lugar, e não só o primeiro.
DIAS = {"pt": u"dias", "es": u"días", "fr": u"jours", "en": u"day"}
RX_GARANTIA = re.compile(
    u"(garant|guarant|reembols|refund|rembours)", re.I)
RX_PRAZO = re.compile(r"(\d{1,3})(\s*-?\s*)(dias|días|jours|days|day)\b", re.I | re.U)


def garantia_de_30(html, avisos):
    """Põe 30 no prazo de toda frase de garantia da página. Idempotente."""
    trocas = [0]

    def numa_frase(txt):
        def tr(m):
            if m.group(1) == u"30": return m.group(0)
            trocas[0] += 1
            return u"30" + m.group(2) + m.group(3)
        return RX_PRAZO.sub(tr, txt)

    # quebra em frases e só mexe nas que falam de garantia: a janela é a frase, não a página
    partes = re.split(r"([.!?]\s|<[^>]+>)", html)
    for i, p in enumerate(partes):
        if p.startswith(u"<") or not RX_GARANTIA.search(p): continue
        partes[i] = numa_frase(p)
    novo = u"".join(partes)
    if trocas[0]: avisos.append(u"garantia: %d prazo(s) para 30 dias" % trocas[0])
    return novo


# ---------------------------------------------------------------------------- onda 2 (01/10/2026)
# Duas regras de copy que o operador fixou: a seção do que se recebe termina nos bullets e no CTA, e
# a seção de bônus não fecha com a conta do valor deles. As duas TIRAM texto, então são estreitas de
# propósito: o levantamento das 46 páginas achou seis formatos diferentes da conta dos bônus, e um
# deles tem copy boa antes do número.

# O símbolo vem antes do número (R$ 37,90) ou depois (115,30 €, 9,90 £): as duas formas contam.
RX_MOEDA = re.compile(u"(R\\$|US\\$|\\$|€|£)\\s?\\d|\\d\\s?(€|£)")
RX_SOMA = re.compile(u"(somam|suman|totalisent|valor total|valeur totale|total value|add up to|"
                     u"valor de tudo|\\bvale[mn]?\\b|\\bvalent\\b|\\bvaut\\b|\\bworth\\b)", re.I | re.U)
RX_BONUS = re.compile(u"(b[oô]nus|bonos|bonuses)", re.I | re.U)


def _so_soma(texto):
    """O trecho existe só para somar os bônus: traz dinheiro, soma e fala de bônus (ou de valor total)."""
    if not RX_MOEDA.search(texto) or not RX_SOMA.search(texto): return False
    return bool(RX_BONUS.search(texto)) or u"valor de tudo" in texto.lower() or u"valor total" in texto.lower()


def _limpo(s):
    return re.sub(r"\s+", u" ", re.sub(r"<[^>]+>", u" ", s)).strip()


# Bloco que a regra nunca toca. A conta dos bônus vive num <p> ou num <div class="assure"> curto; nunca
# num bloco que tem bullet, preço de plano ou botão. Sem esta guarda, a medição nas 46 páginas apagava
# o card do plano completo em 31 delas (bullets, preço e CTA): o card tem "Valeur totale : 115,30 €" e
# os bullets "🎁 Bonus #1", não tem um único ponto final, então o card inteiro contava como "uma frase"
# e essa frase soma. A pílula class="pill" continua protegida pelo mesmo caminho: ela diz quantos bônus
# existem, e apagá-la tiraria a contagem da seção.
RX_INTOCAVEL = re.compile(r'class="(pill|was|price)\b|class="(plan|cta)|<ul\b|<li\b|<a\b', re.I)
# Teto de tamanho, a segunda guarda, para o bloco sem bullet e sem preço: a conta dos bônus é uma frase
# ou duas. O maior caso real do acervo tem 300 caracteres de texto limpo.
TETO_BLOCO = 400
# Teto do bloco sem ponto final, que chega como uma frase só: a maior linha de conta do acervo sem
# pontuação tem 90 caracteres. Acima disto, a soma é uma oração dentro de um argumento maior.
TETO_SEM_PONTO = 200
# Pronome órfão: o que sobra começa apontando para a frase que acabou de sair. É o caso real da
# 09-60-mapas, cuja caixa dizia "Os seis bônus somam R$ 196,00. No plano completo ELES entram por
# R$ 10,00 a mais.": tirando a primeira frase, "eles" não aponta para nada. Quando sobra assim, o
# bloco inteiro sai, e quem escreve a frase nova é o agente, pela regra do prompt.
RX_ORFAO = re.compile(r"^[^.!?]{0,40}\b(eles|elas|ellos|ellas|ils|elles|they|them)\b", re.I | re.U)


# Enfeite não é conteúdo: o ✓ do bullet mora num <b> separado do texto, e sem a frase ele ficava
# sozinho na lista.
RX_SO_ENFEITE = re.compile(u"[✓✔✅•·\\-–—\\s]+", re.U)


def _sem_frases(bloco, casa):
    u"""Tira do bloco as frases em que `casa` dá verdadeiro, nó de texto por nó de texto.

    Devolve (novo, mexeu). O corte é por nó de texto, e não na marcação crua, porque numa das páginas
    o ✓ está dentro de um <span> e o resto da frase dentro de um <p>: procurar a frase limpa dentro do
    HTML não acha nada e o bloco voltava intacto.

    O novo vem vazio, e aí o bloco inteiro cai fora, em dois casos: quando não sobrou texto nenhum, e
    quando o que sobrou começa apontando para a frase que saiu (RX_ORFAO), como em "no plano completo
    ELES entram por R$ 10,00 a mais"."""
    partes = re.split(r"(<[^>]+>)", bloco)
    mexeu = False
    for k, parte in enumerate(partes):
        if parte.startswith(u"<") or not parte.strip(): continue
        fs = [f for f in re.split(u"(?<=[.!?])\\s+", parte) if f.strip()]
        ficam = [f for f in fs if not casa(f)]
        if len(ficam) != len(fs):
            mexeu = True
            partes[k] = (u" ".join(ficam) + (u" " if ficam else u""))
    if not mexeu: return bloco, False
    novo = re.sub(r"\s{2,}", u" ", u"".join(partes))
    sobrou = _limpo(novo)
    if not RX_SO_ENFEITE.sub(u"", sobrou) or RX_ORFAO.search(sobrou): return u"", True
    return novo, True


def sem_soma_dos_bonus(html, avisos):
    """Tira a frase que soma o valor dos bônus (regra do operador, 01/10/2026).

    Três cortes diferentes, porque o acervo tem três formas:
      - parágrafo que só soma ("Os seis bônus somam R$ 242,00...", "VALOR TOTAL DOS BÔNUS: ..."):
        sai inteiro;
      - bloco em que TODAS as frases somam: sai inteiro;
      - bloco com copy boa antes da conta: sai só a frase do número. É esse caso que impede a regra
        de ser "apague o parágrafo".

    O corte parcial é feito nó de texto por nó de texto, não na marcação crua: numa das páginas o ✓
    está dentro de um <span> e o resto da frase dentro de um <p>, então procurar a frase limpa dentro
    do HTML não acha nada e o bloco voltava intacto.

    Dois blocos nunca entram no corte, e é o que separa esta regra de um regex solto: o que tem bullet,
    preço de plano ou botão (RX_INTOCAVEL), e o que é grande demais para ser uma frase de fechamento
    (TETO_BLOCO). A pílula <div class="pill">6 Bonos Exclusivos, valor total US$ 86.40</div> cai na
    primeira guarda: ela diz quantos bônus existem, e apagá-la tiraria a contagem da seção."""
    n, orfao = [0], [0]

    def corta(m):
        bloco = m.group(0)
        if RX_INTOCAVEL.search(bloco): return bloco
        texto = _limpo(bloco)
        if len(texto) > TETO_BLOCO or not _so_soma(texto): return bloco
        frases = [f.strip() for f in re.split(u"(?<=[.!?])\\s+", texto) if f.strip()]
        if len(frases) == 1 and len(texto) > TETO_SEM_PONTO: return bloco
        com_conta = [f for f in frases if _so_soma(f)]
        if not com_conta or len(com_conta) == len(frases):
            n[0] += 1
            return u""
        novo_bloco, mexeu = _sem_frases(bloco, _so_soma)
        if not mexeu: return bloco
        n[0] += 1
        if not novo_bloco and ('class="assure"' in bloco or 'class="ck"' in bloco):
            orfao[0] += 1
        return novo_bloco

    novo = re.sub(r"<(p|div)\b[^>]*>(?:(?!</?\1\b).)*?</\1>", corta, html, flags=re.S | re.I)
    if n[0]: avisos.append(u"seção de bônus: %d conta(s) do valor dos bônus removida(s)" % n[0])
    if orfao[0]: avisos.append(u"bullet de economia: a caixa do ✓ saiu inteira porque o que sobrava da "
                              u"conta apontava para a frase removida; quem escreve a comparação de custo "
                              u"no lugar é o passo de copy")
    return novo


RX_RECEBE = re.compile(u"(tudo o que|tudo que|todo lo que|tout ce que|everything you)", re.I | re.U)


def receber_termina_nos_bullets(html, avisos):
    """A seção do que o comprador recebe termina nos bullets e no CTA (regra do operador, 01/10/2026).

    O que vier depois do último </ul> ou </a> dessa seção sai: era ali que entravam a comparação de
    preço ("uma peça repintada custa de R$ 800,00 a R$ 1.500,00... o mapa custa R$ 37,90") e o
    arremate de copy. O corte é só nessa seção, achada pelo <h2>, nos quatro idiomas."""
    n = [0]

    def corta(m):
        sec = m.group(0)
        h2 = re.search(r"<h2[^>]*>(.*?)</h2>", sec, re.S | re.I)
        if not h2 or not RX_RECEBE.search(_limpo(h2.group(1))): return sec
        iu, ia = sec.rfind(u"</ul>"), sec.rfind(u"</a>")
        if iu < 0 and ia < 0: return sec
        fim = (iu + 5) if iu > ia else (ia + 4)
        rabo = sec[fim:]
        if not re.sub(r"</?[a-z]+\b[^>]*>|\s+", u"", rabo, flags=re.I): return sec
        fecha = re.search(r"(</div>\s*)*</section>\s*$", rabo, re.I)
        n[0] += 1
        return sec[:fim] + (fecha.group(0) if fecha else u"</section>")

    novo = re.sub(r"<section\b.*?</section>", corta, html, flags=re.S | re.I)
    if n[0]: avisos.append(u"seção do que se recebe: fecho de copy removido depois dos bullets")
    return novo


# Rótulo que ficou sem nada embaixo: o <p class="spec-label"> colado num <hr>, no fim do bloco ou em
# outro rótulo. É o que sobra quando o valor dele sai ("Valor do produto principal" sem o R$ 147,90).
RX_ROTULO_ORFAO = re.compile(r'<p[^>]*class="[^"]*spec-label[^"]*"[^>]*>(?:(?!</p>).)*?</p>\s*'
                             r'(?=<hr\b|</div>|</section>|<p[^>]*class="[^"]*spec-label)', re.S | re.I)


def receber_sem_preco(html, avisos):
    u"""Nenhuma menção de preço dentro do card do que o comprador recebe (regra do operador, 01/10/2026).

    A regra irmã corta o que vem DEPOIS do botão. Esta cuida do meio do card, e o levantamento nas 46
    páginas achou o preço ali em três formas: o rótulo que já traz o número ("Valor do pacote
    principal: R$60,00"), o par rótulo mais valor ("Valor do produto principal" seguido de "R$ 147,90
    se comprado separadamente") e o bullet que cita o valor. Uma delas é o próprio exemplo que o
    operador deu na regra, a peça repintada, que tinha escapado por estar antes do botão.

    Tirar só o valor do par deixaria o rótulo apontando para o nada, então o rótulo que fica sem
    conteúdo sai junto, a lista que fica vazia sai, e o <hr> que sobrar dobrado vira um só.

    O corte é por frase, não por bloco: "En A4, prête à imprimer et à poser sur l'établi. Valeur des
    60 fiches : 39,00 €" perde só a segunda parte."""
    n = [0]

    def corta_bloco(m):
        bloco = m.group(0)
        if not RX_MOEDA.search(_limpo(bloco)): return bloco
        novo, mexeu = _sem_frases(bloco, lambda f: bool(RX_MOEDA.search(f)))
        if not mexeu: return bloco
        n[0] += 1
        return novo

    def corta_secao(m):
        sec = m.group(0)
        h2 = re.search(r"<h2[^>]*>(.*?)</h2>", sec, re.S | re.I)
        if not h2 or not RX_RECEBE.search(_limpo(h2.group(1))): return sec
        novo = re.sub(r"<(p|li)\b[^>]*>(?:(?!</?\1\b).)*?</\1>", corta_bloco, sec, flags=re.S | re.I)
        if novo == sec: return sec
        novo = re.sub(r"<ul[^>]*>\s*</ul>", u"", novo, flags=re.I)
        novo = RX_ROTULO_ORFAO.sub(u"", novo)
        novo = re.sub(r"(<hr\s*/?>\s*){2,}", u"<hr>", novo, flags=re.I)
        novo = re.sub(r"<hr\s*/?>\s*(?=</div>|</section>)", u"", novo, flags=re.I)
        return novo

    novo = re.sub(r"<section\b.*?</section>", corta_secao, html, flags=re.S | re.I)
    if n[0]: avisos.append(u"seção do que se recebe: %d menção(ões) de preço removida(s) de dentro do card" % n[0])
    return novo


def faixa_do_topo(html, avisos):
    """A faixa de urgência do topo é texto fixo do idioma da página com a data do dia (preenchida no navegador; o HTML
    leva a data de hoje como valor inicial). O português não recebe faixa imposta."""
    cod = idioma_da_pagina(html)
    if cod not in FAIXA: return html
    m = re.search(r'(<div class="bar"[^>]*>)(.*?)(</div>)', html, re.S)
    if not m: return html
    import time
    novo = FAIXA[cod] + FAIXA_DATA % time.strftime("%d/%m/%Y")
    atual = m.group(2)
    if not atual.startswith(FAIXA[cod]):
        html = html[:m.start(2)] + novo + html[m.end(2):]; avisos.append(u"faixa do topo (%s): texto fixo com a data do dia" % cod)
    if 'id="js-hoy"' not in html:
        html = html.replace(u"</body>", JS_HOY + u"\n</body>", 1)
    return html


def idioma_da_pagina(html):
    m = re.search(r'<html[^>]*\blang="([a-zA-Z]{2})', html)
    return (m.group(1).lower() if m else "pt")


def ctas_dos_planos(html, avisos):
    """Dentro de cada card de plano (full/basic), o <a class="cta..."> recebe o texto fixo do idioma."""
    ctas = CTAS.get(idioma_da_pagina(html), CTAS["pt"])
    for cls, plano in (("full", "completo"), ("basic", "basico")):
        m = re.search(r'<div class="plan %s[^"]*"' % cls, html)
        if not m: continue
        i0, i1 = _bloco_div(html, m.start()); card = html[i0:i1]
        ma = re.search(r'(<a\b[^>]*class="cta[^"]*"[^>]*>)(.*?)(</a>)', card, re.S)
        if not ma: continue
        atual = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", ma.group(2))).strip()
        if atual == ctas[plano]: continue
        card2 = card[:ma.start()] + ma.group(1) + ctas[plano] + ma.group(3) + card[ma.end():]
        html = html[:i0] + card2 + html[i1:]; avisos.append(u"CTA do plano %s: '%s' -> '%s'" % (plano, atual[:40], ctas[plano]))
    return html


def conformar(pasta, template=None):
    p = os.path.join(pasta, "pagina", "index.html")
    if not os.path.exists(p): return [u"página não existe"]
    template = template or template_da_pasta(pasta)
    if not template: return [u"template não encontrado: nenhum nome em %s, em TEMPLATE_PAGINA nem um único template em %s" % (ESCOLHA, TEMPLATES)]
    if not os.path.exists(template): return [u"template não encontrado: " + template]
    html = io.open(p, encoding="utf-8").read(); tpl = io.open(template, encoding="utf-8").read()
    avisos = []
    # 1. CSS do template, com o :root da página e as regras injetadas pelo painel
    ms = re.search(r"<style>(.*?)</style>", html, re.S); mt = re.search(r"<style>(.*?)</style>", tpl, re.S)
    if ms and mt:
        root_pag, _ = EP._root(html)
        css = mt.group(1)
        rt = re.search(r":root\s*\{[^}]*\}", css)
        if rt and root_pag:
            root_tpl, _ = EP._root(tpl)
            merged = dict(root_tpl); merged.update(root_pag)
            css = css[:rt.start()] + u":root{" + u";".join(u"%s:%s" % kv for kv in merged.items()) + u"}" + css[rt.end():]
        extras = [x for x in INJETADAS if x in ms.group(1)]
        css = css + (u"\n" + u"\n".join(extras) if extras else u"")
        if css != ms.group(1):
            html = html[:ms.start(1)] + css + html[ms.end(1):]; avisos.append(u"CSS voltou ao do template (paleta mantida)")
    # 2. ordem dos planos: completo antes do básico, como no template
    m_full = re.search(r'<div class="plan full[^"]*"', html); m_basic = re.search(r'<div class="plan basic[^"]*"', html)
    if m_full and m_basic and m_basic.start() < m_full.start():
        b0, b1 = _bloco_div(html, m_basic.start()); f0, f1 = _bloco_div(html, m_full.start())
        if b1 <= f0:
            entre = html[b1:f0]
            html = html[:b0] + html[f0:f1] + entre + html[b0:b1] + html[f1:]; avisos.append(u"planos reordenados: completo antes do básico")
    # 2b. plano básico lista os 6 bônus bloqueados (li.off com cadeado), como no template
    m_full = re.search(r'<div class="plan full[^"]*"', html); m_basic = re.search(r'<div class="plan basic[^"]*"', html)
    if m_full and m_basic:
        f0, f1 = _bloco_div(html, m_full.start()); b0, b1 = _bloco_div(html, m_basic.start())
        basico = html[b0:b1]
        if 'class="off"' not in basico:
            nomes = [re.sub(r"^\s*(?:\U0001F381|\U0001F512)?\s*(?:B[ôo]nus\s*#?\s*\d+\s*:\s*)?", "", re.sub(r"<[^>]+>", "", x)).strip()
                     for x in re.findall(r"<li[^>]*>(.*?)</li>", html[f0:f1], re.S) if "\U0001F381" in x]
            if not nomes:
                nomes = [re.sub(r"<[^>]+>", "", x).strip() for x in re.findall(r'<div class="bcard[^"]*"[^>]*>.*?<h3[^>]*>(.*?)</h3>', html, re.S)]
            nomes = [n for n in nomes if n][:6]
            if nomes:
                itens = u"".join(u'<li class="off">\U0001F512 B\u00f4nus #%d: %s</li>' % (i + 1, n) for i, n in enumerate(nomes))
                ul_fim = basico.rfind("</ul>")
                if ul_fim > 0:
                    basico2 = basico[:ul_fim] + itens + basico[ul_fim:]
                    html = html[:b0] + basico2 + html[b1:]; avisos.append(u"plano básico: %d bônus bloqueados acrescentados" % len(nomes))
    # 2c. CTA de cada plano é obrigatório: se foi apagado, volta (o link fica no placeholder até o operador colar o checkout)
    for cls, href, classe_cta in (("full", "#COLOCAR-CHECKOUT-COMPLETO", "cta sm"), ("basic", "#COLOCAR-CHECKOUT-BASICO", "cta sm gray")):
        m = re.search(r'<div class="plan %s[^"]*"' % cls, html)
        if not m: continue
        i0, i1 = _bloco_div(html, m.start()); card = html[i0:i1]
        if 'class="cta' in card: continue
        plano = "completo" if cls == "full" else "basico"
        texto = CTAS.get(idioma_da_pagina(html), CTAS["pt"])[plano]
        m_link = re.search(r'<a[^>]*data-checkout="%s"[^>]*href="([^"]*)"' % plano, html)
        href_final = (u'data-checkout="%s" href="%s"' % (plano, m_link.group(1))) if m_link else (u'href="%s"' % href)
        fim = card.rfind("</div>")
        card2 = card[:fim] + u'<a %s class="%s">%s</a>' % (href_final, classe_cta, texto) + card[fim:]
        html = html[:i0] + card2 + html[i1:]; avisos.append(u"CTA do plano %s reposto" % plano)
    # 2d. texto dos CTAs dos planos é fixo (regra do operador), no idioma da página
    html = ctas_dos_planos(html, avisos)
    html = selo_do_hero(html, avisos)
    html = frase_do_plano_completo(html, avisos)
    html = faixa_do_topo(html, avisos)
    html = emoji_nas_duas_pontas(html, avisos)
    html = garantia_de_30(html, avisos)
    html = sem_soma_dos_bonus(html, avisos)
    html = receber_termina_nos_bullets(html, avisos)
    html = receber_sem_preco(html, avisos)
    html = js_resiliente(html, avisos)
    # 2e. bloco de depoimentos (Depoimentos/depoimentos.json ou TEXTOS.md + fotos D01..D03) logo depois dos planos.
    # Na tradução a página é cópia da origem e traz o bloco dela: é sempre refeito daqui (ou sai), e foto da origem
    # que ainda estiver na página é erro, porque seria nome inventado do país novo em cima de gente do país antigo.
    origem = DP.origem_da_traducao(pasta)
    traducao = origem is not None
    html = DP.aplicar(pasta, html, idioma_da_pagina(html), avisos, refazer=traducao, so_da_saida=traducao)
    velhas = DP.fotos_da_origem(pasta, html, origem) if traducao else []
    if velhas:
        avisos.append(ERRO_DEPOIMENTO + u" a página ainda mostra foto de depoimento da origem (%s): troque pela foto "
                      u"de Depoimentos/saida ou tire a imagem" % u", ".join(velhas))
    # 3. brancos que viraram variável de bloco (páginas antigas) voltam para --white
    root_pag, _ = EP._root(html)
    for k, v in list(root_pag.items()):
        if k != "--white" and v.strip().lower() in ("#fff", "#ffffff", "white") and ("var(%s)" % k) in html:
            html = html.replace("var(%s)" % k, "var(--white)"); avisos.append(u"%s (branco) unificado em --white" % k)
    html, n = EP.variabilizar(html)
    # 4. relatório do que diverge estruturalmente (não é corrigido aqui)
    sp, st = _secoes(html), _secoes(tpl)
    if sp != st: avisos.append(u"DIVERGE: seções %s x template %s" % (sp, st))
    slots_t = set(re.sub(r"-[a-z0-9-]+-580", "-N-580", s) for s in re.findall(r'src="(img/[^"]+)"', tpl) if "carrossel" not in s)
    slots_p = set(re.sub(r"-[a-z0-9-]+-580", "-N-580", s) for s in re.findall(r'src="(img/[^"]+)"', html) if "carrossel" not in s)
    if slots_t - slots_p: avisos.append(u"DIVERGE: slots de imagem do template sem uso: %s" % sorted(slots_t - slots_p))
    io.open(p, "w", encoding="utf-8").write(html)
    return avisos


if __name__ == "__main__":
    args = sys.argv[1:]; tpl = None
    if "--template" in args:
        i = args.index("--template"); tpl = args[i + 1]; del args[i:i + 2]
    av = conformar(args[0], tpl)
    for a in av: print(a)
    sys.exit(1 if any(a.startswith(ERRO_DEPOIMENTO) for a in av) else 0)
