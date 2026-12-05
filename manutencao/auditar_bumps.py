# -*- coding: utf-8 -*-
"""Auditoria dos order bumps das ofertas já construídas: o que o 05-bumps.md diz contra o que o checkout dele tem.

    python3 manutencao/auditar_bumps.py --ver          só o relatório; não grava nada
    python3 manutencao/auditar_bumps.py                grava o _bumps.json onde o checkout já está salvo, e o relatório
    python3 manutencao/auditar_bumps.py --ver 11-mat   só as ofertas cujo nome contém o trecho

O que grava: 00-origem/checkout/_bumps.json (construcao/checkout_bumps.py), e só nas pastas que já têm o checkout
salvo. O que NUNCA faz: acessar a rede, reescrever 05-bumps.md, 02-oferta.md, 03-validacao.md ou 01-tabelas.md, ou
criar ticket. Tudo o que precisa de rodada do agente (remodelar os bumps, visitar um checkout) fica no relatório
como decisão do operador.

Uma linha por oferta: classe, pasta, ticket, formato do 05-bumps.md (e quantos bumps o painel antigo contava),
o concorrente (estado e total do fato, ou "não visitado: K links <plataformas>" calculado offline pelo
pagina.html do garimpo) e a divisão do documento (do concorrente, nossos, sem origem). Embaixo, recuado: as
divergências, se é tradução que herdou o 05-bumps.md da origem, e as frases de 02-oferta.md, 03-validacao.md e
06-copy-pagina.md que falam de bump do concorrente ou sugerem bump nosso, com arquivo:linha.

Classes:
  A  bate com o checkout dele (nada a fazer)
  B  o checkout dele está no disco e o 05-bumps.md não usa: basta rodar de novo só o passo bumps (sem rede)
  C  checkout nunca visitado, em plataforma que responde: visitar pela rede e remodelar (ou manter, identificado)
  D  checkout que responde 403 (Kirvano, Wiven): concorrente não conferido; pela regra de hoje só entram os 3 nossos
  E  sem ticket e sem pagina.html: não há de onde tirar o checkout
  e a marca F: tradução -en/-fr com o 05-bumps.md herdado da origem, byte a byte
"""
import hashlib, io, json, os, re, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor import config
from construcao import bumps as B, checkout_bumps as CB, checkout_concorrente as CC

VER = "--ver" in sys.argv
FILTRO = [a for a in sys.argv[1:] if not a.startswith("--")]
BLOQUEADAS = ("kirvano", "wiven")                    # respondem 403 a um GET simples (medido em 23/09)
TEXTOS = (os.path.join("docs", "02-oferta.md"), os.path.join("docs", "03-validacao.md"), os.path.join("docs", "06-copy-pagina.md"))
_RX_BUMP = re.compile(r"order[\s-]?bumps?|orderbumps?|\bbumps?\b", re.I)
_RX_DELE = re.compile(r"concorrente|\bdele\b|\bele (?:não )?tem\b", re.I)
_RX_SUGERE = re.compile(r"(?:sugest|sugerid|oportunidade)\w*\W+(?:\w+\W+){0,4}?(?:order[\s-]?)?bumps?|(?:order[\s-]?)?bumps? sugerid", re.I)


def _tickets():
    """oferta ("CONSTRUCAO/x") -> ticket de construção ou de tradução."""
    out = {}
    if not os.path.isdir(config.FILA_DIR): return out
    for f in sorted(os.listdir(config.FILA_DIR)):
        if not f.endswith(".json") or not f.startswith(("constr-", "trad-")): continue
        try:
            with io.open(os.path.join(config.FILA_DIR, f), encoding="utf-8") as fh: t = json.load(fh)
        except (IOError, OSError, ValueError):
            continue
        if isinstance(t, dict) and t.get("oferta"): out.setdefault(os.path.normpath(t["oferta"]), t)
    return out


def _md5(p):
    try:
        with open(p, "rb") as f: return hashlib.md5(f.read()).hexdigest()
    except (IOError, OSError):
        return None


def _contagem_antiga(md):
    """Quantos bumps o painel de antes mostrava: todo cabeçalho 'BUMP N' com nome, sem separar seção."""
    return sum(1 for m in map(B._RX_CABECALHO.match, md.splitlines()) if m and B._nome_do_cabecalho(m.group(3)))


def _frases(pasta, limite=6):
    """As linhas dos textos de antes do passo bumps que falam de bump do concorrente ou sugerem bump nosso."""
    out = []
    for rel in TEXTOS:
        try:
            with io.open(os.path.join(pasta, rel), encoding="utf-8", errors="replace") as f: linhas = f.read().splitlines()
        except (IOError, OSError):
            continue
        for i, ln in enumerate(linhas, 1):
            if not _RX_BUMP.search(ln): continue
            # a mesma frase tem de falar de bump e do concorrente ('copy inteira do concorrente' numa linha que
            # cita bump três frases depois não conta)
            dele = any(_RX_BUMP.search(f) and _RX_DELE.search(f) for f in re.split(r"(?<=[.;:!?])\s+", ln))
            tipo = u"sugere bump nosso" if _RX_SUGERE.search(ln) else (u"fala do concorrente" if dele else u"")
            if not tipo: continue
            trecho = re.sub(r"\s+", u" ", ln.replace(u"*", u"")).strip()
            out.append(u"%s:%d (%s) %s" % (rel.replace(os.sep, "/"), i, tipo, trecho[:140]))
    return out[:limite] + ([u"... e mais %d" % (len(out) - limite)] if len(out) > limite else [])


def _nao_visitado(pasta):
    """Sem 00-origem/checkout: os links de checkout do pagina.html do garimpo, calculados offline."""
    p = CC.pagina_html(pasta)
    if not p: return None, []
    with io.open(p, encoding="utf-8", errors="replace") as f: ls = CC.links(f.read())
    return p, ls


def auditar(pasta, ticket, origem_md5=None):
    """O registro de uma oferta: o que o relatório imprime e a classe dela."""
    nome = os.path.basename(pasta)
    md = B._md(pasta)
    tem_checkout = os.path.isdir(os.path.join(pasta, CB.PASTA))
    fato = (CB.consolidar(pasta) if VER else CB.gravar(pasta)) if tem_checkout else None
    fmt = B._formato(md)
    bs = B._ler(md, fato) if md else []
    r = {"pasta": nome, "ticket": (ticket or {}).get("id") or u"(sem ticket)", "formato": fmt or u"sem 05-bumps.md",
         "antes": _contagem_antiga(md) if md else 0, "conc": len([b for b in bs if b["origem"] == u"concorrente"]),
         "nossos": len([b for b in bs if b["origem"] == u"nosso"]),
         "sem": len([b for b in bs if b["origem"] not in (u"concorrente", u"nosso")]), "total_doc": len(bs),
         "herdada": bool(origem_md5 and origem_md5 == _md5(B.caminho(pasta))), "links": [], "pagina": None}
    # as divergências do documento contra o fato que este relatório tem na mão (no --ver ele não está gravado)
    r["divergencias"] = [(u"aviso: " if d["aviso"] else u"") + d["texto"] for d in B.divergencias(pasta, fato=fato)] if md else []
    if fato:
        r["concorrente"] = u"%s, %d bump(s)" % (fato["estado"], fato.get("total", 0)) + (
            u": " + fato["motivo"] if fato.get("motivo") else u"")
    else:
        r["pagina"], r["links"] = _nao_visitado(pasta)
        plats = sorted(set(CB.plataforma(u) or u"?" for u in r["links"]))
        r["concorrente"] = (u"não visitado: %d link(s) %s" % (len(r["links"]), u", ".join(plats)) if r["links"]
                            else (u"não visitado: pagina.html sem link de checkout conhecido" if r["pagina"] else u"não visitado: sem pagina.html"))
    r["frases"] = _frases(pasta)
    graves = [d for d in r["divergencias"] if not d.startswith(u"aviso: ")]
    plats = set(CB.plataforma(u) for u in r["links"])
    if fato and fato["estado"] in (u"ok", u"parcial", u"sem_bump") and not graves:
        r["classe"] = u"A"
    elif fato and fato["estado"] in (u"ok", u"parcial", u"sem_extrator", u"erro_extrator", u"sem_bump"):
        r["classe"] = u"B"
    elif (fato and fato["estado"] == u"inacessivel") or (r["links"] and plats <= set(BLOQUEADAS)):
        r["classe"] = u"D"
    elif r["links"]:
        r["classe"] = u"C"
    elif not ticket and not r["pagina"]:
        r["classe"] = u"E"
    else:
        r["classe"] = u"A" if (fato and not graves) else u"C"
    return r


def main():
    raiz = os.path.join(config.OFERTAS_DIR, "CONSTRUCAO")
    tickets = _tickets()
    pastas = sorted(d for d in os.listdir(raiz) if os.path.isdir(os.path.join(raiz, d))) if os.path.isdir(raiz) else []
    if FILTRO: pastas = [d for d in pastas if any(f in d for f in FILTRO)]
    print(u"%s: %d pasta(s) em %s%s" % (u"auditoria dos order bumps", len(pastas), raiz,
                                         u" (--ver: nada é gravado)" if VER else u" (grava _bumps.json onde o checkout está salvo)"))
    regs = []
    for d in pastas:
        pasta = os.path.join(raiz, d)
        if not os.path.exists(B.caminho(pasta)) and not os.path.isdir(os.path.join(pasta, CB.PASTA)): continue
        t = tickets.get(os.path.normpath(os.path.join("CONSTRUCAO", d)))
        origem = (t or {}).get("entrada", {}).get("origem_dir") or (
            os.path.join(raiz, re.sub(r"-(en|fr)$", u"", d)) if re.search(r"-(en|fr)$", d) else None)
        r = auditar(pasta, t, _md5(B.caminho(origem)) if origem else None)
        regs.append(r)
        print(u"[%s%s] %s | ticket %s | 05-bumps.md %s (%d bumps: %d do concorrente, %d nossos, %d sem origem; painel antigo: %d) | concorrente: %s"
              % (r["classe"], u"+F" if r["herdada"] else u"", r["pasta"], r["ticket"], r["formato"], r["total_doc"], r["conc"],
                 r["nossos"], r["sem"], r["antes"], r["concorrente"]))
        if r["herdada"]: print(u"    tradução: o 05-bumps.md é o da origem, byte a byte")
        for x in r["divergencias"]: print(u"    divergência: " + x)
        for x in r["frases"]: print(u"    texto: " + x)
    conta = {}
    for r in regs: conta[r["classe"]] = conta.get(r["classe"], 0) + 1
    print(u"resumo: " + u", ".join(u"%s=%d" % (k, conta[k]) for k in sorted(conta)) + u", F=%d (traduções herdadas)" % sum(1 for r in regs if r["herdada"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
