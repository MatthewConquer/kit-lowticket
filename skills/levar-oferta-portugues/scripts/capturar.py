# -*- coding: utf-8 -*-
u"""Fase 0: baixa a pagina gringa para o disco e diz de que idioma ela e'.

    python capturar.py <url> "<Oferta>" [--origem EN|ES|FR]
        -> Downloads\\BR - <Oferta>\\origem\\index.html + as imagens, e um RELATORIO.txt com o idioma
           detectado, as imagens com texto e o que a pagina promete.
    python capturar.py --local "<pasta ja' baixada>" "<Oferta>"
        -> pula o download (voce ja' usou a skill clone-website ou salvou a pagina a mao)

NAO e' um clonador completo: baixa o HTML e as imagens referenciadas, o suficiente para inventariar,
extrair o texto e ver o que precisa virar imagem em portugues. Para uma copia fiel de layout (CSS,
fontes, JS), use a skill `clone-website` ANTES e depois rode aqui com --local.

O HTML baixado e' material de leitura e de extracao de texto: e' dele que o extrair.py tira os
segmentos do origem-pt.json. As imagens baixadas sao referencia para os prompts de mockup (entram como
IMAGEM 1 na fase 4), nao ativos para publicar. Ver references/mockups-br.md.
"""
import io, json, os, re, sys, urllib.parse, urllib.request
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import pt_comum as F

DL = os.environ.get("OFERTAS_DIR", os.path.join(os.path.expanduser("~"), "Downloads"))
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"}
IMG = re.compile(r"\.(webp|png|jpe?g|gif|avif)(\?|$)", re.I)


def baixar(url, destino, timeout=30):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        dados = r.read()
    os.makedirs(os.path.dirname(destino), exist_ok=True)
    io.open(destino, "wb").write(dados)
    return len(dados)


def imagens_do_html(html, base_url):
    u"""(url_absoluta, caminho_relativo) de cada imagem referenciada no HTML e no CSS inline."""
    achados, vistos = [], set()
    for m in re.finditer(r'(?:src|data-src|href)=["\']([^"\']+)|url\((["\']?)([^)"\']+)\2\)', html):
        src = m.group(1) or m.group(3)
        if not src or src.startswith("data:") or not IMG.search(src):
            continue
        if src in vistos:
            continue
        vistos.add(src)
        achados.append((urllib.parse.urljoin(base_url, src), src.split("?")[0].lstrip("/")))
    return achados


def texto_visivel(html):
    u"""Corpo + atributos visiveis + <title> e <meta>. O title e a description contam: aparecem na aba,
    no Google e no compartilhamento, e e' onde o numero da headline costuma estar."""
    i = html.find("<body")
    cabeca, corpo = (html[:i], html[i:]) if i > 0 else (u"", html)
    corpo = re.sub(r"<script.*?</script>|<style.*?</style>|<!--.*?-->", " ", corpo, flags=re.S)
    t = re.sub(r"<[^>]+>", " ", corpo)
    t += u" " + u" ".join(re.findall(r'\b(?:alt|title|placeholder|aria-label)="([^"]*)"', corpo))
    t += u" " + u" ".join(re.findall(r"<title>(.*?)</title>", cabeca, re.S))
    t += u" " + u" ".join(re.findall(r'<meta[^>]+content="([^"]*)"', cabeca))
    return re.sub(r"\s+", " ", t)


def relatorio(base, html, origem, placar, imgs):
    texto = texto_visivel(html)
    lang = re.search(r'<html[^>]*lang="([^"]*)"', html)
    h1 = re.search(r"<h1[^>]*>(.*?)</h1>", html, re.S)
    h1t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h1.group(1))).strip() if h1 else u"(sem H1)"
    linhas = [
        u"IDIOMA DE ORIGEM",
        u"  detectado : %s   (placar %s)" % (F.ORIGEM[origem]["nome"], placar),
        u"  lang do HTML: %s" % (lang.group(1) if lang else u"(sem lang)"),
        u"  -> confirme e grave no MANIFESTO (inventariar.py --origem)",
        u"",
        u"H1: %s" % h1t[:160],
        u"",
        u"NÚMEROS DA PÁGINA (o que NÃO pode mudar na tradução, exceto ticket, garantia e unidade)",
        u"  %s" % (F.valores(texto)[:40] or u"(nenhum)"),
        u"",
        u"O QUE PRECISA VIRAR IMAGEM EM PORTUGUÊS (%d imagens)" % len(imgs),
    ]
    for u_, rel in imgs[:60]:
        linhas.append(u"  %s" % rel)
    linhas += [u"",
               u"ATENÇÃO",
               u"  Cada imagem acima com texto desenhado vira uma peça do pacote Mockups BR (fase 4):",
               u"  entra como IMAGEM 1 no prompt e o Codex reproduz trocando só o texto pelos pares",
               u"  ORIGEM→PT. Ver references/mockups-br.md.",
               u"  Os depoimentos não atravessam: nome, rosto e print são de pessoas reais do outro país."]
    io.open(os.path.join(base, "RELATORIO.txt"), "w", encoding="utf-8").write(u"\n".join(linhas) + u"\n")
    print(u"\n".join(linhas))


def capturar(url, oferta, origem_forcada=None):
    base = os.path.join(DL, "BR - " + oferta)
    org = os.path.join(base, "origem")
    os.makedirs(org, exist_ok=True)
    print(u"baixando %s" % url)
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=30) as r:
        bruto = r.read()
        final = r.geturl()
    html = bruto.decode("utf-8", "replace")
    io.open(os.path.join(org, "index.html"), "w", encoding="utf-8", newline="").write(html)
    imgs = imagens_do_html(html, final)
    ok = 0
    for u_, rel in imgs:
        alvo = os.path.join(org, rel.replace("/", os.sep))
        if os.path.exists(alvo):
            ok += 1
            continue
        try:
            baixar(u_, alvo)
            ok += 1
        except Exception as e:
            print(u"  ! %s  (%s)" % (rel, e))
    print(u"%d/%d imagens baixadas em %s" % (ok, len(imgs), org))
    texto = texto_visivel(html)
    det, placar = F.detectar(texto)
    origem = F.origem_de(origem_forcada) if origem_forcada else det
    io.open(os.path.join(base, "ORIGEM.json"), "w", encoding="utf-8").write(json.dumps(
        {"url": final, "origem": origem, "detectado": det, "placar": placar,
         "pasta_origem": os.path.abspath(org), "imagens": [rel for _, rel in imgs]}, ensure_ascii=False, indent=1))
    relatorio(base, html, origem, placar, imgs)
    print(u"\n-> %s" % base)
    print(u"próximo: python inventariar.py \"%s\" \"%s\" --origem %s" % (org, oferta, origem))


def local(pasta, oferta, origem_forcada=None):
    base = os.path.join(DL, "BR - " + oferta)
    os.makedirs(base, exist_ok=True)
    html = io.open(os.path.join(pasta, "index.html"), encoding="utf-8", errors="replace").read()
    imgs = imagens_do_html(html, "")
    texto = texto_visivel(html)
    det, placar = F.detectar(texto)
    origem = F.origem_de(origem_forcada) if origem_forcada else det
    io.open(os.path.join(base, "ORIGEM.json"), "w", encoding="utf-8").write(json.dumps(
        {"url": None, "origem": origem, "detectado": det, "placar": placar,
         "pasta_origem": os.path.abspath(pasta), "imagens": [rel for _, rel in imgs]}, ensure_ascii=False, indent=1))
    relatorio(base, html, origem, placar, imgs)
    print(u"\n-> %s" % base)
    print(u"próximo: python inventariar.py \"%s\" \"%s\" --origem %s" % (pasta, oferta, origem))


if __name__ == "__main__":
    a = sys.argv[1:]
    org = a[a.index("--origem") + 1] if "--origem" in a else None
    if a and a[0] == "--local":
        local(a[1], a[2], org)
    else:
        capturar(a[0], a[1], org)
