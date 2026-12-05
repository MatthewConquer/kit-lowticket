# -*- coding: utf-8 -*-
u"""Conforma a página de vendas de um app à norma da casa, e aponta o que ela não pode consertar.

    python3 conformar_pagina_app.py <pasta da construção> <idioma>

É o gêmeo do `conformar_pagina.py`, que no low ticket roda duas vezes dentro do fluxo e é a razão de
aquelas páginas saírem iguais e certas sem ninguém olhar. As premissas aqui são outras: uma oferta e
um checkout, sem plano básico e completo; a página pode ter vindo de um clone de WordPress, então o
texto do botão mora dentro de um `<span>` do Elementor; e a copy de app tem frase que a norma não
deixa entrar, que o `editar_pagina_app.conferir_copy` já sabe achar.

Corrige sozinho: `lang` do documento, texto dos CTAs, checkout igual em todos os botões, idioma do
selo do hero e separador decimal do preço. Só aponta: garantia fora da política, prazo escrito no
acesso (a POL-1 diz vitalício), palavra proibida e palavra exigida que falta.

Idempotente: a segunda passada na mesma página não muda byte nenhum e não devolve aviso de correção.
Sai com código 1 quando algum aviso começa com `ERRO`, que é o que faz o passo do fluxo falhar.
"""
import io
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from construcao import conformar_pagina as CP
from construcao import editar_pagina_app as EA
from construcao import idiomas as I

ERRO = u"ERRO pagina do app:"

# O selo sem o cadeado: a página pode escrever o emoji como entidade (&#128274;), e o que importa
# conferir é a frase, não o desenho ao lado dela.
_SO_LETRA = re.compile(u"[^A-Z0-9%À-Ü ]")
SELO = dict((c, _SO_LETRA.sub(u"", CP.SELO_HERO[c].upper()).strip()) for c in CP.SELO_HERO)

RX_HTML = re.compile(r'(<html\b[^>]*\blang=")([^"]*)(")', re.I)
RX_ANCORA = re.compile(r'<a\b[^>]*href="([^"]+)"[^>]*>(.*?)</a>', re.S | re.I)
RX_SPAN_BOTAO = re.compile(r'(<span[^>]*class="[^"]*button-text[^"]*"[^>]*>)(.*?)(</span>)', re.S | re.I)
RX_SO_TEXTO = re.compile(r"^[^<>]+$")
RX_PRECO = re.compile(u"(R\\$|US\\$|\\$|€|£)(\\s?)(\\d{1,3}(?:[.,]\\d{3})*)([.,])(\\d{2})\\b")
RX_PRAZO = re.compile(u"(\\d{1,3})(\\s*-?\\s*)(dias|días|jours|days|day)\\b", re.I | re.U)
RX_ACESSO_COM_PRAZO = re.compile(
    u"(acesso|acceso|accès|access)[^.<>]{0,40}?(\\d{1,3})\\s*(meses|mês|months|month|anos|años|ans|years|year)\\b",
    re.I | re.U)
# Qual moeda cada simbolo anuncia: o aviso e por moeda, nao por desenho do simbolo,
# senao "US$" numa oferta em ingles (cujo simbolo da tabela e "$") viraria falso alarme.
MOEDA_DO_SIMBOLO = {u"R$": u"BRL", u"US$": u"USD", u"$": u"USD",
                    u"\u20ac": u"EUR", u"\u00a3": u"GBP"}
GARANTIA_DIAS = 30


def _checkouts(html):
    u"""Os href de checkout da página, na ordem em que aparecem."""
    return [h for h, _ in RX_ANCORA.findall(html)
            if any(k in h for k in EA.CHECKOUT_HOSTS)]


def lang_do_documento(html, idioma, avisos):
    u"""O `lang` do `<html>` é o locale do idioma da oferta (pt-BR, es-MX, fr-FR, en-US)."""
    alvo = I.dados(idioma)["locale"]
    m = RX_HTML.search(html)
    if m:
        if m.group(2) == alvo:
            return html
        avisos.append(u"lang corrigido de %s para %s" % (m.group(2) or u"(vazio)", alvo))
        return html[:m.start()] + m.group(1) + alvo + m.group(3) + html[m.end():]
    m2 = re.search(r"<html\b([^>]*)>", html, re.I)
    if not m2:
        avisos.append(ERRO + u" a página não tem a tag <html>: não dá para marcar o lang")
        return html
    avisos.append(u"lang %s posto no <html>, que estava sem" % alvo)
    return html[:m2.start()] + u'<html lang="%s"%s>' % (alvo, m2.group(1)) + html[m2.end():]


def texto_dos_ctas(html, idioma, avisos):
    u"""Todo botão que leva ao checkout diz a mesma coisa, no idioma da oferta.

    O texto mora dentro de um `<span ... button-text>` quando a página veio do Elementor, e direto
    dentro do `<a>` quando veio do template da casa. Âncora com marcação mais funda que isso é
    apontada, não adivinhada: reescrever HTML que não se entende é pior que avisar.
    """
    alvo = I.dados(idioma)["cta_app"]
    saida, fim, n = [], 0, 0
    for m in RX_ANCORA.finditer(html):
        href, dentro = m.group(1), m.group(2)
        if not any(k in href for k in EA.CHECKOUT_HOSTS):
            continue
        novo = None
        ms = RX_SPAN_BOTAO.search(dentro)
        if ms and ms.group(2).strip() != alvo:
            novo = dentro[:ms.start()] + ms.group(1) + alvo + ms.group(3) + dentro[ms.end():]
        elif not ms and RX_SO_TEXTO.match(dentro.strip() or u"<") and dentro.strip() != alvo:
            novo = alvo
        elif not ms and not RX_SO_TEXTO.match(dentro.strip() or u"<"):
            avisos.append(u"CTA com marcação que eu não reconheço: confira o texto do botão à mão")
        if novo is None:
            continue
        saida.append(html[fim:m.start()] + m.group(0).replace(dentro, novo, 1))
        fim = m.end()
        n += 1
    if not n:
        return html
    avisos.append(u"o texto dos bot\u00f5es de checkout \u00e9 fixo pela norma da casa: "
                  u"reposto em %d bot\u00e3o(\u00f5es), no idioma da oferta" % n)
    return u"".join(saida) + html[fim:]


def um_checkout_so(html, idioma, avisos):
    u"""O mesmo link em todos os botões: o primeiro que a página usa vale para os outros."""
    hrefs = _checkouts(html)
    if not hrefs:
        avisos.append(ERRO + u" a página não tem link de checkout")
        return html
    certo, trocados = hrefs[0], 0
    for h in set(hrefs[1:]):
        if h != certo:
            html = html.replace(u'href="%s"' % h, u'href="%s"' % certo)
            trocados += 1
    if trocados:
        avisos.append(u"checkout unificado em %d link(s) que apontavam para outro lugar" % trocados)
    return html


def selo_do_hero(html, idioma, avisos):
    u"""O selo de compra segura existe e está no idioma da oferta.

    Quando não existe, aponta: numa página que pode ter vindo de fora não há como saber onde é o
    hero, e inventar um selo no lugar errado é pior do que pedir que alguém o ponha.
    """
    alvo = SELO[idioma]
    if alvo in _SO_LETRA.sub(u"", html.upper()):
        return html
    for c, frase in SELO.items():
        if c == idioma:
            continue
        # a busca e no html cru, com re.I: fatiar pelas posicoes de html.upper() desalinha o corte
        # quando ha letra que cresce ao subir de caixa (o 'ss' do alemao, as ligaduras)
        m = re.search(re.escape(frase).replace(u"\\ ", u"[\\s\u00a0]+"), html, re.I)
        if m:
            avisos.append(u"selo do hero reposto no idioma da oferta")
            return html[:m.start()] + alvo + html[m.end():]
    m = RX_ANCORA.search(html)
    while m and not any(k in m.group(1) for k in EA.CHECKOUT_HOSTS):
        m = RX_ANCORA.search(html, m.end())
    if not m:
        return html
    avisos.append(u"selo de compra segura posto antes do primeiro bot\u00e3o de compra")
    return html[:m.start()] + u'<p class="lt-selo">%s</p>' % alvo + html[m.start():]


def preco_no_idioma(html, idioma, avisos):
    u"""O separador decimal do preço é o do idioma (vírgula em pt e fr, ponto em es e en).

    Só o separador: símbolo e espaçamento ficam como a página escreveu, porque trocá-los mudaria a
    moeda anunciada, que é decisão da oferta e não do conformador.
    """
    d = I.dados(idioma)
    sep = u"," if d["decimal"] == "virgula" else u"."
    mil = u"." if sep == u"," else u","
    n, outras = [0], set()

    def troca(m):
        if MOEDA_DO_SIMBOLO.get(m.group(1)) not in (None, d["moeda"]):
            outras.add(m.group(1))
        inteiro = re.sub(u"[.,]", mil, m.group(3))
        if m.group(4) == sep and inteiro == m.group(3):
            return m.group(0)
        n[0] += 1
        return m.group(1) + m.group(2) + inteiro + sep + m.group(5)

    novo = RX_PRECO.sub(troca, html)
    if n[0]:
        avisos.append(u"separador de %d pre\u00e7o(s) corrigido para o formato do idioma "
                      u"(milhar %r, decimal %r)" % (n[0], mil, sep))
    for s in sorted(outras):
        avisos.append(u"a p\u00e1gina anuncia pre\u00e7o em %s e a oferta \u00e9 em %s: confira a moeda"
                      % (s, d["moeda"]))
    return novo


def garantia_e_prazo(html, idioma, avisos):
    u"""Aponta, nunca conserta: garantia diferente de 30 dias e prazo escrito no acesso.

    A POL-1 do `POLITICA-UPSELL.md` diz que o acesso é vitalício, então prazo escrito ao lado da
    palavra acesso contradiz o que a casa decidiu vender. Nenhum dos dois se corrige sozinho: mudar
    número de garantia ou de prazo numa página de vendas é decisão do dono, não do script.
    """
    for m in RX_PRAZO.finditer(html):
        # a palavra pode vir antes ("garantia de 7 dias") ou depois ("7 dias de garantia", que e
        # como o template da casa escreve): olhar so para tras deixava passar a pagina real
        volta = html[max(0, m.start() - 80):m.end() + 80].lower()
        if int(m.group(1)) != GARANTIA_DIAS and u"garanti" in volta:
            avisos.append(ERRO + u" garantia de %s dias, e a casa trabalha com %d"
                          % (m.group(1), GARANTIA_DIAS))
    m = RX_ACESSO_COM_PRAZO.search(html)
    if m:
        avisos.append(ERRO + u" a página põe prazo no acesso (%s %s), e a POL-1 diz vitalício"
                      % (m.group(2), m.group(3)))
    return html


PASSADAS = (lang_do_documento, texto_dos_ctas, um_checkout_so, selo_do_hero, preco_no_idioma,
            garantia_e_prazo)


def conformar(pasta, idioma):
    u"""Corrige a página no disco e devolve a lista de avisos. Idempotente."""
    if not EA.existe(pasta):
        # nao e falha de conformidade: e oferta que ainda nao tem pagina, e travar o ticket por
        # isso pararia a fase antes de o passo que cria a pagina ter rodado.
        return [u"não há página do app nesta oferta: nada a conformar"]
    p = EA.caminho(pasta)
    with io.open(p, encoding="utf-8") as f:
        antes = f.read()
    html, avisos = antes, []
    for passada in PASSADAS:
        html = passada(html, idioma, avisos)
    if html != antes:
        EA._guardar_original(pasta)
        with io.open(p, "w", encoding="utf-8", newline="\n") as f:
            f.write(html)
    for a in (EA.ler(pasta) or {}).get(u"avisos", []):
        avisos.append((u"proibida: %s, em “%s”" % (a["o_que"], a["onde"]))
                      if a["tipo"] == u"proibida" else (u"faltando: %s" % a["o_que"]))
    return avisos


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print(u"uso: conformar_pagina_app.py <pasta da construção> <idioma>")
        sys.exit(2)
    av = conformar(sys.argv[1], sys.argv[2])
    for a in av:
        print(a)
    sys.exit(1 if any(a.startswith(ERRO) for a in av) else 0)
