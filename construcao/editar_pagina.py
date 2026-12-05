# -*- coding: utf-8 -*-
"""Edição da página montada (pagina/index.html) pelo painel: links de checkout, pixel na head e paleta (:root).

    ler(pasta_da_oferta)            -> {"checkout_basico", "checkout_completo", "pixel", "paleta": {var: cor}, "original": {var: cor}}
    aplicar(pasta_da_oferta, dados) -> None ou mensagem de erro

Regras: o pixel entra no topo da <head> (logo após o <meta charset>) entre os marcadores <!-- pixel:inicio --> e <!-- pixel:fim --> (reeditável);
os botões de checkout ganham data-checkout="basico|completo" na primeira troca (o template vem com
href="#COLOCAR-CHECKOUT-BASICO" / "#COLOCAR-CHECKOUT-COMPLETO"); a paleta original fica guardada em
pagina/_paleta_original.json para restaurar. Nada de GTM é tocado além do bloco que o operador colou.
"""
import io, json, os, re

MARCA_INI, MARCA_FIM = "<!-- pixel:inicio -->", "<!-- pixel:fim -->"
PULSO_INI, PULSO_FIM = "/* pulso:inicio */", "/* pulso:fim */"


def css_pulso(seg, planos=True, escala=1.035):
    # sempre o mockup do COMPLETO: o do hero e o do card do plano completo (nunca o do básico)
    alvos = ".hero-mock,.plan.full .plan-mock"
    return (u"%s@keyframes pulsar{0%%,100%%{transform:scale(1)}50%%{transform:scale(%.3f)}}%s{animation:pulsar %.2fs ease-in-out infinite;will-change:transform}%s"
            % (PULSO_INI, escala, alvos, seg, PULSO_FIM))
PLACEHOLDER = {"basico": "#COLOCAR-CHECKOUT-BASICO", "completo": "#COLOCAR-CHECKOUT-COMPLETO"}


def _arq(pasta): return os.path.join(pasta, "pagina", "index.html")


def _root(html):
    m = re.search(r":root\s*\{([^}]*)\}", html)
    if not m: return {}, None
    vars_ = {}
    for k, v in re.findall(r"(--[a-zA-Z0-9-]+)\s*:\s*([^;]+)", m.group(1)):
        vars_[k] = v.strip()
    return vars_, m


_PROP = {"background": "bg", "background-color": "bg", "color": "cor", "border-color": "borda", "border": "borda", "border-top": "borda", "border-bottom": "borda",
         "box-shadow": "sombra", "outline": "borda", "fill": "cor", "stroke": "cor", "text-shadow": "sombra"}


def variabilizar(html):
    """Cores hex escritas direto no CSS (fora do :root) viram variáveis no :root, para a paleta cobrir a página inteira.
    O nome vem do primeiro seletor e da propriedade onde a cor aparece (.hero{background:#2A2118} -> --hero-bg). Idempotente."""
    atual, m = _root(html)
    if not m: return html, 0
    novos = {}; n = 0; nomes_rodada = {}
    def nome_para(sel, prop, hexa):
        base = re.sub(r"[^a-z0-9]+", "-", (re.findall(r"\.([a-zA-Z0-9_-]+)", sel) or [re.sub(r"[^a-zA-Z0-9]", "", sel.split(",")[0].split()[0] or "cor")])[0].lower()).strip("-") or "cor"
        cand = "--%s-%s" % (base, _PROP.get(prop, prop.replace("-", "")))
        i = 2; c = cand
        while c in nomes_rodada and nomes_rodada[c].lower() != hexa.lower(): c = "%s-%d" % (cand, i); i += 1   # mesmo bloco, duas cores: -2, -3
        nomes_rodada[c] = hexa
        return c
    def trata_style(bloco):
        nonlocal n
        # regra a regra: seletor { prop: valor; ... }
        def regra(mr):
            sel, corpo = mr.group(1), mr.group(2)
            if sel.strip().startswith(":root"): return mr.group(0)
            def decl(md):
                nonlocal n
                prop, val = md.group(1).strip().lower(), md.group(2)
                def hexsub(mh):
                    nonlocal n
                    h = mh.group(0)
                    if len(h) == 4: h = "#" + "".join(c * 2 for c in h[1:])
                    if h.upper() in ("#FFFFFF", "#000000"):
                        # branco e preto são neutros, não paleta de bloco: branco vai para --white (se existir), preto fica como está
                        if h.upper() == "#FFFFFF" and "--white" in atual: n += 1; return "var(--white)"
                        return mh.group(0)
                    chave = novos.get(h.upper())
                    if not chave:
                        chave = nome_para(sel, prop, h); novos[h.upper()] = chave
                        if chave not in atual: atual[chave] = h   # valor já escolhido pelo operador no :root prevalece
                    n += 1
                    return "var(%s)" % chave
                return prop + ":" + re.sub(r"#(?:[0-9a-fA-F]{6}|[0-9a-fA-F]{3})\b", hexsub, val)
            return sel + "{" + re.sub(r"([a-zA-Z-]+)\s*:\s*([^;{}]+)", lambda md: decl(md), corpo) + "}"
        return re.sub(r"([^{}]+)\{([^{}]*)\}", regra, bloco)
    html2 = re.sub(r"(<style[^>]*>)(.*?)(</style>)", lambda ms: ms.group(1) + trata_style(ms.group(2)) + ms.group(3), html, flags=re.S | re.I)
    if not n: return html, 0
    atual2, m2 = _root(html2)
    bloco = u":root{" + u";".join(u"%s:%s" % (k, v) for k, v in atual.items()) + u"}"
    html2 = html2[:m2.start()] + bloco + html2[m2.end():]
    return html2, n


def ler(pasta):
    p = _arq(pasta)
    if not os.path.exists(p): return None
    html = io.open(p, encoding="utf-8").read()
    html2, n = variabilizar(html)
    if n:
        orig = os.path.join(pasta, "pagina", "_paleta_original.json")
        if not os.path.exists(orig):
            v0, _ = _root(html2)
            if v0: json.dump(v0, io.open(orig, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
        io.open(p, "w", encoding="utf-8").write(html2); html = html2
    d = {"checkout_basico": "", "checkout_completo": "", "pixel": "", "paleta": {}, "original": {}}
    for plano in ("basico", "completo"):
        m = re.search(r'<a([^>]*)data-checkout="%s"([^>]*)href="([^"]*)"' % plano, html) or re.search(r'<a[^>]*href="([^"]*)"[^>]*data-checkout="%s"' % plano, html)
        if m: d["checkout_" + plano] = m.group(m.lastindex)
        elif PLACEHOLDER[plano] in html: d["checkout_" + plano] = ""
    m = re.search(re.escape(MARCA_INI) + r"\n?(.*?)\n?" + re.escape(MARCA_FIM), html, re.S)
    if m: d["pixel"] = m.group(1).strip()
    d["paleta"], _ = _root(html)
    mp = re.search(re.escape(PULSO_INI) + r"(.*?)" + re.escape(PULSO_FIM), html, re.S)
    d["pulso"] = {"ativo": bool(mp), "seg": float((re.search(r"pulsar ([\d.]+)s", mp.group(1)) or [None, "2"])[1]) if mp else 2.0,
                  "planos": bool(mp and ".plan-mock" in mp.group(1)), "escala": float((re.search(r"scale\(([\d.]+)\)\}\}", mp.group(1)) or [None, "1.035"])[1]) if mp else 1.035}
    orig = os.path.join(pasta, "pagina", "_paleta_original.json")
    d["original"] = json.load(io.open(orig, encoding="utf-8")) if os.path.exists(orig) else dict(d["paleta"])
    sug = os.path.join(pasta, "pagina", "_paleta_sugerida.json")
    d["sugerida"] = json.load(io.open(sug, encoding="utf-8")) if os.path.exists(sug) else None
    d["sugerindo"] = os.path.exists(os.path.join(pasta, "pagina", "_sugerindo"))
    return d


def aplicar(pasta, dados):
    p = _arq(pasta)
    if not os.path.exists(p): return u"a página ainda não existe"
    html = io.open(p, encoding="utf-8").read()
    orig = os.path.join(pasta, "pagina", "_paleta_original.json")
    if not os.path.exists(orig):
        v, _ = _root(html)
        if v: json.dump(v, io.open(orig, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    # checkout
    for plano in ("basico", "completo"):
        link = (dados.get("checkout_" + plano) or "").strip()
        if not link: continue
        if not re.match(r"^https?://", link, re.I): return u"link do checkout %s precisa começar com https://" % plano
        if PLACEHOLDER[plano] in html:
            html = html.replace(u'href="%s"' % PLACEHOLDER[plano], u'data-checkout="%s" href="%s"' % (plano, link))
        else:
            html = re.sub(r'(<a[^>]*data-checkout="%s"[^>]*href=")[^"]*(")' % plano, lambda m: m.group(1) + link + m.group(2), html)
    # pixel
    if "pixel" in dados:
        pix = (dados.get("pixel") or "").strip()
        html = re.sub(r"\n?" + re.escape(MARCA_INI) + r".*?" + re.escape(MARCA_FIM) + r"\n?", "\n", html, flags=re.S)
        if pix:
            # o mais alto possível na head: logo depois do <meta charset> (ou do <head>), nunca no body
            m = re.search(r"<meta[^>]*charset[^>]*>", html, re.I) or re.search(r"<head[^>]*>", html, re.I)
            if not m: return u"a página não tem <head>"
            html = html[:m.end()] + u"\n%s\n%s\n%s" % (MARCA_INI, pix, MARCA_FIM) + html[m.end():]
    # pulso do mockup
    if "pulso" in dados:
        pu = dados["pulso"] or {}
        html = re.sub(r"\n?" + re.escape(PULSO_INI) + r".*?" + re.escape(PULSO_FIM) + r"\n?", "\n", html, flags=re.S)
        if pu.get("ativo"):
            i = html.rfind("</style>")
            if i > 0: html = html[:i] + css_pulso(float(pu.get("seg") or 2), bool(pu.get("planos")), float(pu.get("escala") or 1.035)) + "\n" + html[i:]
    # paleta
    paleta = dados.get("paleta") or {}
    if paleta:
        atual, m = _root(html)
        if not m: return u"a página não tem bloco :root"
        for k, v in paleta.items():
            v = (v or "").strip()
            if k in atual and v and re.match(r"^(#[0-9a-fA-F]{3,8}|rgba?\([^)]*\)|[a-zA-Z]+)$", v): atual[k] = v
        bloco = u":root{" + u";".join(u"%s:%s" % (k, v) for k, v in atual.items()) + u"}"
        html = html[:m.start()] + bloco + html[m.end():]
    io.open(p, "w", encoding="utf-8").write(html)
    return None


def _ocorrencias(src, alvo):
    out = []; k = src.find(alvo)
    while k != -1: out.append(k); k = src.find(alvo, k + 1)
    return out


RX_TITULO = re.compile(r"<(h[123])([^>]*)>(.*?)</\1>", re.S | re.I)


def titulos(pasta):
    """[{i, tag, texto, espaco}] dos h1/h2/h3 da página, na ordem; espaco = margin-bottom inline atual (px) ou None."""
    p = _arq(pasta)
    if not os.path.exists(p): return []
    src = io.open(p, encoding="utf-8").read(); out = []
    for i, m in enumerate(RX_TITULO.finditer(src)):
        txt = re.sub(r"\s+", " ", _unescape(re.sub(r"<[^>]+>", "", m.group(3)))).strip()
        if not txt: continue
        me = re.search(r"margin-bottom:\s*(\d+)px", m.group(2) or "")
        out.append({"i": i, "tag": m.group(1).lower(), "texto": txt, "espaco": int(me.group(1)) if me else None})
    return out


def espacar(pasta, i, px):
    """Espaço abaixo do título de índice i (na ordem de titulos()): margin-bottom inline em px (0 tira)."""
    p = _arq(pasta)
    if not os.path.exists(p): return u"a página ainda não existe"
    src = io.open(p, encoding="utf-8").read(); ms = list(RX_TITULO.finditer(src))
    if i < 0 or i >= len(ms): return u"título não encontrado"
    m = ms[i]; attrs = m.group(2) or ""
    st = re.search(r'style="([^"]*)"', attrs)
    decls = [d.strip() for d in (st.group(1) if st else "").split(";") if d.strip() and not d.strip().startswith("margin-bottom")]
    if px > 0: decls.append("margin-bottom:%dpx" % px)
    novo_attrs = re.sub(r'\s*style="[^"]*"', "", attrs) + ((' style="%s"' % ";".join(decls)) if decls else "")
    src = src[:m.start()] + "<%s%s>%s</%s>" % (m.group(1), novo_attrs, m.group(3), m.group(1)) + src[m.end():]
    io.open(p, "w", encoding="utf-8").write(src); return None


_TAGS_TEXTO = r"(?:p|li|span|h[1-6]|a|small|strong|em|b|td|th|label|summary)"
RX_BR_INICIO = re.compile(r"(<" + _TAGS_TEXTO + r"\b[^>]*>)\s*(?:<br\s*/?>\s*)+", re.I)
RX_BR_FIM = re.compile(r"\s*(?:<br\s*/?>\s*)+(</" + _TAGS_TEXTO + r">)", re.I)
RX_VAZIO = re.compile(r"<(p|li)\b[^>]*>(?:\s|&nbsp;|\xa0|<br\s*/?>)*</\1>\s*", re.I)


def limpar_html(src):
    """Sobras da edição no preview: <br> logo depois de abrir ou antes de fechar um elemento de texto, e parágrafos
    ou bullets que ficaram vazios (só espaço, &nbsp; ou <br>)."""
    src = RX_BR_INICIO.sub(r"\1", src); src = RX_BR_FIM.sub(r"\1", src)
    return RX_VAZIO.sub("", src)


def trocar_textos(pasta, pares):
    """pares = [{"a": texto original do nó, "b": texto novo, "n": ocorrência (0 = primeira vez que esse texto aparece na
    página, na ordem do documento), "el": tag}]. Todas as trocas são localizadas no HTML ORIGINAL e aplicadas de trás para
    frente: assim "37,90 -> 27,90" e "27,90 -> 17,90" no mesmo salvamento não se atropelam (a segunda não pega o texto que
    a primeira acabou de escrever), e o preço do completo e o do básico, quando iguais, são distinguidos pela ocorrência.
    Devolve (n trocados, [não encontrados])."""
    import html as _h
    p = _arq(pasta)
    if not os.path.exists(p): return 0, [u"a página ainda não existe"]
    src = io.open(p, encoding="utf-8").read(); falta = []; edicoes = []   # (inicio, fim, texto novo)
    for par in pares:
        a, b = par.get("a") or "", par.get("b") or ""
        if not a.strip() or a == b: continue
        # "\n" no texto novo é quebra de linha pedida pelo operador (Enter no editor): vira <br> dentro do mesmo elemento
        b = re.sub(u"[ \t\xa0]*\n[ \t\xa0]*", u"\n", b.replace("\r\n", "\n")).strip("\n")
        ea, eb = _h.escape(a, quote=False), _h.escape(b, quote=False).replace(u"\n", u"<br>")
        b = b.replace(u"\n", u"<br>")
        try: n = int(par.get("n") or 0)
        except (TypeError, ValueError): n = 0
        tag = (par.get("el") or "").lower(); achou = None
        if tag == "a" and not b.strip():
            if re.search(r'<a[^>]*class="cta[^"]*"[^>]*>\s*%s\s*</a>' % re.escape(ea), src): falta.append(u"botão mantido: " + a.strip()[:40]); continue   # CTA nunca some
        if not b.strip() and tag in ("li", "p", "h1", "h2", "h3", "h4", "h5", "span", "a", "small", "strong", "em", "b", "i", "td", "th", "label", "summary"):
            # o operador apagou o elemento inteiro (bullet, parágrafo): tira a tag com tudo dentro, não só o texto
            for alvo in (ea, a):
                rx = re.compile(r"<%s\b[^>]*>(?:(?!<%s\b|</%s>).)*?%s(?:(?!<%s\b|</%s>).)*?</%s>[ \t]*\n?" % (tag, tag, tag, re.escape(alvo), tag, tag, tag), re.S)
                ms = list(rx.finditer(src))
                if ms: m = ms[min(n, len(ms) - 1)]; achou = (m.start(), m.end(), u""); break
        if achou is None:
            for alvo, novo_ in ((u">" + ea + u"<", u">" + eb + u"<"), (u">" + a + u"<", u">" + b + u"<")):
                oc = _ocorrencias(src, alvo)
                if oc: k = oc[min(n, len(oc) - 1)]; achou = (k, k + len(alvo), novo_); break   # texto que preenche uma tag inteira: troca exata
        if achou is None and len(a.strip()) >= 12:
            for alvo, novo_ in ((ea, eb), (a, b)):
                oc = _ocorrencias(src, alvo)
                if oc: k = oc[min(n, len(oc) - 1)]; achou = (k, k + len(alvo), novo_); break   # trecho dentro de um texto maior (só se for longo o bastante para ser único)
        if achou is None: falta.append(a.strip()[:60])
        else: edicoes.append(achou)
    # aplica do fim para o início, pulando sobreposições (duas trocas no mesmo trecho: vale a primeira pedida)
    edicoes.sort(key=lambda x: (x[0], x[1])); limpas = []; fim_ant = -1
    for ini, fim, novo_ in edicoes:
        if ini < fim_ant: continue
        limpas.append((ini, fim, novo_)); fim_ant = fim
    for ini, fim, novo_ in reversed(limpas): src = src[:ini] + novo_ + src[fim:]
    limpo = limpar_html(src)
    if limpas or limpo != src: io.open(p, "w", encoding="utf-8").write(limpo)
    return len(limpas), falta


CARDS = ("stepcard", "step", "bcard", "fcard", "card", "testi-card", "faq-item", "plan")


def _bloco_tag(html, inicio, tag):
    """(ini, fim) do elemento <tag ...> que começa em `inicio`, respeitando aninhamento da mesma tag."""
    prof = 0
    for m in re.finditer(r"<%s\b[^>]*>|</%s>" % (tag, tag), html[inicio:]):
        if m.group(0).startswith("</"): prof -= 1
        else: prof += 1
        if prof == 0: return inicio, inicio + m.end()
    return inicio, len(html)


def _texto(html_trecho):
    t = re.sub(r"<(script|style|svg)\b.*?</\1>", " ", html_trecho, flags=re.S | re.I)
    t = re.sub(r"<[^>]+>", " ", t)
    return re.sub(r"\s+", " ", _unescape(t)).strip()


def _unescape(t):
    import html as _h
    return _h.unescape(t)


def remover_blocos(pasta, blocos, limpar_vazios=True):
    """blocos = [{"tag": "div", "cls": "stepcard", "txt": "início do texto do bloco"}] removidos pelo operador no preview.
    limpar_vazios: tira também qualquer card (CARDS) que ficou sem texto nenhum. Devolve (n removidos, [não achados])."""
    p = _arq(pasta)
    if not os.path.exists(p): return 0, [u"a página ainda não existe"]
    src = io.open(p, encoding="utf-8").read(); n = 0; falta = []
    def candidatos(tag, cls):
        out = []
        for m in re.finditer(r"<%s\b[^>]*class=\"([^\"]*)\"[^>]*>" % tag, src):
            if cls and cls not in m.group(1).split(): continue
            i, f = _bloco_tag(src, m.start(), tag); out.append((i, f))
        return out
    for b in blocos or []:
        tag = (b.get("tag") or "div").lower(); cls = (b.get("cls") or "").split()[0] if b.get("cls") else ""
        if cls in ("cta", "plan") or "cta" in (b.get("cls") or "").split(): falta.append(u"protegido: " + (b.get("txt") or cls)[:40]); continue
        alvo = re.sub(r"\s+", " ", (b.get("txt") or "")).strip()[:60]
        achou = None
        for i, f in candidatos(tag, cls):
            t = _texto(src[i:f])
            if (alvo and t.startswith(alvo)) or (not alvo and not t): achou = (i, f); break
        if not achou: falta.append(alvo or (cls or tag)); continue
        i, f = achou; src = src[:i] + src[f:]; n += 1
    if limpar_vazios:
        mudou = True
        while mudou:
            mudou = False
            for cls in CARDS:
                for i, f in candidatos("div", cls):
                    if not _texto(src[i:f]) and "<img" not in src[i:f]:
                        src = src[:i] + src[f:]; n += 1; mudou = True; break
                if mudou: break
    if n: io.open(p, "w", encoding="utf-8").write(src)
    return n, falta
