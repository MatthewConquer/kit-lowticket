# -*- coding: utf-8 -*-
"""Coerência da matemática do ticket na página montada (template de página da skill paginas-de-vendas):

  básico:   âncora = valor de referência do produto (o <s> do card básico); "você economiza" = âncora - preço do básico
  completo: âncora = valor de referência do produto + soma dos "Valor: <s>R$X</s>" dos cards de bônus; "você economiza" = âncora - preço do completo

    python3 precos_pagina.py <pasta da construção>

Só mexe nos números; a copy em volta fica. Moeda e formato saem da própria página (o preço dos cards), nos quatro
idiomas: R$ 27,90 (pt), US$ 9.90 (es), 9,90 € (fr, com espaço comum, inseparável ou fino) e $9.90 ou $ 9.90 (en).
Valor certo não é reescrito (página certa sai igual); o errado ganha o número novo com o símbolo e o espaço que já
tinha e o decimal da página, o mesmo formato da frase do plano completo que o conformar_pagina.py escreve.

A referência do produto escrita no card errado é consertada antes da conta: a âncora certa do completo é
referência + bônus, sempre MAIOR que a soma dos bônus, então uma âncora no completo que não chega à soma, com o
básico sem âncora nenhuma, é a referência fora do lugar e vai para o card do básico (foi o que derrubou a
02-atlas-de-poda-de-fruteiras-b05 em 05/11/2026).

Card do básico só com preço, sem âncora nenhuma, é oferta que decidiu não anunciar referência (não existe
fonte para ela e número inventado é proibido): a referência do produto é então o próprio preço do básico, e
nada é escrito nesse card. Só vale quando a âncora do completo já fecha em básico + bônus; se não fecha,
existe uma referência que a página não diz, e aí o erro fica (travou a 01-...-apicultura-latam em 07/11/2026).

Saída 0: conferido, ou nada a conferir (sem os dois cards de plano, ou cards sem preço: template sem preço).
Saída 1: os cards têm preço mas a âncora ou a moeda não deu para ler. Sair 0 aí escondia que nada foi conferido
(foi assim com as páginas em francês e inglês até 27/09/2026).
"""
import io, os, re, sys

ERRO, NADA = u"ERRO: ", u"nada a conferir: "

# Dinheiro nos quatro idiomas: símbolo antes (R$ 27,90, US$ 9.90, $9.90, €9,90) ou € depois (9,90 €); entre os dois,
# nada, espaço comum, inseparável (U+00A0 ou &nbsp;) ou fino (U+202F); o € também como &euro;. Milhar por ponto,
# vírgula ou espaço inseparável/fino; com o € depois e centavos por vírgula, também espaço comum (1 106,30 €).
_ESP = u"(?:[ \u00a0\u202f]|&nbsp;)?"
_EURO = u"€|&euro;"
_NUM = u"\\d{1,3}(?:[.,\u00a0\u202f]\\d{3})+(?:[.,]\\d{1,2})?(?!\\d)|\\d+(?:[.,]\\d{1,2})?(?!\\d)"
_NUM_FR = u"\\d{1,3}(?: \\d{3})+,\\d{2}(?!\\d)|" + _NUM
RX_VALOR = re.compile(u"(?P<s1>R\\$|US\\$|\\$|%s)(?P<e1>%s)(?P<n1>%s)|(?P<n2>%s)(?P<e2>%s)(?P<s2>%s)" % (_EURO, _ESP, _NUM, _NUM_FR, _ESP, _EURO))
_DECIMAL = {u"R$": u",", u"€": u","}   # quando nenhum valor da página mostra centavos
RX_PRECO = re.compile(u'class="price"[^>]*>([^<]*)<')
RX_WAS = re.compile(u'class="was"[^>]*>(.*?)</p>', re.S)
RX_S = re.compile(u"<s>([^<]*)</s>")
RX_BONUS = re.compile(u'(class="val-bar">[^<]*<s>)([^<]*)(</s>)')
# a frase de economia depois do preço: economiza (pt), ahorras (es), économisez (fr), save (en). Entre a palavra e o
# valor só espaço, ':', tag e conector curto ("économie de", "a total of"): em "Save time: get it for $5.00 more" o
# valor é de upsell, não de economia, e fica como está
_ENTRE = u"(?:[\\s\u00a0\u202f:]|&nbsp;|<(?!/?p\\b)[^>]*>|\\b(?:de|of|a|an|um|uma|un|une|total|totale)\\b)*"
RX_ECONOMIA = re.compile(u"(?:(?:[eé]conom|ahorr)\\w*|\\bsav(?:e[sd]?|ings?)\\b)%s(?=(?:(?:R\\$|US\\$|\\$|%s)%s)?\\d)"
                         % (_ENTRE, _EURO, _ESP), re.I)
# o total dos bônus fora dos cards: "VALOR TOTAL DOS BÔNUS: R$ 195,40" e a pílula "6 Bonus Exclusifs, valeur totale 86,40 €"
RX_TOTAL_BONUS = re.compile(u"(?:valor total dos b[ôo]nus|valor total de los bonos|valeur totale des bonus|total bonus value)\\s*:?\\s*"
                            u"|class=\"pill\">[^<]*?(?:valor total|valeur totale|total value)\\s*:?\\s*", re.I)


def _num(s):
    """Número de um texto de preço; o último separador seguido de 1 ou 2 dígitos é o decimal
    ('R$ 1.234,56', '1 234,56 €' e '$1,234.56' -> 1234.56)."""
    s = re.sub(u"[^\\d.,]", u"", s or u"").strip(u".,")
    if not s: return None
    m = re.search(u"[.,](\\d{1,2})$", s)
    try: return float(re.sub(u"[.,]", u"", s[:m.start()] if m else s) + u"." + (m.group(1) if m else u"0"))
    except ValueError: return None


def _estilo(m):
    """(símbolo, símbolo antes do número?, espaço entre eles, separador decimal ou None) de um valor achado por RX_VALOR;
    &euro; conta como €."""
    antes = bool(m.group("s1")); n = m.group("n1" if antes else "n2")
    d = re.search(u"[.,](?=\\d{1,2}$)", n)
    return (m.group("s1" if antes else "s2").replace(u"&euro;", u"€"), antes, m.group("e1" if antes else "e2"), d.group(0) if d else None)


def _escrever(v, est, inteiro=False):
    """O número `v` no estilo `est` (o da página, ou o de um valor dela)."""
    if not est: return u"%.2f" % v
    s, antes, esp, dec = est
    n = (u"%d" % round(v)) if inteiro else (u"%.2f" % v).replace(u".", dec or _DECIMAL.get(s, u"."))
    return s + esp + n if antes else n + esp + s


def _trocar(m, v, est, inteiro=False):
    """O texto do valor `m` com o número `v`: na moeda da página, guarda o símbolo como estava escrito (€ ou &euro;),
    o lado e o espaço; em outra moeda, sai no formato da página. O decimal é sempre o da página."""
    s, antes, esp, _ = _estilo(m)
    if s != est[0]: return _escrever(v, est, inteiro)
    return _escrever(v, (m.group("s1" if antes else "s2"), antes, esp, est[3]), inteiro)


def _certo(m, v, est):
    """O valor `m` já diz `v`, na moeda e com o decimal da página."""
    s, _, _, dec = _estilo(m)
    return s == est[0] and dec in (None, est[3]) and abs(_num(m.group(0)) - v) < 0.005


def _bloco_div(html, inicio):
    prof = 0
    for m in re.finditer(r"<div\b[^>]*>|</div>", html[inicio:]):
        prof += -1 if m.group(0).startswith("</") else 1
        if prof == 0: return inicio, inicio + m.end()
    return inicio, len(html)


def _achar(trecho, rx):
    """O primeiro valor em dinheiro dentro do grupo 1 de `rx` no trecho (posições no trecho)."""
    for t in rx.finditer(trecho):
        v = RX_VALOR.search(trecho, t.start(1), t.end(1))
        if v: return v
    return None


def _card(html, cls):
    """O card de plano `cls` (full/basic): onde está, o preço e os valores (matches, posições no card) do preço, da
    âncora (p.was ou <s>, antes do preço) e da frase de economia (depois do preço)."""
    m = re.search(u'<div class="plan %s[^"]*"' % cls, html)
    if not m: return None
    i0, i1 = _bloco_div(html, m.start()); blk = html[i0:i1]
    c = {"ini": i0, "fim": i1, "blk": blk, "preco": None, "m_preco": None, "m_ancora": None, "m_economia": None}
    mp = RX_PRECO.search(blk); c["tem_preco"] = bool(mp)
    if not mp: return c
    c["m_preco"] = RX_VALOR.search(blk, mp.start(1), mp.end(1))
    c["preco"] = _num(c["m_preco"].group(0) if c["m_preco"] else mp.group(1))
    c["m_ancora"] = _achar(blk[:mp.start()], RX_WAS) or _achar(blk[:mp.start()], RX_S)
    for k in RX_ECONOMIA.finditer(blk, mp.end()):
        c["m_economia"] = RX_VALOR.match(blk, k.end())
        if c["m_economia"]: break
    return c


def _estilo_pagina(f, b):
    """Moeda e formato da página: a moeda que mais aparece nos preços e âncoras dos cards (empate: a do preço do
    completo); lado e espaço do primeiro valor nessa moeda (&nbsp; vira o caractere); decimal do primeiro deles que
    mostra centavos."""
    ms = [m for m in (f["m_preco"], b["m_preco"], b["m_ancora"], f["m_ancora"]) if m]
    if not ms: return None
    s, antes, esp, _ = _estilo(max(ms, key=lambda m: sum(_estilo(x)[0] == _estilo(m)[0] for x in ms)))
    dec = next((_estilo(m)[3] for m in ms if _estilo(m)[0] == s and _estilo(m)[3]), None)
    return (s, antes, esp.replace(u"&nbsp;", u"\u00a0"), dec or _DECIMAL.get(s, u"."))


def _val(m):
    return _num(m.group(0)) if m else None


def _was_com_valor(blk):
    """O primeiro p.was do card que tem dinheiro dentro (um p.was de prosa sem número não é âncora)."""
    for m in RX_WAS.finditer(blk):
        if RX_VALOR.search(m.group(1)): return m
    return None


def _referencia_para_o_basico(html, f, b, avisos):
    """A âncora que ficou no card do completo é a referência do produto: escreve ela no card do básico.

    Copia, não move: o número do completo é reescrito logo depois com a conta certa (referência + bônus), e o
    texto em volta já está no idioma da página, então serve para os dois cards. Se o básico não tiver p.was,
    ganha um antes do preço, como no template.
    """
    m = _was_com_valor(f["blk"]); texto = m.group(1) if m else f["m_ancora"].group(0)
    mp = RX_PRECO.search(b["blk"])
    alvo = next((w for w in RX_WAS.finditer(b["blk"]) if w.end() <= mp.start()), None)
    if alvo:
        blk = b["blk"][:alvo.start(1)] + texto + b["blk"][alvo.end(1):]
    else:
        i = b["blk"].rfind(u"<p", 0, mp.start())
        blk = b["blk"][:i] + u'<p class="was">%s</p>' % texto + b["blk"][i:]
    avisos.append(u"referência do produto (%s) estava no card do completo: escrita na âncora do básico"
                  % re.sub(u"<[^>]+>", u"", texto).strip())
    return html[:b["ini"]] + blk + html[b["fim"]:]


def _referencia_inferida(b, p_basic, soma_bonus, anc_full):
    """O card do básico não anuncia âncora e a do completo já fecha em preço do básico + bônus.

    Então a referência do produto é o próprio preço do básico: é o que a oferta decidiu mostrar. Uma âncora
    do completo que NÃO fecha aí é referência que a página não diz, e isso não se adivinha.
    """
    return bool(p_basic and soma_bonus and anc_full and not b["m_economia"]
                and abs(anc_full - (p_basic + soma_bonus)) < 0.005)


def ler(pasta):
    """Números atuais da página: referência do produto, valores dos bônus, preços, âncoras e economias."""
    p = os.path.join(pasta, "pagina", "index.html")
    if not os.path.exists(p): return None
    html = io.open(p, encoding="utf-8").read()
    f, b = _card(html, "full"), _card(html, "basic")
    if not (f and b): return None
    est = _estilo_pagina(f, b)
    bonus = [v for v in (_num(m.group(2)) for m in RX_BONUS.finditer(html)) if v]
    p_full, p_basic, ref, anc_full = f["preco"], b["preco"], _val(b["m_ancora"]), _val(f["m_ancora"])
    inferida = _referencia_inferida(b, p_basic, sum(bonus), anc_full) if ref is None else False
    if inferida: ref = p_basic
    return {"referencia_inferida": inferida, "moeda": est[0] if est else None, "bonus": bonus, "soma_bonus": sum(bonus), "preco_completo": p_full, "preco_basico": p_basic, "referencia": ref,
            "ancora_completo": anc_full, "economia_completo": (anc_full - p_full) if (anc_full and p_full) else None,
            "economia_basico": (ref - p_basic) if (ref and p_basic) else None, "fmt": lambda v: _escrever(v, est)}


def _redistribuir(bonus, alvo, inteiros):
    """Reparte `alvo` entre os bônus na proporção dos valores atuais; inteiros quando os atuais eram inteiros."""
    if not bonus: return []
    soma = sum(bonus) or 1.0
    novos = [(b * alvo / soma) for b in bonus]
    novos = [float(round(v)) if inteiros else round(v, 2) for v in novos]
    dif = round(alvo - sum(novos), 2)
    i = max(range(len(novos)), key=lambda k: novos[k]); novos[i] = round(novos[i] + dif, 2)   # fecha a soma no maior
    return novos


def _acertar(c, anc, prc, est, rotulo, avisos):
    """O trecho do card com a âncora `anc` e a economia `anc - prc`; só o número que estava errado é reescrito."""
    blk = c["blk"]
    for m, v, o in ((c["m_economia"], anc - prc, u"economia"), (c["m_ancora"], anc, u"âncora")):   # de trás para a frente
        if not m or _certo(m, v, est): continue
        novo = _trocar(m, v, est); blk = blk[:m.start()] + novo + blk[m.end():]
        avisos.append(u"%s: %s %s -> %s" % (rotulo, o, m.group(0), novo))
    return blk


def ajustar(pasta, economia_completo=None, economia_basico=None):
    p = os.path.join(pasta, "pagina", "index.html")
    if not os.path.exists(p): return [u"página não existe"]
    original = html = io.open(p, encoding="utf-8").read(); avisos = []
    f, b = _card(html, "full"), _card(html, "basic")
    if not (f and b): return [NADA + u"a página não tem os dois cards de plano (plan full e plan basic)"]
    if not (f["tem_preco"] or b["tem_preco"]): return [NADA + u"os cards de plano não têm preço (p.price)"]
    est = _estilo_pagina(f, b); fmt = lambda v: _escrever(v, est)
    p_full, p_basic, ref = f["preco"], b["preco"], _val(b["m_ancora"])
    bonus = [v for v in (_num(m.group(2)) for m in RX_BONUS.finditer(html)) if v]
    soma_bonus = sum(bonus)
    # sem âncora no básico e com uma no completo que não chega à soma dos bônus: é a referência do produto no card
    # errado, não o total. Sem valor de bônus na página não dá para distinguir uma coisa da outra, e aí o erro fica
    ancora_f = _val(f["m_ancora"]) if f["m_ancora"] else None
    if ref is None and soma_bonus and ancora_f and ancora_f <= soma_bonus:
        html = _referencia_para_o_basico(html, f, b, avisos)
        f, b = _card(html, "full"), _card(html, "basic")
        est = _estilo_pagina(f, b); fmt = lambda v: _escrever(v, est)
        p_full, p_basic, ref = f["preco"], b["preco"], _val(b["m_ancora"])
    # o básico só com preço: a referência do produto é ele mesmo, e nada é escrito nesse card
    inferida = _referencia_inferida(b, p_basic, soma_bonus, _val(f["m_ancora"])) if ref is None else False
    if inferida:
        ref = p_basic
        avisos.append(u"card do básico sem âncora: a referência do produto é o próprio preço do básico (%s)" % fmt(ref))
    elif ref is None and b["m_economia"] and _val(f["m_ancora"]):
        return [ERRO + u"o card do básico anuncia economia (%s) sem âncora nenhuma: não dá para saber de que "
                u"valor ela sai" % b["m_economia"].group(0)]
    if not (p_full and p_basic and ref and est):
        return [ERRO + u"não achei preço ou âncora nos cards (completo %s, básico %s, referência %s): a matemática não foi conferida" % (p_full, p_basic, ref)]
    if economia_basico is not None and inferida:
        return [ERRO + u"o card do básico não tem âncora onde escrever a economia de %s: a página mostra só o preço"
                % fmt(float(economia_basico))]
    if economia_basico is not None:
        ref = p_basic + float(economia_basico); avisos.append(u"referência do produto ajustada para %s (básico %s + economia %s)" % (fmt(ref), fmt(p_basic), fmt(float(economia_basico))))
    if economia_completo is not None and bonus:
        alvo = p_full + float(economia_completo) - ref
        if alvo <= 0: return [ERRO + u"economia impossível: %s deixaria os bônus sem valor (referência %s já é maior que completo + economia)" % (fmt(float(economia_completo)), fmt(ref))]
        inteiros = all(float(x).is_integer() for x in bonus)
        novos = _redistribuir(bonus, alvo, inteiros)
        sem_centavos = lambda mv: inteiros and not _estilo(mv)[3]   # "R$17" segue sem centavos; "19,00 €" segue com
        k = [0]
        def sub_val(m):
            v = novos[k[0]] if k[0] < len(novos) else None; k[0] += 1
            if v is None: return m.group(0)
            t = m.group(2); mv = RX_VALOR.search(t)
            return m.group(1) + (t[:mv.start()] + _trocar(mv, v, est, sem_centavos(mv)) + t[mv.end():] if mv else _escrever(v, est, inteiros)) + m.group(3)
        html = RX_BONUS.sub(sub_val, html)
        for m in reversed(list(RX_TOTAL_BONUS.finditer(html))):
            mv = RX_VALOR.match(html, m.end())
            if mv: html = html[:mv.start()] + _trocar(mv, sum(novos), est, sem_centavos(mv)) + html[mv.end():]
        avisos.append(u"bônus revalorados: %s (soma %s)" % (u", ".join(fmt(v) for v in novos), fmt(sum(novos))))
        bonus = novos; soma_bonus = sum(novos)
        f, b = _card(html, "full"), _card(html, "basic")
    novos_cards = [(c, _acertar(c, anc, prc, est, rot, avisos)) for c, anc, prc, rot in ((f, ref + soma_bonus, p_full, u"completo"), (b, ref, p_basic, u"básico"))]
    for c, blk in sorted(novos_cards, key=lambda t: -t[0]["ini"]):
        html = html[:c["ini"]] + blk + html[c["fim"]:]
    if html != original: io.open(p, "w", encoding="utf-8").write(html)
    avisos.append(u"referência do produto %s + %d bônus (%s) = âncora do completo %s; completo %s economiza %s; básico %s economiza %s"
                  % (fmt(ref), len(bonus), fmt(soma_bonus), fmt(ref + soma_bonus), fmt(p_full), fmt(ref + soma_bonus - p_full), fmt(p_basic), fmt(ref - p_basic)))
    if not bonus: avisos.append(u"AVISO: nenhum valor de bônus nos cards (val-bar)")
    for c, rot in ((f, u"completo"), (b, u"básico")):
        if c["m_preco"] and _estilo(c["m_preco"])[0] != est[0]: avisos.append(u"AVISO: preço do %s em %s e o resto dos cards em %s" % (rot, _estilo(c["m_preco"])[0], est[0]))
    return avisos


def main(args):
    args = list(args); ec = eb = None
    if "--economia-completo" in args: i = args.index("--economia-completo"); ec = float(args[i + 1]); del args[i:i + 2]
    if "--economia-basico" in args: i = args.index("--economia-basico"); eb = float(args[i + 1]); del args[i:i + 2]
    avisos = ajustar(args[0], ec, eb)
    for a in avisos: print(a)
    return 1 if any(a.startswith(ERRO) for a in avisos) else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
