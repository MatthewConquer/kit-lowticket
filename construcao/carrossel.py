# -*- coding: utf-8 -*-
"""Carrosséis da página montada (pagina/index.html): listar, trocar/reordenar imagens, altura, criar e remover.

Um carrossel é um <div class="marquee ..."><div class="marquee__track">...imgs...</div></div> (template de página da skill paginas-de-vendas).
Imagens novas vêm das páginas geradas (Entregavel/saida, Bonus/*/saida) e são copiadas para pagina/img/carrossel/ como webp.
A altura fica por carrossel em style="--alt:500px;--altm:400px" (regra CSS injetada uma vez).
"""
import io, os, re

RX_MQ = re.compile(r'<div class="marquee[^"]*"[^>]*>\s*<div class="marquee__track">(.*?)</div>\s*</div>', re.S)
RX_IMG = re.compile(r'<img[^>]*src="([^"]*)"[^>]*>', re.S)
CSS_ALT = u".marquee .a4-livre{height:var(--alt,500px)}@media(max-width:640px){.marquee .a4-livre{height:var(--altm,400px)}}"


def _arq(pasta): return os.path.join(pasta, "pagina", "index.html")
def _ler(pasta): return io.open(_arq(pasta), encoding="utf-8").read()
def _gravar(pasta, html): io.open(_arq(pasta), "w", encoding="utf-8").write(html)


def _garantir_css(html):
    if CSS_ALT in html: return html
    i = html.rfind("</style>")
    return html[:i] + CSS_ALT + "\n" + html[i:] if i > 0 else html


def _alt(tag):
    m = re.search(r'alt="([^"]*)"', tag)
    return m.group(1) if m else ""


def _alturas(abertura):
    m1 = re.search(r"--alt:\s*(\d+)px", abertura); m2 = re.search(r"--altm:\s*(\d+)px", abertura)
    return (int(m1.group(1)) if m1 else 500), (int(m2.group(1)) if m2 else 400)


def _secoes(html):
    """[(inicio, fim, titulo)] de cada <section> de primeiro nível."""
    out = []
    for m in re.finditer(r"<section\b[^>]*>", html):
        fim = html.find("</section>", m.end())
        if fim < 0: continue
        t = re.search(r"<h[12][^>]*>(.*?)</h[12]>", html[m.end():fim], re.S)
        titulo = re.sub(r"<[^>]+>", "", t.group(1)).strip() if t else ""
        cls = re.search(r'class="([^"]*)"', m.group(0)); cls = cls.group(1).split()[0] if cls else "section"
        out.append((m.start(), fim + len("</section>"), (titulo[:70] if titulo else u"") + u" (%s)" % cls))
    return out


def listar(pasta):
    """[{idx, imgs:[{src, alt}], alt, altm, secao}] e as seções da página (para posicionar um carrossel novo)."""
    if not os.path.exists(_arq(pasta)): return [], []
    html = _ler(pasta); secs = _secoes(html); out = []
    for i, m in enumerate(RX_MQ.finditer(html)):
        abertura = html[m.start():html.find(">", m.start()) + 1]
        alt, altm = _alturas(abertura)
        imgs = [{"src": im.group(1), "alt": _alt(im.group(0))} for im in RX_IMG.finditer(m.group(1))]
        secao = next((s[2] for s in secs if s[0] <= m.start() < s[1]), "")
        out.append({"idx": i, "imgs": imgs, "alt": alt, "altm": altm, "secao": secao})
    return out, [s[2] for s in secs]


def fontes(pasta):
    """Imagens disponíveis para o carrossel: páginas do entregável e dos bônus já geradas, mais as que a página já usa."""
    out = []
    for sub in ("Entregavel/saida",) + tuple("Bonus/%s/saida" % b for b in (sorted(os.listdir(os.path.join(pasta, "Bonus"))) if os.path.isdir(os.path.join(pasta, "Bonus")) else [])):
        d = os.path.join(pasta, sub)
        if not os.path.isdir(d): continue
        for raiz, ds, fs in os.walk(d):          # subpastas também (saida/carrossel, saida/libro)
            ds[:] = sorted(x for x in ds if not x.startswith("_"))
            for f in sorted(fs):
                if not f.lower().endswith((".png", ".webp", ".jpg", ".jpeg")) or f.startswith("_"): continue
                rel = os.path.relpath(os.path.join(raiz, f), pasta).replace("\\", "/")
                out.append({"rel": rel, "grupo": u"entregável" if sub.startswith("Entregavel") else sub.split("/")[1]})
    d = os.path.join(pasta, "pagina", "img", "carrossel")
    if os.path.isdir(d):
        for f in sorted(os.listdir(d)):
            if f.lower().endswith((".png", ".webp", ".jpg", ".jpeg")): out.append({"rel": "pagina/img/carrossel/" + f, "grupo": u"já na página"})
    return out


def nome_destino(rel):
    """Nome que a fonte `rel` ganha em pagina/img/carrossel/ (sem copiar nada): serve para saber se ela já está no carrossel."""
    if rel.startswith("pagina/img/carrossel/"): return rel[len("pagina/img/carrossel/"):]
    base = re.sub(r"[^a-z0-9-]+", "-", os.path.splitext(os.path.basename(rel))[0].lower()).strip("-")[:50]
    prefixo = "e-" if rel.startswith("Entregavel") else ("b-" + re.sub(r"[^a-z0-9]", "", rel.split("/")[1].lower())[:12] + "-")
    return prefixo + base + ".webp"


def _numero(nome):
    m = re.match(r"^(?:[a-z]-)?0*(\d{1,3})(?:\D|$)", os.path.basename(nome).lower())
    return int(m.group(1)) if m else None


def onde_esta(pasta, carrosseis, rel):
    """Índices (0-based) dos carrosséis em que a fonte `rel` já aparece: pelo nome de destino, ou pelo número da página
    (as 10 do fluxo se chamam a-06.webp para a página 006-...)."""
    alvo = nome_destino(rel); n = _numero(rel)
    out = []
    for c in carrosseis:
        for i in c["imgs"]:
            base = os.path.basename(i["src"])
            if base == alvo or (n is not None and re.match(r"^[ab]-\d{1,3}\.", base) and _numero(base) == n):
                out.append(c["idx"]); break
    return out


def importar(pasta, rel):
    """Copia uma imagem para pagina/img/carrossel/ (webp, lado maior 1000 px) e devolve o src relativo à página."""
    if rel.startswith("pagina/img/carrossel/"): return rel[len("pagina/"):]
    origem = os.path.normpath(os.path.join(pasta, rel))
    if not origem.startswith(os.path.normpath(pasta)) or not os.path.isfile(origem): return None
    dest_dir = os.path.join(pasta, "pagina", "img", "carrossel"); os.makedirs(dest_dir, exist_ok=True)
    base = re.sub(r"[^a-z0-9-]+", "-", os.path.splitext(os.path.basename(origem))[0].lower()).strip("-")[:50]
    prefixo = "e-" if rel.startswith("Entregavel") else ("b-" + re.sub(r"[^a-z0-9]", "", rel.split("/")[1].lower())[:12] + "-")
    nome = nome_destino(rel); dest = os.path.join(dest_dir, nome)
    if not os.path.exists(dest):
        try:
            from PIL import Image
            im = Image.open(origem); im.thumbnail((1000, 1000)); im.convert("RGB").save(dest, "WEBP", quality=82)
        except Exception:
            import shutil; nome = prefixo + base + os.path.splitext(origem)[1].lower(); dest = os.path.join(dest_dir, nome); shutil.copy(origem, dest)
    return "img/carrossel/" + nome


def _img_tag(src, alt=""):
    return u'<img class="a4-livre" src="%s" alt="%s" loading="lazy" decoding="async">' % (src, alt.replace('"', ""))


def _bloco(srcs, alt, altm, extra_cls=""):
    return (u'<div class="marquee%s" style="--alt:%dpx;--altm:%dpx"><div class="marquee__track">%s</div></div>'
            % ((" " + extra_cls) if extra_cls else "", alt, altm, u"".join(_img_tag(s) for s in srcs)))


def salvar(pasta, idx, srcs, alt, altm):
    """Reescreve o carrossel idx com a lista de srcs (já relativos à página) e as alturas."""
    html = _garantir_css(_ler(pasta)); ms = list(RX_MQ.finditer(html))
    if idx < 0 or idx >= len(ms): return u"carrossel não encontrado"
    if not srcs: return u"o carrossel precisa de pelo menos uma imagem (para tirar o carrossel, use Remover)"
    m = ms[idx]; abertura = html[m.start():html.find(">", m.start()) + 1]
    cls = re.search(r'class="marquee([^"]*)"', abertura).group(1).strip()
    velhos = {im.group(1): _alt(im.group(0)) for im in RX_IMG.finditer(m.group(1))}
    novo = (u'<div class="marquee%s" style="--alt:%dpx;--altm:%dpx"><div class="marquee__track">%s</div></div>'
            % ((" " + cls) if cls else "", int(alt), int(altm), u"".join(_img_tag(s, velhos.get(s, "")) for s in srcs)))
    _gravar(pasta, html[:m.start()] + novo + html[m.end():]); return None


def remover(pasta, idx):
    html = _ler(pasta); ms = list(RX_MQ.finditer(html))
    if idx < 0 or idx >= len(ms): return u"carrossel não encontrado"
    m = ms[idx]; _gravar(pasta, html[:m.start()] + html[m.end():]); return None


def novo(pasta, pos, srcs, alt=500, altm=400, titulo=""):
    """pos = 'c:<idx>' (logo abaixo do carrossel idx, mesma seção) ou 's:<idx>' (seção nova depois da seção idx, com título opcional)."""
    if not srcs: return u"escolha pelo menos uma imagem"
    html = _garantir_css(_ler(pasta))
    if pos.startswith("c:"):
        ms = list(RX_MQ.finditer(html)); i = int(pos[2:])
        if i < 0 or i >= len(ms): return u"carrossel de referência não encontrado"
        html = html[:ms[i].end()] + _bloco(srcs, alt, altm, "mq2") + html[ms[i].end():]
    else:
        secs = _secoes(html); i = int(pos[2:])
        if i < 0 or i >= len(secs): return u"seção não encontrada"
        sec = (u'<section class="soft"><div class="wrap center">%s%s</div></section>'
               % ((u'<h2 class="mb36">%s</h2>' % titulo.replace("<", "")) if titulo else u"", _bloco(srcs, alt, altm)))
        html = html[:secs[i][1]] + "\n" + sec + html[secs[i][1]:]
    _gravar(pasta, html); return None
