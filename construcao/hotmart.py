# -*- coding: utf-8 -*-
"""A conta da Hotmart lida pela API: produtos, ofertas e o link de checkout de cada uma.

Serve para montar o `descoberta.json` que a área de membros precisa, sem o operador copiar id e link
do painel da Hotmart a mão. Medido em 23/09/2026, com as credenciais da conta:

    POST api-sec-vlc.hotmart.com/security/oauth/token   client_credentials + header Basic -> access_token (48 h)
    GET  developers.hotmart.com/products/api/v1/products                 -> id, ucode, name, status, format
    GET  developers.hotmart.com/products/api/v1/products/<UCODE>/offers  -> code, price, direct_offer_link_for_creator

O endpoint de ofertas usa o **ucode**, não o id numérico: com o id ele devolve 500.
O `externalId` do descoberta é `<id do produto>:<code da oferta>`, que é o que o MemberFy usa para
separar duas ofertas do mesmo produto (o básico e o completo).

Credenciais em agentes.env (HOTMART_CLIENT_ID, HOTMART_CLIENT_SECRET, HOTMART_BASIC); nada é gravado
em disco e nenhum segredo entra em log ou em mensagem de erro.
"""
import json, os, re, sys, time, unicodedata, urllib.parse, urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor import config

AUTH = "https://api-sec-vlc.hotmart.com/security/oauth/token"
API = "https://developers.hotmart.com/products/api/v1"
_TOKEN = {"valor": "", "ate": 0.0}


class HotmartErro(Exception):
    """Falha de comunicação com a Hotmart, sem nunca carregar credencial na mensagem."""


def _http(url, dados=None, cabecalhos=None, timeout=30):
    req = urllib.request.Request(url, data=dados, headers=cabecalhos or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.loads(r.read().decode("utf-8"))
    except urllib.error.HTTPError as ex:
        corpo = u""
        try: corpo = ex.read().decode("utf-8", "replace")[:200]
        except Exception: pass
        raise HotmartErro(u"HTTP %s em %s: %s" % (ex.code, url.split("?")[0], corpo))
    except Exception as ex:
        raise HotmartErro(u"%s em %s" % (type(ex).__name__, url.split("?")[0]))


def credenciais():
    """(client_id, client_secret, basic) do ambiente; erro claro quando falta alguma."""
    cid = os.environ.get("HOTMART_CLIENT_ID") or ""
    sec = os.environ.get("HOTMART_CLIENT_SECRET") or ""
    bas = os.environ.get("HOTMART_BASIC") or ""
    faltando = [k for k, v in (("HOTMART_CLIENT_ID", cid), ("HOTMART_CLIENT_SECRET", sec), ("HOTMART_BASIC", bas)) if not v]
    if faltando: raise HotmartErro(u"falta no agentes.env: " + u", ".join(faltando))
    return cid, sec, bas


def token(http=None, agora=None):
    """O access_token, reaproveitado enquanto vale (a Hotmart dá 48 h)."""
    agora = agora or time.time()
    if _TOKEN["valor"] and _TOKEN["ate"] > agora + 60: return _TOKEN["valor"]
    cid, sec, bas = credenciais()
    url = AUTH + "?" + urllib.parse.urlencode({"grant_type": "client_credentials", "client_id": cid, "client_secret": sec})
    cab = {"Authorization": bas if bas.lower().startswith("basic") else "Basic " + bas, "Content-Type": "application/json"}
    d = (http or _http)(url, b"", cab)
    if not d.get("access_token"): raise HotmartErro(u"a Hotmart não devolveu access_token")
    _TOKEN["valor"], _TOKEN["ate"] = d["access_token"], agora + float(d.get("expires_in") or 3600)
    return _TOKEN["valor"]


def _get(rota, http=None):
    return (http or _http)(API + rota, None, {"Authorization": "Bearer " + token(http)})


def produtos(http=None):
    """Os produtos da conta: id, ucode, name, status."""
    return (_get("/products", http) or {}).get("items") or []


def ofertas(ucode, http=None):
    """As ofertas de um produto. O endpoint quer o ucode; com o id numérico devolve 500."""
    return (_get("/products/%s/offers" % ucode, http) or {}).get("items") or []


# ---------- casar o que está na Hotmart com o que a oferta publicou ----------
def _chave(txt):
    """Nome sem acento, sem pontuação e sem as marcas de versão, para comparar por palavra."""
    t = unicodedata.normalize("NFKD", (txt or u"")).encode("ascii", "ignore").decode("ascii").lower()
    t = re.sub(r"\[[^\]]*\]", u" ", t)                      # [COMPLETO], [BÁSICO]
    return u" ".join(re.sub(r"[^a-z0-9 ]+", u" ", t).split())


def _parecido(a, b):
    """Quanto dois nomes se parecem, de 0 a 1, pelas palavras que têm em comum."""
    pa, pb = set(_chave(a).split()), set(_chave(b).split())
    pa, pb = set(x for x in pa if len(x) > 2), set(x for x in pb if len(x) > 2)
    if not pa or not pb: return 0.0
    return len(pa & pb) / float(min(len(pa), len(pb)))


def achar_produto(titulo, itens, minimo=0.55):
    """O produto da Hotmart que mais se parece com o título da oferta, ou None."""
    melhor, nota = None, 0.0
    for p in itens or ():
        n = _parecido(titulo, p.get("name"))
        if n > nota: melhor, nota = p, n
    return melhor if nota >= minimo else None


def _centavos(preco):
    try: return int(round(float((preco or {}).get("value") or 0) * 100))
    except (TypeError, ValueError): return 0


def _link(o):
    return o.get("direct_offer_link_for_creator") or (u"https://pay.hotmart.com?off=%s" % o["code"] if o.get("code") else u"")


def descoberta(titulo, nomes, http=None, bumps=(), produto_id=None):
    """Monta os itens do descoberta.json para os produtos que a oferta publicou.

    REGRA DA CASA: plano básico e plano completo entregam o mesmo material, então o produto principal é
    UM só e TODAS as ofertas dele apontam para ele (`externalIds`). Um nome de bump casa com a oferta
    de mesmo nome, quando ela existir na conta.
    Devolve (itens, avisos) e nunca levanta por não achar: o que não casar vira aviso para o operador.

    Com `produto_id`, o produto é escolhido pelo id e o nome não decide nada. O casamento por nome
    aproximado erra calado e o erro custa caro: uma vez a oferta em espanhol casou
    com "36 Diagnósticos de Consolas PlayStation", e as versões em inglês e francês carregam o nome em
    espanhol no docs/02-oferta.md, então casariam com o mesmo produto errado. Um mapping errado passa
    no verify e só aparece quando o comprador não recebe o acesso.
    """
    avisos = []
    todos = produtos(http)
    if produto_id is not None:
        p = next((x for x in todos if u"%s" % x.get("id") == u"%s" % produto_id), None)
        if not p: return [], [u"nenhum produto com id %s na conta da Hotmart" % produto_id]
    else:
        p = achar_produto(titulo, todos)
        if not p: return [], [u"nenhum produto da Hotmart se parece com \"%s\"; confira o nome no painel dela" % titulo]
    ofs = ofertas(p.get("ucode"), http)
    if not ofs: return [], [u"o produto \"%s\" não tem oferta na Hotmart" % (p.get("name") or u"?")]
    ordenadas = sorted(ofs, key=lambda o: (not o.get("is_main_offer"), _centavos(o.get("price"))))
    nomes = list(nomes or ())
    if not nomes: return [], [u"a oferta não tem produto montado na pasta de membros"]
    principal, extras = ordenadas[0], ordenadas[1:]
    item = {"name": nomes[0], "externalId": u"%s:%s" % (p.get("id"), principal.get("code")),
            "checkoutUrl": _link(principal), "priceCents": _centavos(principal.get("price"))}
    if extras:
        item["externalIds"] = [u"%s:%s" % (p.get("id"), o.get("code")) for o in extras]
    itens = [item]
    for nome in nomes[1:]:
        o = achar_produto(nome, ordenadas, minimo=0.6)      # bump: casa pelo nome da oferta
        if not o:
            avisos.append(u"\"%s\" não casou com nenhuma oferta da conta; entre com ele à mão" % nome)
            continue
        itens.append({"name": nome, "externalId": u"%s:%s" % (p.get("id"), o.get("code")),
                      "checkoutUrl": _link(o), "priceCents": _centavos(o.get("price"))})
    if extras:
        avisos.append(u"as %d ofertas do produto vão para o mesmo item (os dois planos entregam o mesmo material)" % len(ordenadas))
    return itens, avisos


def json_descoberta(titulo, nomes, http=None, produto_id=None):
    """O texto pronto para o campo da descoberta, no formato que a skill espera."""
    itens, avisos = descoberta(titulo, nomes, http, produto_id=produto_id)
    return json.dumps({"provider": "hotmart", "candidates": itens}, ensure_ascii=False, indent=1), avisos
