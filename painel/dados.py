# -*- coding: utf-8 -*-
"""Leitura dos dados do painel: registros do garimpo (painel/dados/<lote>/<id>.json), tickets da fila e pastas das ofertas."""
import io, json, os, re, time, unicodedata
from motor import config

DADOS = os.path.join(config.RAIZ, "painel", "dados")
IMG = (".png", ".webp", ".jpg", ".jpeg")


# as moedas do ticket (seletor do painel) e o idioma que escreve cada uma quando o do ticket não usa essa moeda
MOEDAS = (("BRL", u"BRL (R$)", "pt"), ("USD", u"USD (US$)", "es"), ("EUR", u"EUR (€)", "fr"))


def preco(valor, moeda, idioma=None):
    """'27,90' / '27.90' / '27' -> ('27,90', 'R$ 27,90') em BRL, ('9.90', 'US$ 9.90') em USD, ('9,90', '9,90 €') em EUR.
    Com o `idioma` do ticket na mesma moeda, escreve como ele (en: '$ 9.90', como o levar_idioma grava). ('', '') se inválido."""
    import re
    from construcao import idiomas as I
    v = (valor or "").strip().replace("R$", "").replace("US$", "").replace("$", "").replace(u"€", "").strip()
    if not re.match(r"^\d+([.,]\d{1,2})?$", v): return "", ""
    n = float(v.replace(",", "."))
    do_ticket = idioma in I.CODIGOS and I.dados(idioma)["moeda"] == moeda
    d = I.dados(idioma if do_ticket else dict((m, c) for m, _, c in MOEDAS).get(moeda, "pt"))
    s = "%.2f" % n
    if d["decimal"] == "virgula": s = s.replace(".", ",")
    return s, preco_idioma(d, s)


def opcoes_moeda(atual):
    """As <option> do seletor de moeda, com a do ticket marcada."""
    return u"".join(u'<option value="%s"%s>%s</option>' % (m, " selected" if m == atual else "", r) for m, r, _ in MOEDAS)


def preco_idioma(d, valor):
    """O preço escrito como o idioma escreve: o francês põe o símbolo depois ('9,90 €'), os outros antes ('US$ 9.90')."""
    return (u"%s %s" % (valor, d["simbolo"])) if d["codigo"] == "fr" else (u"%s %s" % (d["simbolo"], valor))


def ler_json(p, padrao=None):
    try:
        with io.open(p, encoding="utf-8") as f: return json.load(f)
    except Exception: return padrao


def salvar_json(p, d): io.open(p, "w", encoding="utf-8").write(json.dumps(d, ensure_ascii=False, indent=1))


def ler(p, padrao=u""):
    # `with`: sem ele o arquivo so fecha quando o coletor passa, e a suite roda com
    # -W error::ResourceWarning, onde isso vira falha de teste (visto em 18/11/2026, ao ler
    # um docs/*.md de uma oferta de mentira na tela da construcao).
    try:
        with io.open(p, encoding="utf-8", errors="replace") as f: return f.read()
    except Exception: return padrao


def lotes():
    """Os lotes do garimpo, do mais novo ao mais velho: só as pastas com nome de data. painel/dados também guarda vozes,
    legendas, funil e motor-marca, e elas ocupavam os primeiros lugares (letra vem depois de número): o Garimpo abria
    em 'vozes' e o 'Esperando você' só olhava o último lote."""
    if not os.path.isdir(DADOS): return []
    return sorted([d for d in os.listdir(DADOS) if re.match(r"^\d{4}-\d{2}-\d{2}$", d) and os.path.isdir(os.path.join(DADOS, d))], reverse=True)


def registros(lote):
    d = os.path.join(DADOS, lote)
    if not os.path.isdir(d): return []
    rs = [ler_json(os.path.join(d, f)) for f in sorted(os.listdir(d)) if f.endswith(".json") and not f.startswith("_")]
    return [r for r in rs if r]


def registro(id_):
    return ler_json(os.path.join(DADOS, id_[:10], id_ + ".json"))


def info_lote(lote):
    return ler_json(os.path.join(DADOS, lote, "_lote.json"), {}) or {}


def tickets(prefixo=None):
    out = []
    for f in sorted(os.listdir(config.FILA_DIR)):
        if not f.endswith(".json") or f.startswith("_"): continue
        if prefixo and not f.startswith(prefixo): continue
        t = ler_json(os.path.join(config.FILA_DIR, f))
        if t: out.append(t)
    return out


def ticket(id_):
    return ler_json(os.path.join(config.FILA_DIR, id_ + ".json"))


def fluxo(nome):
    nome = config.ALIAS_FLUXO.get(nome, nome)   # ticket gravado antes do fluxo virar um só
    return ler_json(os.path.join(config.FLUXOS_DIR, nome + ".json"), {"passos": []})


def pasta_oferta(t):
    return os.path.join(config.OFERTAS_DIR, t["oferta"])


def rel(p):
    """Caminho relativo a OFERTAS_DIR, com barras normais (para as rotas /arq/...)."""
    return os.path.relpath(p, config.OFERTAS_DIR).replace("\\", "/")


def imagens(pasta, exts=IMG, max_n=60, recursivo=False):
    """Imagens da pasta (e das subpastas, se recursivo), ignorando o que começa com _ (reprovadas, logs)."""
    if not os.path.isdir(pasta): return []
    if not recursivo:
        fs = [f for f in sorted(os.listdir(pasta)) if f.lower().endswith(exts) and not f.startswith("_")]
        return [os.path.join(pasta, f) for f in fs[:max_n]]
    out = []
    for raiz, ds, fs in os.walk(pasta):
        ds[:] = sorted(d for d in ds if not d.startswith("_"))
        out += [os.path.join(raiz, f) for f in sorted(fs) if f.lower().endswith(exts) and not f.startswith("_")]
    return out[:max_n]


def duracao(a, b):
    try:
        ta = time.mktime(time.strptime(a, "%Y-%m-%d %H:%M:%S")); tb = time.mktime(time.strptime(b, "%Y-%m-%d %H:%M:%S"))
        m = int((tb - ta) / 60)
        return u"%dh%02d" % (m // 60, m % 60) if m >= 60 else u"%d min" % m
    except Exception:
        return u""


# a nota com que o motor segue depois da conferência reprovada duas vezes (agente.conferencia_reprovada)
NOTA_CONFERENCIA = u"seguiu com a conferência reprovada"


def linha_do_tempo(t):
    """Passos do fluxo com estado por passo, a partir do histórico do ticket.

    O histórico casa com o fluxo ATUAL pelo índice do passo. Quando o fluxo ganhou passos depois que o ticket
    rodou, o nome gravado no histórico é outro: aí o passo sai com o nome do histórico e a marca "fluxo antigo",
    e não com o aviso do passo novo (a constr-12 mostrava 'modelando os order bumps do concorrente' em dois
    passos que nunca rodaram). "alerta" marca o passo ok que seguiu com a conferência reprovada: a nota dele traz
    as divergências, e a tela mostra a nota como mostra a de um passo que falhou."""
    passos = fluxo(t["fluxo"]).get("passos", [])
    hist = {}
    for h in (t.get("historico") or []):
        hist[h.get("passo")] = h            # o último registro de cada passo vale
    out = []
    for i, p in enumerate(passos):
        h = hist.get(i); est = "pend"
        if i < t.get("passo", 0): est = "skip" if (h and "pulado" in (h.get("nota") or "")) else "ok"
        elif i == t.get("passo", 0):
            est = "run" if t.get("estado") == "em_andamento" else ("bad" if t.get("estado") == "falhou" else "pend")
            if t.get("estado") == "concluido": est = "ok"
        antigo = bool(h and h.get("nome") and h["nome"] != p["nome"])
        nota = (h or {}).get("nota", "") or u""
        out.append({"i": i, "nome": h["nome"] if antigo else p["nome"], "aviso": u"" if antigo else p.get("aviso", ""),
                    "tipo": p["tipo"], "estado": est, "fluxo_antigo": antigo,
                    "alerta": est == "ok" and bool(h and h.get("ok")) and nota.startswith(NOTA_CONFERENCIA),
                    "dur": duracao(h["inicio"], h["fim"]) if h and h.get("inicio") and h.get("fim") else "",
                    "nota": nota})
    return out


# O ticket que refaz os order bumps de uma oferta já construída, na regra do operador de 28/09/2026
# (manutencao/refazer_bumps.py, fluxo refazer-bumps): rbump-<slug> da construção, rbump-<sufixo>-<slug> da tradução,
# como os outros derivados. O despachante (PREFIXO_REFAZER) e a manutenção usam o mesmo prefixo.
REFAZER_BUMPS = "rbump-"
# O ticket que traduz para o pt-BR o nome e a copy do checkout dos bumps de uma oferta pronta em outro idioma, só para o
# operador ler no painel (manutencao/bumps_ptbr.py, fluxo traduzir-bumps-ptbr, grava só docs/05-bumps-ptbr.json):
# tbump-<slug> da construção, tbump-<sufixo>-<slug> da tradução. O despachante (PREFIXO_TRADUZIR) usa o mesmo prefixo.
TRADUZIR_BUMPS = "tbump-"
# os prefixos dos tickets que saem de uma oferta (o id leva o slug dela, e o sufixo do idioma quando é tradução)
DERIVADOS = ("compl-", "bonus-", "bump-", REFAZER_BUMPS, TRADUZIR_BUMPS)


def eh_raiz(id_):
    """Ticket de oferta: a construção dela ou a tradução dela. As fases 2 e 3 saem destes dois; o rbump- (refazer os
    bumps) e o tbump- (os bumps em pt-BR para o operador) são derivados como elas, nunca raiz."""
    return id_.startswith("constr-") or id_.startswith("trad-")


def eh_refazer(id_):
    return (id_ or u"").startswith(REFAZER_BUMPS)


def eh_traduzir_bumps(id_):
    return (id_ or u"").startswith(TRADUZIR_BUMPS)


def id_derivado(prefixo, id_):
    """O id de uma fase 2 ou 3: constr-x -> compl-x; trad-fr-x -> compl-fr-x (o idioma viaja junto)."""
    return prefixo + (id_.split("-", 1)[1] if "-" in id_ else id_)


def derivados(t):
    """Tickets que saem desta oferta: as fases que o operador libera depois da página (entregável completo, bônus e
    order bumps), o refazer dos bumps ("rbump") e os bumps em pt-BR ("tbump"), que nascem da manutenção."""
    return {"compl": ticket(id_derivado("compl-", t["id"])), "bonus": ticket(id_derivado("bonus-", t["id"])),
            "bump": ticket(id_derivado("bump-", t["id"])), "rbump": ticket(id_derivado(REFAZER_BUMPS, t["id"])),
            "tbump": ticket(id_derivado(TRADUZIR_BUMPS, t["id"]))}


def fases_feitas(t, derivados_=None):
    """O que esta oferta JÁ TEM pronto: {"compl": bool, "bonus": bool, "bump": bool}.

    Entregável e bônus contam só quando o ticket está concluído: com o ticket rodando a oferta ainda
    está devendo, e contá-la como feita a tiraria justamente da lista que existe para achá-la.

    O bump conta pelo ARQUIVO, não pelo ticket: é o PDF em Bumps/ que diz se existe bump para rodar no
    checkout, que é a pergunta do operador. Ticket concluído sem arquivo é promessa, e oferta sem
    ticket nenhum mas com os PDFs em disco conta como feita."""
    d = derivados_ if derivados_ is not None else derivados(t)
    pronto = lambda k: bool((d.get(k) or {}).get("estado") == "concluido")
    return {"compl": pronto("compl"), "bonus": pronto("bonus"),
            "bump": bool(bumps_prontos(pasta_oferta(t)))}


def _sem_acento(s):
    """Para comparar o que o operador digita com o que está gravado: 'Diagnósticos' e 'diagnosticos'
    são a mesma busca, e ninguém vai digitar o acento certo com pressa."""
    return unicodedata.normalize("NFKD", s or u"").encode("ascii", "ignore").decode("ascii").lower()


def buscar_nome(ts, q):
    """As construções cujo título OU id contém o que foi digitado, sem acento e sem caixa.

    O id entra na busca junto com o título porque é por ele que a oferta aparece nos caminhos e nos
    logs (uma pasta como NN-poda-de-fruteiras-latam-fr), e é o que o operador tem na mão quando vem
    de outra tela. Cada palavra digitada precisa aparecer, em qualquer ordem: "poda fr" acha tanto
    a pasta acima quanto o título "Poda de Fruteiras (FRANCÊS)"."""
    palavras = [p for p in _sem_acento(q).split() if p]
    if not palavras: return list(ts)
    out = []
    for t in ts:
        alvo = _sem_acento(u"%s %s" % ((t.get("entrada") or {}).get("titulo") or u"", t.get("id") or u""))
        if all(p in alvo for p in palavras): out.append(t)
    return out


def filtrar_fases(ts, compl="", bonus="", bump=""):
    """As construções que passam nos três filtros ao mesmo tempo ("com", "sem", ou vazio para todas).

    Os filtros se somam de propósito: "sem bônus" mais "sem bump" é quem deve as duas coisas. Valor
    que não seja "com" nem "sem" não filtra, para um parâmetro estranho na URL não esvaziar a tela."""
    pedido = {"compl": compl, "bonus": bonus, "bump": bump}
    pedido = dict((k, v) for k, v in pedido.items() if v in ("com", "sem"))
    if not pedido: return list(ts)
    out = []
    for t in ts:
        f = fases_feitas(t)
        if all((f[k] if v == "com" else not f[k]) for k, v in pedido.items()): out.append(t)
    return out


def fases_liberadas(d):
    """As fases que o operador liberou, de derivados(t). O rbump e o tbump não contam: nascem da manutenção e não da
    verificação da página, e contado aqui tirava do 'Esperando você' a oferta que ninguém verificou ainda."""
    return [d[k] for k in ("compl", "bonus", "bump") if d.get(k)]


def refazendo_bumps(t):
    """O rbump- desta oferta enquanto ele não terminou (na fila, rodando, segurado ou falhado), ou None. Enquanto ele
    existe, o 05-bumps.md ainda é o antigo (ou está sendo reescrito) e a escolha dos bumps espera. Na página do próprio
    rbump vale ele mesmo (a pasta sem ticket de oferta escolhe ali, e só depois que ele termina)."""
    r = t if eh_refazer(t.get("id")) else ticket(id_derivado(REFAZER_BUMPS, t["id"]))
    return r if r and r.get("estado") not in ("concluido", "cancelado") else None


def bumps_a_escolher():
    """Os rbump- concluídos cuja oferta ainda não pediu o material dos bumps (bump-): os bumps foram refeitos na regra
    nova e esperam o operador marcar os que vão para o checkout. [(rbump, ticket da oferta ou None)]; sem ticket da
    oferta (pasta sem construção na fila), a escolha é feita na página do próprio rbump."""
    out = []
    for r in tickets(REFAZER_BUMPS):
        if r.get("estado") != "concluido": continue
        raiz = ticket(r["origem"]) if r.get("origem") else None
        if ticket(id_derivado("bump-", (raiz or r)["id"])): continue
        out.append((r, raiz))
    return out


def slug_base(id_):
    """O slug da oferta a partir do id do ticket: 'constr-x' -> 'x', 'trad-fr-x' -> 'x'; o derivado da tradução
    também perde o sufixo do idioma ('rbump-fr-x' -> 'x', 'compl-fr-x-latam' -> 'x-latam')."""
    from construcao import idiomas as I
    for pref in ("trad-",) + DERIVADOS:
        if id_.startswith(pref):
            resto = id_[len(pref):]; sufixo, _, s = resto.partition("-")
            return s if (s and I.por_sufixo(sufixo)) else resto
    return id_.split("-", 1)[1] if "-" in id_ else id_


def versoes(t):
    """As versões desta oferta por idioma: {'pt': ticket|None, 'es': ..., 'fr': ..., 'en': ...}.

    O idioma da própria oferta traz o ticket dela (o da origem, se este for uma tradução). Os outros têm
    DOIS batismos possíveis, e os dois contam: `trad-<sufixo>-<slug>`, que é como a ação `levar_idioma`
    chama cada tradução, e `<id da oferta>-<sufixo>`, que é como o fluxo construir-idioma chama a versão
    que nasce de uma modelagem de idioma da própria concepção. Achar só o primeiro fazia a tela oferecer
    "levar para o LATAM" numa oferta que já tinha a LATAM pronta, e o número de idiomas sair errado
    (uma oferta com três versões prontas e nenhuma encontrada).
    """
    from construcao import idiomas as I
    base = t
    if t.get("origem"):
        o = ticket(t["origem"])
        if o: base = o
    slug = slug_base(base["id"]); cod_base = I.de_entrada(base.get("entrada") or {})
    out = {}
    for c in I.CODIGOS:
        suf = I.dados(c)["sufixo"]
        out[c] = base if c == cod_base else (ticket("trad-" + suf + "-" + slug) or ticket(base["id"] + "-" + suf))
    return out


def eh_traducao(t):
    """Ticket do fluxo levar-idioma: a pasta dele nasce, no passo 0, com a pagina/ inteira da origem (IMAGENS.md junto)."""
    return t.get("fluxo") == "levar-idioma" or (t.get("id") or "").startswith("trad-")


# o passo da tradução depois do qual a página está montada: o conformar que refaz os depoimentos e falha se sobrar foto
# da origem; fluxo que não o tenha, o montar-pagina
PORTAO_TRADUCAO = ("conformar-montar-pagina", "montar-pagina")


def passou_do_passo(t, *nomes):
    """O motor já passou do passo do fluxo do ticket (ele só avança depois do ok). Com vários nomes vale o primeiro que o
    fluxo tem; nenhum deles no fluxo: False."""
    idx = {}
    for i, p in enumerate(fluxo(t.get("fluxo") or "").get("passos", [])): idx.setdefault(p.get("nome"), i)
    i = next((idx[n] for n in nomes if n in idx), None)
    return i is not None and (t.get("passo") or 0) > i


def construcao_pronta(t):
    """A página desta oferta está montada: libera as fases 2 e 3, os order bumps e levar para outro idioma.

    Na construção vale o arquivo que o montar-pagina (IMAGENS.md) ou a entrega (ENTREGA.md) escrevem. Na tradução
    o arquivo não prova nada, porque veio copiado da origem: ali vale o motor ter passado do conformar-montar-pagina
    (rodando ou falhado, a página ainda pode estar com os depoimentos da origem)."""
    if t.get("estado") == "concluido": return True
    if eh_traducao(t): return passou_do_passo(t, *PORTAO_TRADUCAO)
    pasta = pasta_oferta(t)
    return os.path.exists(os.path.join(pasta, "ENTREGA.md")) or os.path.exists(os.path.join(pasta, "pagina", "IMAGENS.md"))


def contadores():
    """Números para o menu: o que espera o operador (inclusive os bumps refeitos que esperam a escolha dele),
    tickets em andamento."""
    inbox = 0
    for lote in lotes()[:5]:
        inbox += sum(1 for r in registros(lote) if r.get("aprovado_triagem") and not r.get("decisao"))
    for t in tickets("constr-"):
        if construcao_pronta(t) and not fases_liberadas(derivados(t)): inbox += 1
    inbox += len(bumps_a_escolher())
    inbox += sum(1 for t in tickets() if t.get("estado") in ("aguardando_humano", "aguardando_estilo"))
    andamento = sum(1 for t in tickets() if t.get("estado") == "em_andamento" and not t.get("lote"))
    hoje = time.strftime("%Y-%m-%d")
    fila = sum(1 for t in tickets() if t.get("estado") in ("pendente", "pausado") and t["id"] != "teste-1")
    return {"inbox": inbox, "construcoes": andamento, "garimpo": sum(1 for r in registros(hoje) if r.get("aprovado_triagem") and not r.get("decisao")), "fila": fila}


def capa_concepcao(r):
    """Uma imagem do concorrente para o card: a do hero/mockup se houver, senão a primeira baixada."""
    pastas = [os.path.join(r.get("pasta", ""), "imagens"), os.path.join(r.get("pasta", ""), "00-origem", "imagens")]
    dec = r.get("decisao") or {}
    if dec.get("ticket"):
        tk = ticket(dec["ticket"])
        if tk: pastas.append(os.path.join(pasta_oferta(tk), "00-origem", "imagens"))
    for pasta in pastas:
        imgs = imagens(pasta)
        if imgs:
            pref = [i for i in imgs if any(k in os.path.basename(i).lower() for k in ("hero", "mockup", "principal", "completo"))]
            return (pref or imgs)[0]
    return None


def capa_construcao(t):
    pasta = pasta_oferta(t)
    for rel in (("pagina", "img", "01-principal-960.webp"), ("pagina", "img", "08-completo-final-860.webp"), ("Mockups", "saida", "01-principal.png"), ("Entregavel", "saida")):
        p = os.path.join(pasta, *rel)
        if os.path.isdir(p):
            imgs = imagens(p)
            if imgs: return imgs[0]
        elif os.path.exists(p): return p
    return None


def contagens_imagens(t):
    pasta = pasta_oferta(t)
    def n(*rel): return len(imagens(os.path.join(pasta, *rel), max_n=1000, recursivo=True))
    bon = os.path.join(pasta, "Bonus")
    nb = sum(n("Bonus", b, "saida") for b in os.listdir(bon)) if os.path.isdir(bon) else 0
    return {"mockups": n("Mockups", "saida"), "paginas": n("Entregavel", "saida"), "depoimentos": n("Depoimentos", "saida"), "bonus": nb}


def fila_pendente():
    """Tickets que ainda não começaram (pendente ou pausado), na ordem em que o despachante vai pegá-los."""
    ts = [t for t in tickets() if t.get("estado") in ("pendente", "pausado") and t["id"] != "teste-1"]
    ts.sort(key=lambda t: (t.get("ordem", 1e9), t.get("prioridade", 5), t["id"]))
    return ts


def rodando():
    """Tickets em andamento com agente vivo (trava com pid vivo)."""
    out = []
    for t in tickets():
        if t.get("estado") != "em_andamento": continue
        lock = os.path.join(config.FILA_DIR, t["id"] + ".json.lock")
        vivo = False
        if os.path.exists(lock):
            try: os.kill(int(io.open(lock).read().split()[1]), 0); vivo = True
            except Exception: vivo = False
        out.append((t, vivo))
    return out


def tamanho_pasta(p):
    """Bytes que a pasta ocupa, para o operador saber o que está apagando."""
    t = 0
    for raiz, _, arqs in os.walk(p):
        for a in arqs:
            try: t += os.path.getsize(os.path.join(raiz, a))
            except OSError: pass
    return t


def apagar_construcao(id_):
    """Apaga a pasta da oferta e todo ticket que aponta para ela. Devolve (ok, relatório).

    A pasta é sempre resolvida dentro de OFERTAS_DIR: caminho que escape dali é recusado, porque esta é
    a única ação do painel que destrói trabalho."""
    import shutil
    t = ticket(id_)
    if not t: return False, u"ticket não encontrado"
    if t.get("estado") == "em_andamento":
        return False, u"esta construção está rodando; pause ou cancele antes de apagar"
    raiz = os.path.realpath(config.OFERTAS_DIR)
    pasta = os.path.realpath(pasta_oferta(t))
    if pasta == raiz or not pasta.startswith(raiz + os.sep):
        return False, u"a pasta desta construção está fora de OFERTAS_DIR; não vou apagar"
    irmaos = [x for x in tickets() if x.get("oferta") == t.get("oferta")]
    traducoes = [x["id"] for x in tickets() if (x.get("entrada") or {}).get("origem_dir") and
                 os.path.realpath((x["entrada"] or {}).get("origem_dir") or "") == pasta]
    n = 0
    if os.path.isdir(pasta):
        n = tamanho_pasta(pasta)
        shutil.rmtree(pasta, ignore_errors=True)
    for x in irmaos:
        for suf in (".json", ".json.lock"):
            p = os.path.join(config.FILA_DIR, x["id"] + suf)
            if os.path.exists(p):
                try: os.remove(p)
                except OSError: pass
    rel = u"apagados: a pasta %s (%.1f MB) e %d ticket(s): %s" % (
        t.get("oferta"), n / 1e6, len(irmaos), u", ".join(x["id"] for x in irmaos))
    if traducoes:
        rel += u" · atenção: %s apontava(m) para esta pasta como origem" % u", ".join(traducoes)
    return True, rel


def cancelar(id_):
    """Tira o ticket da fila: estado cancelado, sem ordem. Nada é apagado, e retomar traz de volta."""
    t = ticket(id_)
    if not t: return None
    t["estado"] = "cancelado"
    t.pop("ordem", None)
    salvar_json(os.path.join(config.FILA_DIR, id_ + ".json"), t)
    return t


def reordenar(id_, acao):
    """topo | subir | descer | pausar | retomar. Grava 'ordem' sequencial em todos os pendentes."""
    ts = fila_pendente()
    ids = [t["id"] for t in ts]
    if id_ not in ids:
        t = ticket(id_)
        if t and acao == "retomar" and t.get("estado") in ("pausado", "cancelado"):
            t["estado"] = "pendente"; salvar_json(os.path.join(config.FILA_DIR, id_ + ".json"), t)
        return
    i = ids.index(id_)
    if acao == "topo": ids.insert(0, ids.pop(i))
    elif acao == "subir" and i > 0: ids[i - 1], ids[i] = ids[i], ids[i - 1]
    elif acao == "descer" and i < len(ids) - 1: ids[i + 1], ids[i] = ids[i], ids[i + 1]
    for n, tid in enumerate(ids):
        t = ticket(tid)
        if not t: continue
        t["ordem"] = n + 1
        if tid == id_ and acao == "pausar": t["estado"] = "pausado"
        if tid == id_ and acao == "retomar": t["estado"] = "pendente"
        salvar_json(os.path.join(config.FILA_DIR, tid + ".json"), t)


# ---------- o que é cada ticket derivado, para o operador (fila, início, cartão da oferta) ----------
_ROTULO_DERIVADO = (("bump-", u"Order bumps"), ("compl-", u"Entregável completo"), ("bonus-", u"Material dos bônus"),
                    (REFAZER_BUMPS, u"Refazer os order bumps"), (TRADUZIR_BUMPS, u"Order bumps em pt-BR (só para você ler)"))


def _idioma_ticket(t):
    from construcao import idiomas as I
    return I.dados(I.de_entrada(t.get("entrada") or {}))


def rotulo_ticket(t):
    """O título de um ticket como o operador lê na fila: o derivado diz o que é e de qual oferta, no idioma dela
    ('Order bumps · +120 Fichas... (espanhol)'), porque o bump-/compl-/bonus- herda o título da oferta e na fila
    parecia a própria oferta rodando de novo. A oferta (e o que não é derivado) fica só com o título."""
    en = t.get("entrada") or {}
    titulo = en.get("titulo") or t.get("id", u"")
    pref = next(((p, r) for p, r in _ROTULO_DERIVADO if t.get("id", u"").startswith(p)), None)
    if not pref: return titulo
    d = _idioma_ticket(t)
    # a tradução já traz o idioma no título ('... (INGLÊS)'): sem repetir
    titulo = re.sub(r"\s*\(%s\)\s*$" % re.escape(d["tag"]), u"", titulo, flags=re.I)
    return u"%s · %s (%s)" % (pref[1], titulo, d["idioma_nome"])


def nomes_bumps(t):
    """Os bumps que um bump- produz (os marcados pelo operador), [(nome em pt-BR ou None, nome original)], na ordem.
    O pt-BR vem do docs/05-bumps-ptbr.json da oferta quando ele tem a tradução do bump; oferta em português: None."""
    from construcao import bumps as B
    bs = [dict(b) for b in ((t.get("entrada") or {}).get("bumps_escolhidos") or []) if isinstance(b, dict)]
    if not bs: return []
    try: B.com_ptbr(pasta_oferta(t), bumps=bs)
    except Exception: pass
    return [((b.get("ptbr") or {}).get("nome") or None, b.get("nome") or b.get("id") or u"?") for b in bs]


def bumps_prontos(pasta):
    """Os bumps que o produzir-bumps já fez: Bumps/<NN-slug>/ com o PDF. [{id, pdf, capa}] na ordem das pastas."""
    from construcao import capas_bumps as CAP
    out = []
    for p in CAP.pastas(pasta):
        d = os.path.join(pasta, "Bumps", p)
        pdfs = sorted(f for f in os.listdir(d) if f.lower().endswith(".pdf") and not f.startswith(("_", ".")))
        if pdfs: out.append({"id": p, "pdf": os.path.join(d, pdfs[0]), "capa": CAP.produzida(pasta, p)})
    return out



def id_oferta_do_bump(t, bump_id):
    """O id do ticket da oferta promovida a partir de um bump: 'constr-<slug da PASTA da mãe>-b<NN>'.

    O prefixo é constr- porque só constr- e trad- são raiz (eh_raiz), e a oferta promovida é oferta
    inteira: as fases 2 e 3 e a tradução saem dela. O slug é o da PASTA da mãe, e não o slug_base,
    para a promoção do mesmo número de bump em idiomas diferentes da mesma família não colidir
    ('atlas-b05' e 'atlas-en-b05'). O sufixo tem precedente na casa: '-p2' já é a segunda persona da
    mesma concepção.
    """
    m = re.match(r"\d+", bump_id or u"")
    return "constr-" + os.path.basename(t["oferta"]) + "-b" + (m.group(0) if m else (bump_id or u""))


def _prompts_do_bump(pasta, bump_id):
    """Quantas páginas o bump já tem escritas: os prompts da pasta dele."""
    d = os.path.join(pasta, "Bumps", bump_id, "prompts")
    try:
        return len([f for f in os.listdir(d) if not f.startswith((".", "_"))])
    except OSError:
        return 0


def bumps_que_viram_oferta(t):
    """Os bumps prontos desta oferta, com o que o cartão e a ação precisam para promover cada um.

    Pronto é pasta com PDF (bumps_prontos): candidato que ficou só no docs/05-bumps.md, e nunca foi
    produzido, não aparece. Pasta que não casa com bloco nenhum do documento (formato legado, em que
    a leitura é aproximada) entra do mesmo jeito, com o nome tirado do nome da pasta e a tese vazia:
    o botão não pode sumir nem estourar por causa do formato do documento.
    """
    from construcao import bumps as B, oferta_do_bump as P
    pasta = pasta_oferta(t)
    prontos = bumps_prontos(pasta)
    if not prontos:
        return []
    try:
        bs = B.ler(pasta)
    except Exception:
        bs = []
    por_id = dict((b.get("id"), b) for b in bs)
    por_slug = dict((b.get("slug"), b) for b in bs)
    out = []
    for p in prontos:
        sem_numero = re.sub(r"^\d+-", u"", p["id"])
        b = por_id.get(p["id"]) or por_slug.get(sem_numero) or {}
        pid = id_oferta_do_bump(t, p["id"])
        out.append({"id": p["id"], "n": b.get("n") or int(re.match(r"\d+", p["id"]).group(0)),
                    "nome": b.get("nome") or sem_numero.replace(u"-", u" "),
                    "preco": b.get("preco") or u"", "origem": b.get("origem") or u"",
                    "tese": P.tese(pasta, p["id"]), "descricao": P.descricao(pasta, p["id"]),
                    "planilha": P.planilha(pasta, p["id"]),
                    "paginas": _prompts_do_bump(pasta, p["id"]), "oferta_id": pid,
                    "ticket_da_oferta": ticket(pid), "pdf": p.get("pdf"), "capa": p.get("capa")})
    return out


def bumps_para_baixar(t):
    """Os bumps já produzidos de uma oferta (bumps_prontos), para o cartão e o zip, cada um com "bump": o do 05-bumps.md
    casado pela pasta (mesmo id, ou o mesmo slug quando o número mudou), com "ptbr" quando o sidecar traz a tradução;
    pasta que não casa (rodada antiga) fica com bump None e ainda assim entra, pelo PDF e pela capa."""
    pasta = pasta_oferta(t)
    prontos = bumps_prontos(pasta)
    if not prontos: return []
    from construcao import bumps as B
    try: bs = B.com_ptbr(pasta)
    except Exception: bs = []
    por_id = dict((b.get("id"), b) for b in bs)
    por_slug = dict((b.get("slug"), b) for b in bs)
    for p in prontos:
        p["bump"] = por_id.get(p["id"]) or por_slug.get(re.sub(r"^\d+-", u"", p["id"]))
    return prontos


def copy_checkout_txt(b, ptbr=False):
    """A copy do checkout de um bump em texto, um campo por linha: no idioma da oferta (os campos do 05-bumps.md, ou o
    parágrafo corrido dos documentos antigos), para colar na plataforma; com ptbr, a tradução do sidecar, só para o
    operador ler. Sem copy nenhuma (ou sem a tradução, com ptbr): None."""
    from construcao import bumps as B
    if ptbr:
        tr = (b or {}).get("ptbr") or {}
        campos = [(u"Nome", tr.get("nome")), (u"Chamada", tr.get("chamada")), (u"Abertura", tr.get("abertura")),
                  (u"Parágrafo 1", tr.get("paragrafo_1")), (u"Parágrafo 2", tr.get("paragrafo_2")), (u"Fechamento", tr.get("fechamento"))]
        corrida = tr.get("copy_corrida")
        cab = [u"Order bump %s: %s" % ((b or {}).get("n", u"?"), tr.get("nome") or (b or {}).get("nome") or u""),
               u"Original: %s" % ((b or {}).get("nome") or u""),
               u"Tradução para o pt-BR, só para você ler: no checkout vai a copy no idioma da oferta."]
    else:
        c = (b or {}).get("copy") or {}
        campos = [(r, c.get(k)) for k, r in B.CAMPOS_COPY]
        corrida = (b or {}).get("copy_corrida")
        cab = [u"Order bump %s: %s" % ((b or {}).get("n", u"?"), (b or {}).get("nome") or u""),
               u"Preço: %s" % ((b or {}).get("preco") or u"não informado")]
    linhas = [u"%s: %s" % (r, v.strip()) for r, v in campos if (v or u"").strip()]
    corrida = (corrida or u"").replace(u"**", u"").replace(u"__", u"").replace(u"`", u"").strip()
    copia = [x for x in linhas if not x.startswith((u"Nome:", u"Preço:"))]   # o nome sozinho não é a copy
    if not copia and corrida: linhas.append(corrida); copia = [corrida]
    if not copia: return None
    return u"\n".join(cab + [u""] + linhas) + u"\n"


def estado_bumps(t, bump=None):
    """A produção dos order bumps de uma oferta, para o chip do cartão e da página: None quando nada foi pedido nem
    feito; senão {"estado", "texto", "ticket"}. Rodando: 'produzindo · passo N de M'; terminado: 'prontos (N)',
    N = as pastas com PDF em Bumps/. O `bump` é o ticket bump- já lido (derivados), para não ler de novo."""
    b = bump if bump is not None else ticket(id_derivado("bump-", t["id"]))
    prontos = len(bumps_prontos(pasta_oferta(t)))
    if not b:
        return {"estado": "prontos", "texto": u"prontos (%d)" % prontos, "curto": u"prontos (%d)" % prontos, "ticket": None} if prontos else None
    est = b.get("estado", "")
    tl = linha_do_tempo(b); n = len(tl) or 1
    feito = sum(1 for p in tl if p["estado"] in ("ok", "skip"))
    atual = next((p for p in tl if p["estado"] in ("run", "bad")), None)
    if est == "concluido":
        texto = u"prontos (%d)" % prontos
    elif est == "em_andamento":
        # 'passo N de M' como no cartão e na fila (_item_construcao): N = os passos já feitos; o aviso é o que roda agora
        texto = u"produzindo · passo %d de %d" % (feito, n) + ((u" · " + (atual["aviso"] or atual["nome"])) if atual else u"")
    elif est == "falhou":
        texto = u"falhou no passo %d de %d" % (b.get("passo", 0) + 1, n)
    else:
        texto = {"pendente": u"na fila", "pausado": u"segurado", "cancelado": u"cancelado"}.get(est, est)
        if prontos and est in ("pendente", "pausado"):
            texto += u" · já prontos (%d)" % prontos        # uma rodada nova na fila não esconde o que já foi feito
    curto = u" · ".join(texto.split(u" · ")[:2])          # o chip do cartão: sem o aviso do passo
    return {"estado": est, "texto": texto, "curto": curto, "ticket": b}
