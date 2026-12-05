# -*- coding: utf-8 -*-
"""Inventario e status de uma oferta a caminho do Brasil.

    python inventariar.py "<pasta da pagina de origem>" "<Oferta>" [--origem EN|ES|FR] [--br "<pasta BR>"] [--ids id1,id2]
        cria Downloads\\BR - <Oferta>\\MANIFESTO.json com: a pagina, as imagens da pagina classificadas
        (principal, bonus, completo, bump, carrossel, depoimento, outro), os entregaveis do catalogo.json
        desta skill que pertencem a oferta, o idioma de origem, o ticket e a moeda e as etapas com status.
    python inventariar.py status "<Oferta>"
        recalcula o status de cada etapa olhando o disco e imprime o que falta.

Classificacao das imagens: pelo nome do arquivo. O que cair em "outro" precisa ser classificado a mao no
MANIFESTO (ou ignorado com "tipo": "sem-texto") antes da fase de mockups.
"""
import io, json, os, re, sys, hashlib
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
import pt_comum as F
_DL = os.environ.get("OFERTAS_DIR", os.path.join(os.path.expanduser("~"), "Downloads"))  # raiz das pastas de oferta (no servidor: OFERTAS_DIR)

DL = _DL
REFS = os.path.join(os.path.dirname(AQUI), "references")
CATALOGO = os.path.join(REFS, "catalogo.json")
TIPOS = [("depoimento", r"depoiment|testimon|témoign|(^|/)d(pp)?\d{1,2}[-.]|ugc"), ("carrossel", r"carross|carousel|slide|galeria|grid|(^|/)g\d{1,2}[-.]"),
         ("completo", r"complet"), ("bump", r"bump|orderbump|/ob-|order"), ("bonus", r"bonus|bônus|bono"),
         ("principal", r"principal|basico|básico|hero|mockup-produto|produto-"),
         ("selo", r"selo|garantia|badge|icone|icon|logo|seguro|pagamento|bandeira|check")]


def classificar(src):
    n = src.lower().replace("\\", "/")
    for tipo, rx in TIPOS:
        if re.search(rx, n):
            return tipo
    return "outro"


def imagens_da_pagina(html):
    out, vistos = [], set()
    for m in re.finditer(r"<img\b[^>]*>", html, re.I):
        tag = m.group(0)
        src = re.search(r'src=["\']([^"\']+)', tag)
        if not src:
            continue
        src = src.group(1)
        if src.startswith("data:") or src in vistos or not re.search(r"\.(webp|png|jpe?g|gif|svg|avif)(\?|$)", src, re.I):
            continue
        vistos.add(src)
        alt = re.search(r'alt=["\']([^"\']*)', tag)
        w = re.search(r'width=["\']?(\d+)', tag); h = re.search(r'height=["\']?(\d+)', tag)
        nome = os.path.basename(src)
        out.append({"src": src, "nome": nome, "alt": alt.group(1) if alt else "", "largura": int(w.group(1)) if w else None,
                    "altura": int(h.group(1)) if h else None, "tipo": classificar(src), "status": "pendente"})
    return out


def entregaveis_da_oferta(oferta, ids=None):
    cat = json.load(io.open(CATALOGO, encoding="utf-8"))["entregaveis"]
    if ids:
        return [{"id": i, "status_catalogo": cat.get(i, {}).get("status", "NÃO ESTÁ NO CATÁLOGO")} for i in ids]
    chave = re.sub(r"[^a-z]", "", oferta.lower().split()[-1])[:6]
    return [{"id": i, "status_catalogo": v.get("status", "")} for i, v in cat.items()
            if chave and chave in (i + json.dumps(v, ensure_ascii=False)).lower()]


def criar(pasta_origem, oferta, origem, pasta_br, ids):
    html = io.open(os.path.join(pasta_origem, "index.html"), encoding="utf-8", errors="replace").read()
    base = os.path.join(DL, "BR - " + oferta)
    os.makedirs(base, exist_ok=True)
    nicho = re.sub(r"[^a-z0-9]+", "-", oferta.lower()).strip("-")
    p = F.ORIGEM[origem]
    man = {"oferta": oferta, "origem": origem, "lang": p["lang"], "moeda": p["moeda"], "tratamento": p["tratamento"], "ticket_br": None,
           "pagina_origem": os.path.abspath(pasta_origem), "pagina_br": os.path.abspath(pasta_br or (pasta_origem.rstrip("\\/") + "-br")),
           "glossario_nicho": os.path.join(REFS, "glossario-%s-br.md" % nicho),
           "mockups_br": os.path.join(base, "Mockups BR"),
           "imagens": imagens_da_pagina(html), "entregaveis": entregaveis_da_oferta(oferta, ids),
           "etapas": {"0-inventario": "feito", "1-vocabulario": "pendente", "2-pagina": "pendente",
                      "3-entregaveis": "pendente", "4-mockups": "pendente", "5-carga": "pendente"},
           "pendencias": [u"depoimentos: NÃO atravessam. Nome, rosto e print são de pessoas reais do outro país; prova social brasileira é peça nova.",
                          u"ticket em %s: preço de mercado brasileiro, NÃO o câmbio do gringo. Decisão do usuário antes da página." % p["moeda"],
                          u"gateway e pagamento: Pix, boleto e parcelamento entram; Klarna/Afterpay/Zelle/Bizum saem",
                          u"órgão: FDA→ANVISA, USDA→MAPA, conselho estrangeiro→o conselho da área aqui, FTC→CDC/CONAR, GDPR→LGPD. Trocar o nome NÃO transfere a aprovação.",
                          u"garantia: o CDC art. 49 dá 7 dias; a da oferta é a que você promete e o checkout honra",
                          u"dado técnico (prazo, dose, norma) volta à fonte brasileira: muda de país"]}
    io.open(os.path.join(base, "MANIFESTO.json"), "w", encoding="utf-8").write(json.dumps(man, ensure_ascii=False, indent=1))
    print(u"MANIFESTO em %s" % base)
    status(oferta)


def _md5(p):
    return hashlib.md5(io.open(p, "rb").read()).hexdigest() if os.path.exists(p) else None


def status(oferta):
    base = os.path.join(DL, "BR - " + oferta)
    man = json.load(io.open(os.path.join(base, "MANIFESTO.json"), encoding="utf-8"))
    et = man["etapas"]
    outros = [i["nome"] for i in man["imagens"] if i["tipo"] == "outro"]
    et["0-inventario"] = "feito" if not outros else u"pendente: classifique no MANIFESTO: " + u", ".join(outros)
    et["1-vocabulario"] = "feito" if os.path.exists(man["glossario_nicho"]) else u"pendente: %s" % man["glossario_nicho"]
    br = man["pagina_br"]
    if os.path.exists(os.path.join(br, "origem-pt.json")) and os.path.exists(os.path.join(br, "index.html")):
        j = json.load(io.open(os.path.join(br, "origem-pt.json"), encoding="utf-8"))
        vazios = sum(1 for v in j.values() if not v)
        et["2-pagina"] = "feito" if not vazios else u"pendente: %d segmentos sem tradução em origem-pt.json" % vazios
    else:
        et["2-pagina"] = u"pendente: scripts/extrair.py -> origem-pt.json -> scripts/aplicar.py <org> <br> <json> %s" % man["origem"]
    cat = json.load(io.open(CATALOGO, encoding="utf-8"))["entregaveis"]
    faltam = []
    for e in man["entregaveis"]:
        s = cat.get(e["id"], {}).get("status", "")
        e["status_catalogo"] = s
        if not s.startswith("imagens geradas") and not s.startswith("livro"):
            faltam.append(u"%s (%s)" % (e["id"], s or u"não iniciado"))
    et["3-entregaveis"] = "feito" if not faltam else (u"pendente: " + u"; ".join(faltam) if faltam else "")
    if not man["entregaveis"]:
        et["3-entregaveis"] = u"pendente: nenhum entregável desta oferta no catalogo.json (acrescente antes de extrair)"
    saida = os.path.join(man["mockups_br"], "saida")
    gerados = {os.path.splitext(f)[0] for _, _, fs in os.walk(saida) for f in fs if f.endswith(".png")} if os.path.exists(saida) else set()
    sem = [i["nome"] for i in man["imagens"] if i["tipo"] in ("principal", "bonus", "completo", "bump", "carrossel") and os.path.splitext(i["nome"])[0] not in gerados]
    et["4-mockups"] = "feito" if not sem else u"pendente: " + u", ".join(sem)
    nao_carregadas = []
    for i in man["imagens"]:
        if i["tipo"] in ("depoimento", "selo", "sem-texto", "outro"):
            continue
        pt = os.path.join(man["pagina_origem"], i["src"]); frimg = os.path.join(br, i["src"])
        if not os.path.exists(frimg) or _md5(pt) == _md5(frimg):
            nao_carregadas.append(i["nome"])
        else:
            i["status"] = "carregada"
    et["5-carga"] = "feito" if not nao_carregadas else u"pendente: " + u", ".join(nao_carregadas)
    io.open(os.path.join(base, "MANIFESTO.json"), "w", encoding="utf-8").write(json.dumps(man, ensure_ascii=False, indent=1))
    o = F.ORIGEM[man["origem"]]
    print(u"\n%s: %s -> %s (%s, %s, %s)" % (man["oferta"], o["nome"], o["idioma"], man["lang"], man["moeda"], man["ticket_br"] or u"ticket a definir"))
    for k in sorted(et):
        print(u"  %-16s %s" % (k, et[k]))
    print(u"  imagens da página: %d (%s)" % (len(man["imagens"]), u", ".join(u"%s %d" % (t, sum(1 for i in man["imagens"] if i["tipo"] == t)) for t in ["principal", "bonus", "completo", "bump", "carrossel", "depoimento", "selo", "outro"] if any(i["tipo"] == t for i in man["imagens"]))))
    for p in man["pendencias"]:
        print(u"  pendência: " + p)


if __name__ == "__main__":
    a = sys.argv[1:]
    if a and a[0] == "status":
        status(a[1])
    else:
        origem = F.origem_de(a[a.index("--origem") + 1] if "--origem" in a else "EN")
        br = a[a.index("--br") + 1] if "--br" in a else None
        ids = a[a.index("--ids") + 1].split(",") if "--ids" in a else None
        criar(a[0], a[1], origem, br, ids)
