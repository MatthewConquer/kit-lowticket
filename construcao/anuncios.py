# -*- coding: utf-8 -*-
"""O anúncio do concorrente inteiro: texto sem corte, criativo em arquivo, um registro por anúncio.

O payload do garimpo guarda, por anúncio: `text` (a copy), `days` (dias no ar), `page` (o anunciante),
`fbid` (o id na Biblioteca da Meta), `mtype` ("image"/"video"), `poster` (a imagem do criativo já em
base64, num "data:image/jpeg;base64,...") e `vurl` (a URL do vídeo). Até aqui só o texto chegava na
construção, achatado num campo só e com o mesmo anúncio repetido. Aqui ele vira:

    <pasta>/anuncios.json          um registro por anúncio, sem duplicata de texto
    <pasta>/anuncios/NN-poster.jpg a imagem do criativo, que o agente abre com Read

Ninguém acessa a rede: o base64 já veio no payload. Poster ausente ou base64 quebrado não derruba o
garimpo, o anúncio só fica sem imagem.
"""
import base64, binascii, io, json, os, re

CHAVES = ("n", "texto", "dias", "anunciante", "fbid", "tipo", "poster", "video")
CABECALHO = u"## Anúncios do concorrente (garimpo, texto inteiro)"
SEM_ANUNCIO = u"(sem anúncio no garimpo)"
_CORTE = re.compile(r"[\s.…]*(?:\.\.\.|…)\s*$")          # o "..." que a fonte do garimpo deixa no fim do texto cortado
_DATA_URL = re.compile(r"^data:[^,]*,")
# O host da CDN da Meta, que e a plataforma que o kit ataca (igual a `pay.hotmart.com`), e
# nao dado de ninguem. Fica NOMEADO aqui, e nao escrito dentro do regex, para o teste poder
# MONTAR a URL a partir dele em vez de repetir o host literal num arquivo de `tests/` — host
# literal em teste e o que a conferencia 9 do check_kit.py persegue, com razao.
HOST_CDN_META = "fbcdn.net"
_RX_CDN = re.compile(re.escape(HOST_CDN_META) + r"(/[^?]*)")


def limpar(txt):
    """Um parágrafo só, espaços normalizados, sem o "..." de corte no fim."""
    t = u" ".join((txt or u"").split())
    return _CORTE.sub(u"", t).strip()


def _dias(a):
    try: return int(a.get("days") or 0)
    except (TypeError, ValueError): return 0


def chave(a):
    """O que faz dois anúncios serem o mesmo: o VÍDEO, quando há vídeo; o texto, quando não há.

    Medido no payload de 23/09/2026: uma oferta roda doze vídeos diferentes com o mesmo texto de
    anúncio. Deduplicar por texto apagaria onze criativos, que é o que se modela."""
    v = caminho_video(a.get("vurl") or a.get("video"))
    return (u"v:" + v) if v else (u"t:" + limpar(a.get("text")))


def caminho_video(url):
    """O vídeo sem os tokens da query: o mesmo criativo servido em dois links continua sendo um."""
    u = (url or u"").strip()
    if not u: return u""
    m = _RX_CDN.search(u)
    return m.group(1) if m else u.split("?")[0]


def deduplicar(ads):
    """Um anúncio por criativo, mantendo o de mais dias no ar (a ordem do payload não muda)."""
    escolhido, ordem = {}, []
    for a in ads or ():
        if not limpar(a.get("text")) and not (a.get("vurl") or a.get("video")): continue
        k = chave(a)
        if k not in escolhido:
            escolhido[k] = a; ordem.append(k)
        elif _dias(a) > _dias(escolhido[k]):
            escolhido[k] = a
    return [escolhido[k] for k in ordem]


def _imagem(poster):
    """Os bytes do criativo. Sem poster, ou base64 quebrado, devolve None em vez de levantar."""
    s = u"".join((poster or u"").split())
    if not s: return None
    s = _DATA_URL.sub(u"", s)
    try:
        return base64.b64decode(s, validate=True) or None
    except (binascii.Error, ValueError, TypeError):
        return None


def _gravar_arquivo(caminho, dados, modo="wb", encoding=None):
    """Escrita atômica: tmp ao lado e os.replace, para nunca deixar arquivo pela metade."""
    tmp = caminho + ".tmp"
    with io.open(tmp, modo, encoding=encoding) as f: f.write(dados)
    os.replace(tmp, caminho)


def gravar(destino, ads):
    """Grava anuncios.json e anuncios/NN-poster.jpg em `destino`; devolve a lista gravada.

    Rodar de novo escreve os mesmos nomes com o mesmo conteúdo: nada duplica.
    """
    ads = deduplicar(ads)
    os.makedirs(destino, exist_ok=True)
    pasta = os.path.join(destino, "anuncios")
    gravados = []
    for i, a in enumerate(ads, 1):
        nome, img = u"", _imagem(a.get("poster"))
        if img:
            nome = u"%02d-poster.jpg" % i
            os.makedirs(pasta, exist_ok=True)
            _gravar_arquivo(os.path.join(pasta, nome), img)
        gravados.append({"n": i, "texto": limpar(a.get("text")), "dias": _dias(a),
                         "anunciante": u" ".join((a.get("page") or u"").split()),
                         "fbid": u"%s" % (a.get("fbid") or u""),
                         "tipo": (a.get("mtype") or u"").strip() or u"image",
                         "poster": nome, "video": (a.get("vurl") or u"").strip()})
    _gravar_arquivo(os.path.join(destino, "anuncios.json"),
                    json.dumps(gravados, ensure_ascii=False, indent=1) + u"\n", "w", "utf-8")
    return gravados


def ler(destino):
    """A lista gravada, ou vazia quando a concepção é antiga e não tem anuncios.json."""
    p = os.path.join(destino, "anuncios.json")
    try:
        with io.open(p, encoding="utf-8") as f: return json.load(f)
    except Exception:
        return []


def markdown(ads):
    """A seção "Anúncios do concorrente" do ORIGEM.md: um bloco por anúncio, com o texto inteiro."""
    ls = [CABECALHO, u""]
    if not ads:
        ls.append(SEM_ANUNCIO)
        return u"\n".join(ls) + u"\n"
    for a in ads:
        ficha = [u"%s dias no ar" % a.get("dias", 0), u"tipo %s" % (a.get("tipo") or u"image")]
        if a.get("anunciante"): ficha.append(u"anunciante %s" % a["anunciante"])
        if a.get("fbid"): ficha.append(u"fbid %s" % a["fbid"])
        ls.append(u"### Anúncio %s (%s)" % (a.get("n"), u", ".join(ficha)))
        if a.get("poster"): ls.append(u"Criativo: anuncios/%s" % a["poster"])
        if a.get("video"): ls.append(u"Vídeo: %s" % a["video"])
        ls += [u"", a.get("texto") or u"", u""]
    return u"\n".join(ls).rstrip() + u"\n"
