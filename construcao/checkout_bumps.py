# -*- coding: utf-8 -*-
"""Os order bumps do concorrente como FATO, lidos por código dos checkouts que o passo bumps-checkout salvou.

    python3 checkout_bumps.py <oferta_dir>        grava 00-origem/checkout/_bumps.json e imprime o resumo

Por que existe: quantos bumps o concorrente tem, quais estão ativos e quais se repetem entre o checkout do
básico e o do completo ficava por conta do LLM lendo HTML cru, e o painel contava cabeçalho de markdown. Aqui
a contagem vira um fato gravado por código; o docs/05-bumps.md continua sendo o texto modelado pelo agente,
mas cada bump dele aponta para um item daqui (a "chave"), e o painel conta o concorrente por este arquivo.

Uma regra por plataforma, com os campos medidos nos checkouts salvos em 23 e 24/09/2026:
    wiapy    <script id="__NUXT_DATA__"> (devalue): data.*.orderbump[] com id, title, description, amount e
             orderbump_price em centavos (o segundo é o "preço de") e thumb. A Wiapy não dá status por bump:
             o que está listado conta como ativo (status "listado"). O combo orderbump_all ("Leve todos com
             50% de desconto") e o upsell vão para "fora", nunca para os bumps.
    hotmart  o mesmo __NUXT_DATA__: data.*.data.products[] com loadedAs "ORDER_BUMP_ITEM"; o produto
             principal é o "DEFAULT" e qualquer outro loadedAs (sugerido, relacionado) vai para "fora".
             Só há uma amostra, e com bump: lista sem nenhum ORDER_BUMP_ITEM fica com confianca
             "heuristica" (o agente confere o HTML), nunca vira "sem bump" por código.
    cakto    self.__next_f.push (RSC do Next): o objeto com product.bumps[]. A chave é offer.id, que se
             mantém entre checkouts; o bump.id muda de um checkout para outro (bump001 num, bump004 no
             outro), então contar por ele dobraria. Só offer.status "active" conta; o resto vai para
             "inativos".
    outras   (kiwify, cartpanda, processamentoseguro, kirvano, wiven: sem amostra salva) busca genérica
             pelas chaves order_bumps, orderBumps e bumps, com confianca "heuristica". O item com status
             inativo (inactive, disabled, paused...) ou com enabled/active false vai para "inativos", como
             na Cakto. Sem achar nada, o checkout fica com extrator None. A busca genérica nunca conclui
             "sem bump", e a conferência trata o que ela achou como aviso, não como fato.

Os bumps de todos os checkouts lidos são juntados pela chave "plataforma:id" (sem id: nome normalizado e
preço); o plano de cada checkout sai do preço do produto principal (o menor é "basico", o maior "completo",
um só é "unico"). Estados: sem_pagina | sem_checkout | inacessivel | sem_extrator | parcial | sem_bump | ok |
erro_extrator. "sem_bump" só quando TODOS os checkouts foram lidos por extrator e a lista veio vazia.

Só entram campos de uma lista branca: o JSON do checkout traz e-mail, id e afiliação do vendedor e pixel de
anúncio, e nada disso é copiado.

O FATO INFORMADO PELO OPERADOR (29/09/2026): a Kirvano responde 403 com o desafio do Cloudflare, e o código não passa
por proteção contra robô. O operador olha o checkout no navegador dele e digita o que viu (manutencao/bumps_do_operador.py),
que fica em 00-origem/checkout/_bumps_operador.json. Existindo esse arquivo, ele VALE sobre o que o código leu: o
_bumps.json sai com "fonte": "operador", cada bump com "confianca": "operador" e a chave "operador:<nome>", estado
"ok" (com os bumps) ou "sem_bump" (motivo "conferido pelo operador no checkout"), e o que o código leu fica em "codigo"
para conferência. O bumps-checkout rodar de novo (refazer-bumps, levar-idioma) relê e mantém o do operador.
"""
import io, json, os, re, sys, time, unicodedata, urllib.parse

VERSAO = 1
PASTA = os.path.join("00-origem", "checkout")
ARQUIVO = "_bumps.json"
OPERADOR = "_bumps_operador.json"       # o que o operador informou do checkout dele (manutencao/bumps_do_operador.py)
MOTIVO_OPERADOR = u"informados pelo operador a partir do checkout dele"
MOTIVO_OPERADOR_SEM_BUMP = u"conferido pelo operador no checkout"
PULAR = ("sem_bump", "inacessivel", "sem_checkout", "sem_pagina")      # estados em que a fase de bumps é pulada
LER_HTML = ("sem_extrator", "parcial", "erro_extrator")                 # estados em que o agente lê o HTML que sobrou

# domínio do checkout -> plataforma (o mesmo conjunto do checkout_concorrente.PLATAFORMAS)
DOMINIOS = ((u"pay.wiapy.com", u"wiapy"), (u"pay.hotmart.com", u"hotmart"), (u"pay.cakto.com.br", u"cakto"),
            (u"pay.kiwify.com.br", u"kiwify"), (u"mycartpanda.com", u"cartpanda"),
            (u"checkout.processamentoseguro.shop", u"processamentoseguro"), (u"pay.kirvano.com", u"kirvano"),
            (u"checkout.wiven.com.br", u"wiven"))

_RX_NUXT = re.compile(r"<script[^>]*\bid=[\"']__NUXT_DATA__[\"'][^>]*>(.*?)</script>", re.S | re.I)
_RX_NEXTF = re.compile(r"self\.__next_f\.push\((\[.*?\])\)\s*</script>", re.S)
_RX_JSON_TAG = re.compile(r"<script[^>]*type=[\"']application/json[\"'][^>]*>(.*?)</script>", re.S | re.I)
_RX_RSC = re.compile(r"^[0-9a-zA-Z]+:(.*)$")
_CHAVES_GENERICAS = ("order_bumps", "orderBumps", "orderbumps", "bumps")
# busca genérica: o que marca um item de bump como desligado (status em texto, ou um booleano falso)
_STATUS_INATIVO = ("inactive", "inativo", "inativa", "disabled", "desativado", "desativada", "desabilitado",
                   "paused", "pausado", "pausada", "draft", "rascunho", "archived", "arquivado", "deleted",
                   "excluido", "removido", "off", "hidden", "oculto")
_BOOL_ATIVO = ("enabled", "active", "is_active", "isActive", "isEnabled", "ativo", "habilitado", "visible", "visivel")


# ---------- utilidades ----------
def plataforma(texto):
    """'01-pay.cakto.com.br.html' ou 'https://pay.cakto.com.br/x' -> 'cakto'; desconhecida -> ''."""
    s = (texto or u"").lower()
    host = urllib.parse.urlparse(s).netloc if u"://" in s else s
    for dominio, nome in DOMINIOS:
        if dominio in host: return nome
    return u""


def _norm(s):
    s = unicodedata.normalize("NFKD", s or u"").encode("ascii", "ignore").decode("ascii").lower()
    return re.sub(r"[^a-z0-9]+", u" ", s).strip()


def _num(v):
    try: return round(float(v), 2)
    except (TypeError, ValueError): return None


def _centavos(v):
    n = _num(v)
    return None if n is None else round(n / 100.0, 2)


def _texto(v, limite=600):
    if not isinstance(v, str): return u""
    return re.sub(r"\s+", u" ", v).strip()[:limite]


def _url(v):
    return v if isinstance(v, str) and v.startswith(("http://", "https://")) else None


def _andar(o, prof=0):
    """Todos os dicts dentro de o (profundidade limitada: JSON de checkout não passa de 30 níveis)."""
    if prof > 40: return
    if isinstance(o, dict):
        yield o
        for v in o.values():
            for x in _andar(v, prof + 1): yield x
    elif isinstance(o, list):
        for v in o:
            for x in _andar(v, prof + 1): yield x


# ---------- os formatos embutidos ----------
def hidratar(arr):
    """O __NUXT_DATA__ (formato devalue: um array plano em que objetos e listas guardam índices) de volta a
    objetos. Os marcadores do Vue (Reactive, ShallowReactive, Ref, ShallowRef) viram o valor de dentro."""
    if not isinstance(arr, list) or not arr: return None
    memo = {}

    def h(i):
        if not isinstance(i, int) or isinstance(i, bool): return i
        if i < 0 or i >= len(arr): return None             # -1 undefined, -2 buraco, -3 NaN, -4/-5 infinito
        if i in memo: return memo[i]
        v = arr[i]
        if isinstance(v, list):
            if v and isinstance(v[0], str):                 # tipo especial: ["ShallowReactive", 3], ["Date", "..."]
                tipo = v[0]
                if tipo in ("Reactive", "ShallowReactive", "Ref", "ShallowRef") and len(v) > 1: r = h(v[1])
                elif tipo == "Set": r = [h(x) for x in v[1:]]
                elif tipo in ("Map", "null"):
                    r = {}
                    for k in range(1, len(v) - 1, 2): r[str(h(v[k]))] = h(v[k + 1])
                elif tipo == "Date": r = v[1] if len(v) > 1 else None
                else: r = None
                memo[i] = r
                return r
            out = []; memo[i] = out
            out.extend(h(x) for x in v)
            return out
        if isinstance(v, dict):
            out = {}; memo[i] = out
            for k, x in v.items(): out[k] = h(x)
            return out
        memo[i] = v
        return v

    return h(0)


def _nuxt(html):
    m = _RX_NUXT.search(html or u"")
    if not m: return None
    try: return hidratar(json.loads(m.group(1)))
    except ValueError: return None


def _rsc(html):
    """Os valores JSON do payload RSC do Next (self.__next_f.push), linha a linha."""
    partes = []
    for m in _RX_NEXTF.finditer(html or u""):
        try: a = json.loads(m.group(1))
        except ValueError: continue
        if len(a) > 1 and isinstance(a[1], str): partes.append(a[1])
    for ln in u"".join(partes).split(u"\n"):
        m = _RX_RSC.match(ln)
        if not m or not m.group(1)[:1] in (u"[", u"{"): continue
        try: yield json.loads(m.group(1))
        except ValueError: continue


def _vazio(extrator=None):
    return {"extrator": extrator, "lido": False, "confianca": None, "principal": None,
            "bumps": [], "inativos": [], "fora": []}


def _bump(plat, id_, nome, **kw):
    b = {"chave": u"%s:%s" % (plat, id_) if id_ not in (None, u"") else u"", "id": u"" if id_ is None else str(id_),
         "nome": _texto(nome, 200), "descricao": _texto(kw.get("descricao")), "preco": _num(kw.get("preco")),
         "preco_de": _num(kw.get("preco_de")), "moeda": kw.get("moeda") or None, "status": kw.get("status") or u"",
         "ativo": bool(kw.get("ativo", True)), "capa": _url(kw.get("capa"))}
    for k in ("nome_oferta", "oferta"):
        if kw.get(k): b[k] = _texto(kw[k], 200)
    return b


# ---------- uma regra por plataforma ----------
def _wiapy(html):
    d = _nuxt(html)
    r = _vazio("wiapy")
    if not isinstance(d, dict): return r
    for p in _andar(d.get("data")):
        if not isinstance(p.get("orderbump"), list): continue
        r["lido"], r["confianca"] = True, "extrator"
        r["principal"] = {"nome": _texto(p.get("title"), 200), "preco": _centavos(p.get("amount")), "moeda": "BRL"}
        for b in p["orderbump"]:
            if not isinstance(b, dict): continue
            preco, de = _centavos(b.get("amount")), _centavos(b.get("orderbump_price"))
            r["bumps"].append(_bump("wiapy", b.get("id"), b.get("title"), descricao=b.get("description"), preco=preco,
                                    preco_de=de if de and preco is not None and de > preco else None, moeda="BRL",
                                    status="listado", capa=b.get("thumb")))
        if p.get("orderbump_all_enabled"):
            r["fora"].append({"tipo": "combo", "nome": _texto(p.get("orderbump_all_title"), 200),
                              "desconto": _num(p.get("orderbump_all_discount"))})
        if _texto(p.get("upsell_url")):
            r["fora"].append({"tipo": "upsell", "nome": _texto(p.get("upsell_url"), 200)})
        for u in (p.get("upsell") if isinstance(p.get("upsell"), list) else []):
            if isinstance(u, dict): r["fora"].append({"tipo": "upsell", "nome": _texto(u.get("title") or u.get("name"), 200)})
        break
    return r


def _hotmart(html):
    d = _nuxt(html)
    r = _vazio("hotmart")
    if not isinstance(d, dict): return r
    def listas(raiz):
        return [x["products"] for x in _andar(raiz) if isinstance(x.get("products"), list)
                and any(isinstance(p, dict) and "loadedAs" in p for p in x["products"])]
    achadas = listas(d.get("data")) or listas(d.get("pinia"))   # o mesmo array também vive na store pinia.load
    vistos = set()
    for lista in achadas[:1]:
        r["lido"], r["confianca"] = True, "extrator"
        for p in lista:
            if not isinstance(p, dict) or p.get("id") in vistos: continue
            vistos.add(p.get("id"))
            ex = next((x for x in (p.get("exchange") or []) if isinstance(x, dict)), {})
            preco, moeda = _num(ex.get("baseValue")), ex.get("baseCurrency")
            tipo = p.get("loadedAs") or u""
            if tipo == "DEFAULT":
                r["principal"] = {"nome": _texto(p.get("name"), 200), "preco": preco, "moeda": moeda}
            elif tipo == "ORDER_BUMP_ITEM":
                pct = (p.get("discount") or {}).get("percentage") if isinstance(p.get("discount"), dict) else None
                de = _num(preco / (1 - pct / 100.0)) if preco and isinstance(pct, (int, float)) and 0 < pct < 100 else None
                oferta = (p.get("offer") or {}).get("key") if isinstance(p.get("offer"), dict) else None
                r["bumps"].append(_bump("hotmart", p.get("id"), p.get("name"), descricao=p.get("description"), preco=preco,
                                        preco_de=de, moeda=moeda, status=tipo, capa=p.get("coverPhoto"), oferta=oferta))
            else:
                r["fora"].append({"tipo": tipo.lower() or "outro", "nome": _texto(p.get("name"), 200)})
    if r["lido"] and not r["bumps"]:
        # a lista sem ORDER_BUMP_ITEM só prova que o SSR não trouxe bump; a única amostra medida tinha bump, então
        # "ele não tem order bump" (que pula a fase) não sai daqui: o agente confere o HTML
        r["confianca"] = "heuristica"
        r["aviso"] = u"lista de produtos sem ORDER_BUMP_ITEM: sem bump não é concluído por código na Hotmart"
    return r


def _cakto(html):
    r = _vazio("cakto")
    for v in _rsc(html):
        for o in _andar(v):
            prod = o.get("product")
            if not (isinstance(prod, dict) and isinstance(prod.get("bumps"), list)): continue
            r["lido"], r["confianca"] = True, "extrator"
            r["principal"] = {"nome": _texto(o.get("name") or prod.get("name"), 200), "preco": _num(o.get("price")),
                              "moeda": o.get("currency") or prod.get("currency")}
            for b in prod["bumps"]:
                if not isinstance(b, dict): continue
                of = b.get("offer") if isinstance(b.get("offer"), dict) else {}
                status = of.get("status") or u""
                item = _bump("cakto", of.get("id") or b.get("id"), b.get("title") or of.get("name"),
                             descricao=b.get("description"), preco=of.get("price"), moeda=of.get("currency"),
                             status=status, ativo=(status == "active"), capa=b.get("image") or of.get("image"),
                             nome_oferta=of.get("name") if of.get("name") != b.get("title") else None)
                (r["bumps"] if item["ativo"] else r["inativos"]).append(item)
            if prod.get("upsell"):
                r["fora"].append({"tipo": "upsell", "nome": _texto(prod.get("upsellPage") or o.get("upsellPage"), 200)})
            return r
    return r


def _status_generico(b):
    """(ativo, status) de um item achado pela busca genérica: status de desligado em texto (inactive, paused...)
    ou um booleano falso (enabled: false, active: 0) tiram o item dos bumps."""
    st = b.get("status")
    if isinstance(st, str) and st.strip().lower() in _STATUS_INATIVO:
        return False, _texto(st, 40)
    if st is False or (isinstance(st, (int, float)) and not isinstance(st, bool) and st == 0):
        return False, u"status=%s" % st
    for k in _BOOL_ATIVO:
        v = b.get(k)
        if v is False or (isinstance(v, (int, float)) and not isinstance(v, bool) and v == 0) or (
                isinstance(v, str) and v.strip().lower() in (u"false", u"0", u"no", u"nao", u"não")):
            return False, u"%s=%s" % (k, u"false" if v is False else v)
    return True, (_texto(st, 40) if isinstance(st, str) else u"") or u"heuristica"


def _generico(html, plat):
    """Sem amostra da plataforma: procura uma lista de bumps em qualquer JSON embutido. Nunca conclui 'sem bump';
    o item desligado (status ou booleano) vai para "inativos", como na Cakto."""
    r = _vazio(None)
    fontes = []
    d = _nuxt(html)
    if d is not None: fontes.append(d)
    for m in _RX_JSON_TAG.finditer(html or u""):
        try: fontes.append(json.loads(m.group(1)))
        except ValueError: continue
    fontes.extend(_rsc(html))
    for fonte in fontes:
        for o in _andar(fonte):
            for k in _CHAVES_GENERICAS:
                lista = o.get(k)
                if not (isinstance(lista, list) and lista and all(isinstance(x, dict) for x in lista)): continue
                for b in lista:
                    nome = next((b.get(c) for c in ("title", "name", "nome", "titulo", "product_name") if isinstance(b.get(c), str)), u"")
                    preco = next((b.get(c) for c in ("price", "valor", "preco", "amount", "value") if isinstance(b.get(c), (int, float))), None)
                    if not nome: continue
                    ativo, status = _status_generico(b)
                    item = _bump(plat or "generico", b.get("id"), nome, descricao=b.get("description"), preco=preco,
                                 status=status, ativo=ativo)
                    (r["bumps"] if ativo else r["inativos"]).append(item)
                if r["bumps"] or r["inativos"]:
                    r.update(extrator="generico", lido=True, confianca="heuristica")
                    return r
    return r


EXTRATORES = {"wiapy": _wiapy, "hotmart": _hotmart, "cakto": _cakto}


def extrair(html, arquivo):
    """O que o checkout salvo em `arquivo` (NN-<dominio>.html) diz dos bumps. Nunca levanta por formato:
    página que não casa com a regra da plataforma cai na busca genérica, e sem nada fica com extrator None."""
    plat = plataforma(arquivo)
    r = EXTRATORES[plat](html) if plat in EXTRATORES else _vazio(None)
    if not r["lido"]:
        r = _generico(html, plat)
    r["plataforma"] = plat or None
    return r


# ---------- a pasta inteira ----------
def _lista(pasta):
    """As linhas do _lista.txt: [{"url", "arquivo" ou None, "motivo"}], mais a frase quando não houve link."""
    p = os.path.join(pasta, "_lista.txt")
    try:
        with io.open(p, encoding="utf-8", errors="replace") as f: linhas = f.read().splitlines()
    except (IOError, OSError):
        return None, u""
    itens, frase = [], u""
    for ln in linhas:
        s = ln.strip()
        if not s: continue
        if s.startswith(u"("): frase = s.strip(u"()"); continue
        partes = s.split(u"\t")
        if len(partes) < 3: continue
        url, arq = partes[1], partes[2]
        if arq.startswith(u"(n"):                            # "(não veio)"
            itens.append({"url": url, "arquivo": None, "motivo": partes[3] if len(partes) > 3 else u"não veio"})
        else:
            itens.append({"url": url, "arquivo": arq, "motivo": u""})
    return itens, frase


def _chave_sem_id(plat, b):
    """Bump sem id na plataforma (só a busca genérica): o nome normalizado e o preço fazem as vezes da chave."""
    return u"%s:%s|%s" % (plat or u"x", _norm(b["nome"]), b["preco"])


def _resumo_falhas(falhas):
    """[(url, motivo)] -> 'HTTP 403 (Forbidden) em 4 links pay.kirvano.com'."""
    grupos = {}
    for url, motivo in falhas:
        k = (motivo, urllib.parse.urlparse(url).netloc or url)
        grupos[k] = grupos.get(k, 0) + 1
    return u"; ".join(u"%s em %d link%s %s" % (m, n, u"" if n == 1 else u"s", host) for (m, host), n in sorted(grupos.items()))


def consolidar(oferta_dir):
    """O fato da pasta 00-origem/checkout/ desta oferta, ou None quando o checkout nunca foi visitado. Com o
    _bumps_operador.json na pasta, vale o que o operador informou (com o que o código leu em "codigo")."""
    pasta = os.path.join(oferta_dir, PASTA)
    if not os.path.isdir(pasta): return None
    op = ler_operador(oferta_dir)
    if op is None:
        return _pelo_codigo(pasta)
    try:
        codigo = _pelo_codigo(pasta)
    except Exception as ex:                              # extrator quebrado não apaga o que o operador informou
        codigo = {"estado": u"erro_extrator", "motivo": u"%s: %s" % (type(ex).__name__, ex), "total": 0, "checkouts": []}
    return com_operador(op, codigo)


# ---------- o que o operador informou ----------
def ler_operador(oferta_dir):
    """O _bumps_operador.json desta oferta ({"bumps": [...], "sem_bump", "informado_em", "obs"}), ou None."""
    try:
        with io.open(os.path.join(oferta_dir or u"", PASTA, OPERADOR), encoding="utf-8") as f: d = json.load(f)
    except (IOError, OSError, ValueError):
        return None
    return d if isinstance(d, dict) and isinstance(d.get("bumps"), list) else None


def _do_operador(item, n):
    """Um bump informado pelo operador, no mesmo formato dos que o código lê, com a chave 'operador:<nome>' (o nome
    normalizado: digitar de novo na mesma ordem ou em outra dá a mesma chave) e a chamada da caixa de seleção."""
    nome = _texto(item.get("nome"), 200)
    ident = _norm(nome).replace(u" ", u"-")[:60].strip(u"-") or str(n)
    b = _bump(u"operador", ident, nome, preco=item.get("preco"), preco_de=item.get("preco_de"),
              moeda=item.get("moeda"), status=u"operador")
    b["descricao"] = _texto(item.get("descricao"), 2000)          # a copy da caixa dele inteira (dois parágrafos cabem)
    if _texto(item.get("chamada")): b["chamada"] = _texto(item.get("chamada"), 200)
    b.update(confianca=u"operador", checkouts=[], planos=[], n=n)
    return b


def com_operador(op, codigo=None):
    """O fato quando o operador informou os bumps dele: estado "ok" com os bumps, ou "sem_bump" com o motivo
    'conferido pelo operador no checkout'. Os checkouts que o código viu (o link, o 403) continuam listados, e o
    que o código concluiu fica em "codigo"; contagem diferente da do código vira aviso, e o operador vale."""
    codigo = codigo or {}
    itens = [x for x in op.get("bumps") or [] if isinstance(x, dict) and _texto(x.get("nome"))]
    bumps = [_do_operador(x, n) for n, x in enumerate(itens, 1)]
    fato = {"versao": VERSAO, "gerado_em": time.strftime("%Y-%m-%d %H:%M:%S"), "estado": u"ok" if bumps else u"sem_bump",
            "motivo": MOTIVO_OPERADOR if bumps else MOTIVO_OPERADOR_SEM_BUMP, "total": len(bumps),
            "checkouts": list(codigo.get("checkouts") or []), "bumps": bumps, "inativos": [], "fora": [], "avisos": [],
            "fonte": u"operador",
            "operador": {"informado_em": _texto(op.get("informado_em"), 40), "obs": _texto(op.get("obs"))},
            "codigo": {"estado": codigo.get("estado") or u"", "motivo": codigo.get("motivo") or u"", "total": codigo.get("total", 0)}}
    if codigo.get("estado") in (u"ok", u"parcial") and codigo.get("total", 0) != len(bumps):
        fato["avisos"].append(u"o código leu %d bump(s) no checkout salvo e você informou %d: vale o que você informou"
                              % (codigo.get("total", 0), len(bumps)))
    return fato


def do_operador(fato):
    """O fato veio do que o operador informou (e não da leitura por código)?"""
    return (fato or {}).get("fonte") == u"operador"


def _pelo_codigo(pasta):
    """O fato lido por código dos checkouts salvos na pasta 00-origem/checkout/."""
    itens, frase = _lista(pasta)
    if itens is None:                                    # pasta sem _lista.txt: vale o que estiver gravado
        itens = [{"url": u"", "arquivo": f, "motivo": u""} for f in sorted(os.listdir(pasta)) if f.endswith(".html")]
    fato = {"versao": VERSAO, "gerado_em": time.strftime("%Y-%m-%d %H:%M:%S"), "estado": u"", "motivo": u"", "total": 0,
            "checkouts": [], "bumps": [], "inativos": [], "fora": [], "avisos": []}
    if not itens:
        baixo = frase.lower()
        fato["estado"] = u"sem_pagina" if u"sem pagina.html" in baixo else u"sem_checkout"   # frases do checkout_concorrente.main
        fato["motivo"] = frase or u"nenhum checkout na pasta"
        return fato
    falhas, lidos, sem_leitura = [], [], []
    for it in itens:
        c = {"arquivo": it["arquivo"], "url": it["url"], "plataforma": plataforma(it["arquivo"] or it["url"]) or None,
             "plano": None, "principal": None, "extrator": None, "confianca": None, "bumps_brutos": 0, "inativos_brutos": 0}
        fato["checkouts"].append(c)
        if not it["arquivo"]:
            c["motivo"] = it["motivo"]; falhas.append((it["url"], it["motivo"])); continue
        try:
            with io.open(os.path.join(pasta, it["arquivo"]), encoding="utf-8", errors="replace") as f: html = f.read()
        except (IOError, OSError) as ex:
            c["motivo"] = u"arquivo não abriu: %s" % type(ex).__name__; sem_leitura.append(c); continue
        try:
            r = extrair(html, it["arquivo"])
        except Exception as ex:                          # regra de plataforma quebrada não derruba a pasta
            c["extrator"] = u"erro"; c["motivo"] = u"%s: %s" % (type(ex).__name__, ex)
            fato["avisos"].append(u"%s: erro no extrator (%s)" % (it["arquivo"], type(ex).__name__)); sem_leitura.append(c)
            continue
        c.update(principal=r["principal"], extrator=r["extrator"], confianca=r["confianca"],
                 bumps_brutos=len(r["bumps"]), inativos_brutos=len(r["inativos"]))
        if r.get("aviso"):
            c["motivo"] = r["aviso"]; fato["avisos"].append(u"%s: %s" % (it["arquivo"], r["aviso"]))
        c["_r"] = r
        (lidos if r["lido"] else sem_leitura).append(c)

    # plano de cada checkout pelo preço do produto principal
    precos = sorted(set(c["principal"]["preco"] for c in fato["checkouts"] if c.get("principal") and c["principal"].get("preco") is not None))
    for c in fato["checkouts"]:
        pr = (c.get("principal") or {}).get("preco")
        if pr is None: continue
        c["plano"] = u"unico" if len(precos) < 2 else (u"basico" if pr == precos[0] else (u"completo" if pr == precos[-1] else u"intermediario"))
    principais = set((_norm((c.get("principal") or {}).get("nome")), (c.get("principal") or {}).get("preco"))
                     for c in fato["checkouts"] if c.get("principal"))
    if len(principais) > 2:
        fato["avisos"].append(u"%d produtos principais diferentes nos checkouts: pode ser link de outro produto na página "
                              u"(popup oculto), confira antes de modelar" % len(principais))

    # junta os bumps de todos os checkouts lidos pela chave
    juntos, fora_vistos = {}, set()
    for c in fato["checkouts"]:
        r = c.pop("_r", None)
        if not r: continue
        for grupo in ("bumps", "inativos"):
            for b in r[grupo]:
                k = b["chave"] or _chave_sem_id(c["plataforma"], b)
                if k not in juntos:
                    juntos[k] = dict(b, chave=b["chave"] or k, checkouts=[], planos=[], confianca=r["confianca"])
                j = juntos[k]
                if b["ativo"] and not j["ativo"]: j.update(ativo=True, status=b["status"])
                if r["confianca"] == "extrator": j["confianca"] = "extrator"     # lido por regra em algum checkout vale
                if c["arquivo"] not in j["checkouts"]: j["checkouts"].append(c["arquivo"])
                if c.get("plano") and c["plano"] not in j["planos"]: j["planos"].append(c["plano"])
        for x in r["fora"]:
            k = (x.get("tipo"), x.get("nome"))
            if k in fora_vistos: continue
            fora_vistos.add(k); fato["fora"].append(dict(x, arquivo=c["arquivo"]))
    for j in juntos.values():
        (fato["bumps"] if j["ativo"] else fato["inativos"]).append(j)
    for n, b in enumerate(fato["bumps"], 1): b["n"] = n
    fato["total"] = len(fato["bumps"])

    # o estado
    if not lidos and not sem_leitura:
        fato["estado"], fato["motivo"] = u"inacessivel", _resumo_falhas(falhas)
    elif not lidos:
        erro = any(c.get("extrator") == u"erro" for c in sem_leitura)
        fato["estado"] = u"erro_extrator" if erro else u"sem_extrator"
        plats = sorted(set(c["plataforma"] or u"desconhecida" for c in sem_leitura))
        fato["motivo"] = (u"checkout salvo sem leitura por código (%s)" % u", ".join(plats)) + (
            u"; " + _resumo_falhas(falhas) if falhas else u"")
    elif sem_leitura or falhas or any(c.get("confianca") != "extrator" for c in lidos):
        # uma parte foi lida por extrator; o resto (sem regra, heurística ou link que não veio) fica com o agente
        certos = set(id(c) for c in lidos if c.get("confianca") == "extrator")
        def porque(c):
            if not c["arquivo"]: return c.get("motivo") or u"não veio"
            if c.get("confianca") == "heuristica": return c.get("motivo") or u"busca genérica, a conferir"
            return c.get("motivo") or u"sem extrator"
        faltam = [u"%s (%s)" % (c["arquivo"] or c["url"], porque(c)) for c in fato["checkouts"] if id(c) not in certos]
        fato["estado"] = u"parcial"
        fato["motivo"] = u"%d de %d checkout(s) sem leitura certa por código: %s" % (len(faltam), len(fato["checkouts"]), u", ".join(faltam))
    elif fato["total"] == 0:
        fato["estado"] = u"sem_bump"
        fato["motivo"] = u"nenhum order bump ativo nos %d checkout(s) lidos" % len(lidos)
    else:
        fato["estado"] = u"ok"
    return fato


def gravar(oferta_dir):
    """Grava 00-origem/checkout/_bumps.json e devolve o fato; None quando o checkout nunca foi visitado.
    Erro inesperado vira o estado erro_extrator gravado, nunca exceção para quem chamou."""
    pasta = os.path.join(oferta_dir, PASTA)
    if not os.path.isdir(pasta): return None
    try:
        fato = consolidar(oferta_dir)
    except Exception as ex:
        fato = {"versao": VERSAO, "gerado_em": time.strftime("%Y-%m-%d %H:%M:%S"), "estado": u"erro_extrator",
                "motivo": u"%s: %s" % (type(ex).__name__, ex), "total": 0, "checkouts": [], "bumps": [],
                "inativos": [], "fora": [], "avisos": []}
        op = ler_operador(oferta_dir)
        if op is not None: fato = com_operador(op, fato)             # o que o operador informou vale mesmo assim
    alvo = os.path.join(pasta, ARQUIVO)
    tmp = alvo + u".tmp"
    with io.open(tmp, "w", encoding="utf-8") as f: f.write(json.dumps(fato, ensure_ascii=False, indent=1))
    os.replace(tmp, alvo)
    return fato


def ler(oferta_dir):
    """O _bumps.json desta oferta, ou None (checkout nunca visitado, ou arquivo ilegível)."""
    try:
        with io.open(os.path.join(oferta_dir or u"", PASTA, ARQUIVO), encoding="utf-8") as f: d = json.load(f)
        return d if isinstance(d, dict) else None
    except (IOError, OSError, ValueError):
        return None


def resumo(fato):
    """Uma linha para o log do passo."""
    if not fato: return u"checkout nunca visitado: nenhum _bumps.json"
    if do_operador(fato):
        cod = fato.get("codigo") or {}
        return u"_bumps.json: estado %s, %d bump(s) ativo(s), %s (o código leu: %s%s)" % (
            fato.get("estado"), fato.get("total", 0), fato.get("motivo") or MOTIVO_OPERADOR, cod.get("estado") or u"nada",
            (u", " + cod["motivo"]) if cod.get("motivo") else u"")
    plats = sorted(set(c.get("plataforma") or u"?" for c in fato.get("checkouts", [])))
    return u"_bumps.json: estado %s, %d bump(s) ativo(s), %d inativo(s), %d checkout(s) (%s)%s" % (
        fato.get("estado"), fato.get("total", 0), len(fato.get("inativos", [])), len(fato.get("checkouts", [])),
        u", ".join(plats), (u": " + fato["motivo"]) if fato.get("motivo") else u"")


if __name__ == "__main__":
    print(resumo(gravar(sys.argv[1])))
