# -*- coding: utf-8 -*-
"""Bloco de depoimentos da página, montado a partir da pasta Depoimentos/ da construção.

Fonte de verdade: Depoimentos/depoimentos.json
    {"titulo": "...", "subtitulo": "...", "aviso": "", "itens": [{"foto": "D01.png", "nome": "...", "relacao": "...", "fala": "..."}]}
Se o JSON não existe mas existe Depoimentos/TEXTOS.md (fluxos antigos), ele é lido por heurística e o JSON é gravado
uma vez, para o operador corrigir o que quiser. As fotos Depoimentos/saida/D0N.png viram pagina/img/depoimento-N.webp (4:5).

O bloco entra logo depois da seção de planos (id="planos"), no estilo do carrossel do template (CSS .testi e o script
já existem no template de página). É inserido só quando a página ainda não tem <section id="depoimentos">;
para refazer a partir do JSON: python3 depoimentos_pagina.py <pasta> --refazer

Numa tradução (levar-idioma) a pasta da página é cópia da origem e chega com o bloco DELA: gente do país de origem em
pagina/img/depoimento-N.webp, o mesmo nome de arquivo das fotos novas. Depoimento não se traduz, então ali o bloco é
sempre refeito do depoimentos.json desta pasta, com as fotos sempre de Depoimentos/saida, e sai enquanto o JSON não existe.
"""
import hashlib, io, os, re, json, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

LARG = 640  # largura em que a foto é gravada; a altura segue a proporção original (a foto entra inteira)

# A CAIXA da foto é sempre 4:5, como o placeholder do template, e a foto entra inteira dentro dela
# (object-fit: contain). Sem isto, uma foto 2:3 deixa o card 20% mais alto que os das outras páginas.
ESTILO_FOTO = (u'<style>.testi-foto-box{width:100%;aspect-ratio:4/5;background:var(--white,#fff);'
               u'display:flex;align-items:center;justify-content:center;overflow:hidden}'
               u'.testi-foto{width:auto;max-width:100%;height:100%;object-fit:contain;'
               u'border-radius:0;margin:0;display:block}</style>')

TEXTOS = {
    "pt": {"titulo": u"VEJA O QUE QUEM JÁ USA ESTÁ DIZENDO", "sub": u"Relatos de quem já tem o material em mãos.",
           "cta": u"QUERO ACESSAR AGORA", "ant": u"Anterior", "prox": u"Próximo", "dep": u"Depoimento"},
    "es": {"titulo": u"MIRA LO QUE DICEN QUIENES YA LO USAN", "sub": u"Lo que cuentan quienes ya tienen el material en las manos.",
           "cta": u"QUIERO ACCEDER AHORA", "ant": u"Anterior", "prox": u"Siguiente", "dep": u"Testimonio"},
    # o francês cita entre « » (com espaço fixo), como as páginas francesas montadas à mão já faziam
    "fr": {"titulo": u"VOYEZ CE QUE DISENT CEUX QUI L'UTILISENT DÉJÀ", "sub": u"Les retours de ceux qui ont déjà le matériel en main.",
           "cta": u"JE VEUX ACCÉDER MAINTENANT", "ant": u"Précédent", "prox": u"Suivant", "dep": u"Témoignage",
           "aspas": (u"«\u00a0", u"\u00a0»")},
    "en": {"titulo": u"SEE WHAT PEOPLE WHO ALREADY USE IT ARE SAYING", "sub": u"Stories from people who already have the material in hand.",
           "cta": u"I WANT ACCESS NOW", "ant": u"Previous", "prox": u"Next", "dep": u"Testimonial"},
}

RX_SECAO = re.compile(r'(?:<style>[^<]*\.testi-foto-box.*?</style>\s*)?<section\b[^>]*\bid="depoimentos"[^>]*>.*?</section>\s*', re.S)


def _json(pasta): return os.path.join(pasta, "Depoimentos", "depoimentos.json")


def _esc(t):
    return (t or u"").replace(u"&", u"&amp;").replace(u"<", u"&lt;").replace(u">", u"&gt;").replace(u'"', u"&quot;")


# ---------- leitura heurística do TEXTOS.md (fluxos anteriores ao JSON) ----------
_RX_MARCA = re.compile(u"\\[[^\\]]*(?:fict|FICT|coletar)[^\\]]*\\]|\\((?:fict[ií]ci[oa]|ficticio|ficticia)\\)|\\*", re.I)
_RX_CAMPO = re.compile(u"^\\s*-?\\s*\\*\\*([^*:]+?)\\s*(?:\\([^)]*\\))?\\s*:\\*\\*\\s*(.+?)\\s*$")
_RX_ASPAS = re.compile(u"[\"“](.+?)[\"”]", re.S)


def _limpo(s):
    s = _RX_MARCA.sub(u"", s or u"")
    s = re.sub(u"\\s+", u" ", s).strip(u" ·:;,-–—")
    return s


def _cap(s): return (s[:1].upper() + s[1:]) if s else s


def _ler_secao(cab, linhas):
    campos = {}
    for l in linhas:
        m = _RX_CAMPO.match(l)
        if m: campos[_limpo(m.group(1)).lower()] = m.group(2).strip()
    def campo(*nomes):
        for k, v in campos.items():
            for n in nomes:
                if k.startswith(n): return _limpo(v)
        return u""
    nome = campo(u"nome", u"nombre", u"autor")
    cidade = campo(u"cidade", u"ciudad")
    ocup = campo(u"ocupa")
    relacao = campo(u"ubicaci", u"relac")
    # a fala: linhas ">" ou bloco ``` ou depois de **Texto:**
    cit = [l[1:].strip() for l in linhas if l.startswith(u">")]
    if not cit:
        m = re.search(u"```\\s*\\n(.*?)```", u"\n".join(linhas), re.S)
        if m: cit = [x.strip() for x in m.group(1).split(u"\n")]
    if not cit:
        j = u"\n".join(linhas); m = re.search(u"\\*\\*Texto:?\\*\\*\\s*\\n(.*?)(?:\\n\\*\\*|\\Z)", j, re.S)
        if m: cit = [x.strip() for x in m.group(1).split(u"\n")]
    texto = u"\n".join(x for x in cit if x)
    if not texto: return None
    autor_linha = u""
    m = _RX_ASPAS.match(texto.lstrip())
    if m:
        fala = m.group(1); resto = texto[m.end():]
    else:
        partes = [x for x in texto.split(u"\n") if x]
        bold = [x for x in partes if x.startswith(u"**")]
        fala = u" ".join(x for x in partes if not x.startswith(u"**")); resto = u"\n".join(bold)
    resto = _limpo(resto)
    if resto: autor_linha = resto
    # linha em negrito logo abaixo do cabeçalho: "**Nome**, cidade, ocupação" ou "**cidade, ocupação**"
    if not autor_linha:
        for l in linhas[:3]:
            if l.startswith(u"**") and not _RX_CAMPO.match(l):
                autor_linha = _limpo(l); break
    if not nome:
        c = re.sub(u"^(?:D0?\\d(?:\\.png)?|T\\d|Testimonio \\d|Depoimento \\d)\\s*", u"", cab.strip(), flags=re.I)
        c = c.strip(u" ·")
        c = _limpo(re.split(u"[·(\\[]", c)[0]) if re.search(u"[·(\\[]", c) else u""
        if c and len(c.split()) <= 4 and not re.search(u"\\d", c): nome = c
    if ocup or cidade: relacao = relacao or u", ".join(x for x in (_cap(ocup), cidade) if x)
    if autor_linha:
        if nome and autor_linha.lower().startswith(nome.lower()):
            resto2 = _limpo(autor_linha[len(nome):])
            if resto2 and not relacao: relacao = resto2
        elif not nome and u"," in autor_linha:
            nome, resto2 = autor_linha.split(u",", 1); nome = _limpo(nome); relacao = relacao or _limpo(resto2)
        elif not relacao:
            relacao = autor_linha
    if not relacao:
        relacao = u", ".join(x for x in (_cap(ocup), cidade) if x)
    fala = re.sub(u"\\s+", u" ", _limpo(fala)).strip(u"\"“” ")
    return {"nome": nome or u"", "relacao": _cap(relacao), "fala": fala}


def ler_textos_md(pasta):
    p = os.path.join(pasta, "Depoimentos", "TEXTOS.md")
    if not os.path.exists(p): return []
    src = io.open(p, encoding="utf-8").read()
    itens = []
    for parte in re.split(u"^##+ ", src, flags=re.M)[1:]:
        linhas = parte.split(u"\n"); cab = linhas[0]
        if len(itens) >= 3: break
        it = _ler_secao(cab, linhas[1:])
        if not it or len(it["fala"]) < 40: continue
        m = re.search(u"D0?(\\d)", cab) or re.search(u"(\\d)", cab)
        n = int(m.group(1)) if m else len(itens) + 1
        it["foto"] = u"D%02d.png" % n
        itens.append(it)
    return itens


# ---------- dados ----------
def carregar(pasta, lang="pt"):
    """Devolve o dict do bloco (ou None). Cria o JSON a partir do TEXTOS.md na primeira vez."""
    pj = _json(pasta)
    if os.path.exists(pj):
        try: return json.load(io.open(pj, encoding="utf-8"))
        except Exception: return None
    itens = ler_textos_md(pasta)
    if not itens: return None
    t = TEXTOS.get(lang, TEXTOS["pt"])
    d = {"titulo": t["titulo"], "subtitulo": t["sub"], "aviso": u"", "itens": itens, "origem": "TEXTOS.md (heurística)"}
    io.open(pj, "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, indent=1))
    return d


def preparar_fotos(pasta, itens, so_da_saida=False):
    """Depoimentos/saida/D0N.png -> pagina/img/depoimento-N.webp (640 de largura, inteira). Devolve [(arquivo, altura) ou None].
    so_da_saida (tradução): o depoimento-N.webp que já está em pagina/img pode ser a foto da origem, então nunca vale
    sozinho; a foto é sempre convertida de novo de Depoimentos/saida, e sem ela o card fica sem foto."""
    out = []
    dimg = os.path.join(pasta, "pagina", "img")
    for i, it in enumerate(itens, 1):
        src = os.path.join(pasta, "Depoimentos", "saida", it.get("foto") or (u"D%02d.png" % i))
        dst = os.path.join(dimg, "depoimento-%d.webp" % i)
        if not os.path.exists(src):
            if so_da_saida or not os.path.exists(dst): out.append(None); continue
        elif so_da_saida or not os.path.exists(dst) or os.path.getmtime(dst) < os.path.getmtime(src):
            try:
                from PIL import Image
                im = Image.open(src).convert("RGB"); w, h = im.size
                # a foto entra inteira (sem recorte): largura fixa, altura proporcional
                im = im.resize((LARG, int(round(h * LARG / float(w)))), Image.LANCZOS)
                if not os.path.isdir(dimg): os.makedirs(dimg)
                im.save(dst, "WEBP", quality=82, method=6)
            except Exception:
                out.append(None); continue
        try:
            from PIL import Image
            out.append((os.path.basename(dst), Image.open(dst).size[1]))
        except Exception: out.append(None)
    return out


# ---------- html ----------
def montar_html(dados, fotos, lang="pt"):
    t = TEXTOS.get(lang, TEXTOS["pt"])
    abre, fecha = t.get("aspas", (u"“", u"”"))
    slides, dots = [], []
    for i, it in enumerate(dados["itens"]):
        foto = fotos[i] if i < len(fotos) else None
        img = (u'<div class="testi-foto-box"><img class="testi-foto" src="img/%s" alt="%s" width="%d" height="%d" loading="lazy" decoding="async"></div>'
               % (foto[0], _esc(it.get("nome")), LARG, foto[1])) if foto else u""
        fala = (it.get("fala") or u"").strip(u" \"“”«»\u00a0\u202f")   # a aspa é do bloco: fala com aspa no JSON não dobra
        slides.append(u'<article class="testi-slide">%s<div class="testi-content"><span class="stars">★★★★★</span>'
                      u'<p class="testi-quote">%s%s%s</p><p class="testi-author">%s</p><p class="testi-relation">%s</p></div></article>'
                      % (img, abre, _esc(fala), fecha, _esc(it.get("nome")), _esc(it.get("relacao"))))
        dots.append(u'<button class="testi-dot%s" data-i="%d" aria-label="%s %d"></button>' % (" active" if i == 0 else "", i, t["dep"], i + 1))
    sub = u'<p class="testi-sub">%s</p>' % _esc(dados.get("subtitulo")) if dados.get("subtitulo") else u""
    aviso = u'<p class="testi-aviso">%s</p>' % _esc(dados.get("aviso")) if dados.get("aviso") else u""
    # o estilo da caixa só faz sentido quando existe foto
    return ((ESTILO_FOTO if any(fotos) else u"") + u'<section class="white" id="depoimentos"><div class="wrap center"><h2%s>%s</h2>%s'
            u'<div class="testi" id="testi"><button class="testi-arrow testi-prev" id="tPrev" aria-label="%s">‹</button>'
            u'<div class="testi-viewport"><div class="testi-track" id="tTrack">%s</div></div>'
            u'<button class="testi-arrow testi-next" id="tNext" aria-label="%s">›</button>'
            u'<div class="testi-dots" id="tDots">%s</div></div>%s'
            u'<a href="#planos" class="cta" style="margin-top:32px">%s</a></div></section>\n'
            % (u"" if sub else u' class="mb36"', _esc(dados.get("titulo")) or t["titulo"], sub, t["ant"], u"".join(slides),
               t["prox"], u"".join(dots), aviso, t["cta"]))


def aplicar(pasta, html, lang="pt", avisos=None, refazer=False, so_da_saida=False):
    """Insere o bloco depois da seção de planos (ou o refaz). Devolve o html. so_da_saida: ver preparar_fotos."""
    avisos = avisos if avisos is not None else []
    tem = RX_SECAO.search(html)
    if tem and not refazer: return html
    dados = carregar(pasta, lang)
    if not dados or not dados.get("itens"):
        if tem and so_da_saida:
            html = RX_SECAO.sub(u"", html)
            avisos.append(u"depoimentos: bloco da origem retirado (depoimento não se traduz; volta regerado quando houver Depoimentos/depoimentos.json)")
        elif tem: html = RX_SECAO.sub(u"", html); avisos.append(u"depoimentos: sem Depoimentos/, bloco retirado")
        else: avisos.append(u"depoimentos: sem Depoimentos/depoimentos.json nem TEXTOS.md, bloco não entrou")
        return html
    fotos = preparar_fotos(pasta, dados["itens"], so_da_saida)
    sem = [it.get("foto") or u"D%02d.png" % i for i, (it, f) in enumerate(zip(dados["itens"], fotos), 1) if not f]
    if so_da_saida and sem:
        avisos.append(u"depoimentos: sem foto em Depoimentos/saida para %s, card sem foto (a da origem não entra)" % u", ".join(sem))
    bloco = montar_html(dados, fotos, lang)
    if tem:
        html = html[:tem.start()] + bloco + html[tem.end():]; avisos.append(u"depoimentos: bloco refeito a partir do JSON")
        return html
    m = re.search(r'<section\b[^>]*\bid="planos"[^>]*>', html)
    if not m: avisos.append(u"depoimentos: página sem seção de planos, bloco não entrou"); return html
    fim = html.find(u"</section>", m.end())
    if fim < 0: return html
    fim += len(u"</section>")
    while fim < len(html) and html[fim] in u"\r\n": fim += 1
    html = html[:fim] + bloco + html[fim:]
    avisos.append(u"depoimentos: bloco inserido depois dos planos (%d itens, %d fotos)" % (len(dados["itens"]), len([f for f in fotos if f])))
    return html


# ---------- tradução ----------
RX_TRADUZIDA = re.compile(u"^Traduzida de:\\s*(\\S+)", re.M)
RX_PASTA_ORIGEM = re.compile(u"^Pasta de origem:\\s*(\\S+)", re.M)
RX_SRC = re.compile(r'\b(?:src|data-src)="([^"]+)"|\bsrcset="([^"]+)"')


def origem_da_traducao(pasta):
    """Pasta da oferta de origem quando `pasta` é uma tradução (linhas que o traduzir.py grava no IDIOMA.md e no
    ORIGEM.md); None quando não é. A linha mais nova vale: o ORIGEM.md de uma tradução de tradução tem as duas."""
    slug = absoluta = None
    for nome in ("IDIOMA.md", "ORIGEM.md"):
        txt = _ler(os.path.join(pasta, nome))
        if txt is None: continue
        s, a = RX_TRADUZIDA.findall(txt), RX_PASTA_ORIGEM.findall(txt)
        slug = slug or (s and s[-1]); absoluta = absoluta or (a and a[-1])
    if not slug: return None
    if absoluta and os.path.isdir(absoluta): return absoluta
    return os.path.join(os.path.dirname(os.path.normpath(pasta)), slug)   # a origem mora ao lado, em CONSTRUCAO/


def _ler(p):
    try:
        with io.open(p, encoding="utf-8") as f: return f.read()
    except (IOError, OSError, UnicodeDecodeError): return None


def _srcs(html):
    out = []
    for a, b in RX_SRC.findall(html):
        out += [a] if a else [x.strip().split()[0] for x in b.split(u",") if x.strip()]
    return set(x.split(u"?")[0].split(u"#")[0] for x in out)


def _hash(p):
    try:
        with open(p, "rb") as f: return hashlib.sha1(f.read()).hexdigest()
    except (IOError, OSError): return None


def fotos_da_origem(pasta, html, origem):
    """Os src da página que ainda são foto de depoimento da origem, pelo conteúdo (qualquer nome de arquivo). Foto de
    depoimento da origem = imagem do bloco de depoimentos dela que não aparece em nenhum outro ponto da página dela."""
    ho = _ler(os.path.join(origem or u"", "pagina", "index.html"))
    m = RX_SECAO.search(ho) if ho else None
    if not m: return []
    so_no_bloco = _srcs(m.group(0)) - _srcs(ho[:m.start()] + ho[m.end():])
    velhas = set(h for h in (_hash(os.path.join(origem, "pagina", s)) for s in so_no_bloco) if h)
    if not velhas: return []
    return sorted(s for s in _srcs(html) if _hash(os.path.join(pasta, "pagina", s)) in velhas)


if __name__ == "__main__":
    args = sys.argv[1:]
    if not args:
        print(__doc__); sys.exit(0)
    if args[0] == "--ler":
        for it in ler_textos_md(args[1]): print(json.dumps(it, ensure_ascii=False))
        sys.exit(0)
    pasta = args[0]; refazer = "--refazer" in args
    p = os.path.join(pasta, "pagina", "index.html")
    html = io.open(p, encoding="utf-8").read()
    m = re.search(r'<html[^>]*\blang="([a-zA-Z]{2})', html); lang = m.group(1).lower() if m else "pt"
    av = []; novo = aplicar(pasta, html, lang, av, refazer, so_da_saida=origem_da_traducao(pasta) is not None)
    if novo != html: io.open(p, "w", encoding="utf-8").write(novo)
    for a in av: print(a)
