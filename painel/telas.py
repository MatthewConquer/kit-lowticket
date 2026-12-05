# -*- coding: utf-8 -*-
"""As quatro telas do painel: início (caixa de entrada), garimpo, detalhe da concepção, detalhe da construção."""
import os, time
from painel import dados as D
from motor import config
from construcao import idiomas as I
from painel.ui import pagina, ic, e

# cartões de "Outras formas de modelar": o nome que viaja no formulário (n) e o idioma de saída
IDIOMAS_CONCEPCAO = (("latam", "es"), ("frances", "fr"), ("ingles", "en"))


def _tag_status(s):
    return u'<span class="tag %s"><i></i>%s</span>' % (e(s), u"adicionada manualmente" if s == "manual" else e(s))


def _tag_dias(en):
    """Há quantos dias a oferta tem anúncio no ar, na coleta da fonte do garimpo (o max_days: o anúncio mais antigo).
    0 ou vazio é anúncio sem data na fonte do garimpo, não "começou hoje": aí não sai tag."""
    try: n = int(en.get("dias") or 0)
    except (TypeError, ValueError): n = 0
    if n <= 0: return u""
    return (u'<span class="tag" title="dias com anúncio no ar na coleta da fonte do garimpo">%s%d %s rodando</span>'
            % (ic("clock"), n, u"dia" if n == 1 else u"dias"))


def _tags_status(en):
    """rodando/escalando e, ao lado, há quantos dias."""
    d = _tag_dias(en)
    return _tag_status(en.get("status", "")) + ((u" " + d) if d else u"")


def _nota(n):
    try: v = float(n)
    except Exception: v = 0
    cls = "hi" if v >= 8 else ("lo" if v < 7 else "")
    return u'<div class="nota %s">%s</div>' % (cls, e(n if n is not None else u"–"))


def _form(id_, acao, rotulo, cls="btn", extra="", confirmar=None, icone=None, palavra=None):
    """`palavra` troca o confirma simples por um que exige digitar aquela palavra (ação que destrói)."""
    return (u'<form class="inl" method="post" action="/acao"%s%s><input type="hidden" name="id" value="%s">%s%s'
            u'<button class="%s" name="acao" value="%s">%s%s</button></form>'
            % ((u' data-confirm="%s"' % e(confirmar)) if confirmar else "",
               (u' data-palavra="%s"' % e(palavra)) if palavra else "", e(id_),
               (u'<input type="hidden" name="palavra" value="">' if palavra else u""), extra, cls, acao,
               ic(icone) if icone else "", e(rotulo)))


def _item_concepcao(r):
    en = r["entrada"]; tri = r.get("triagem") or {}; dec = r.get("decisao") or {}
    from painel import pastas as P
    pst = P.pasta_de(r["id"]); etq = (u'<span class="tag info">%s %s</span>' % (ic("folder"), e(pst["nome"]))) if pst else u""
    if dec.get("tipo") == "aprovada": estado = u'<span class="tag br"><i></i>aprovada</span>'
    elif dec.get("tipo") == "descartada": estado = u'<span class="tag"><i></i>descartada</span>'
    elif r.get("aprovado_triagem"): estado = u'<span class="tag br">%s esperando você</span>' % ic("spark")
    else: estado = u'<span class="tag">reprovada na triagem</span>'
    capa = D.capa_concepcao(r)
    th = (u'<img class="th" loading="lazy" src="/arq/%s" alt="">' % e(D.rel(capa))) if capa else _nota(r.get("nota"))
    return (u'<a class="item" href="/concepcao/%s">%s<div class="grow"><div class="row" style="gap:8px">%s<div class="t">%s</div></div><div class="m">%s · %s · %d personas</div></div>'
            u'<div class="right row" style="gap:6px">%s%s</div></a>'
            % (e(r["id"]), th, _nota(r.get("nota")) if capa else "", e(en.get("titulo") or en["url"]), _tags_status(en), e(tri.get("nicho") or u"nicho não informado"),
               len(r.get("modelagens") or []), etq, estado))


def _card_concepcao(r):
    en = r["entrada"]; tri = r.get("triagem") or {}; dec = r.get("decisao") or {}
    capa = D.capa_concepcao(r)
    img = (u'<img loading="lazy" src="/arq/%s" alt="">' % e(D.rel(capa))) if capa else u'<div class="vazio">%s</div>' % ic("img")
    if dec.get("tipo") == "aprovada": fim = u'<span class="tag br"><i></i>aprovada</span>'
    elif dec.get("tipo") == "descartada": fim = u'<span class="tag"><i></i>descartada</span>'
    elif r.get("aprovado_triagem"): fim = u'<span class="tag br">%s esperando você</span>' % ic("spark")
    else: fim = u'<span class="tag">reprovada</span>'
    return (u'<a class="cardc" href="/concepcao/%s"><div class="thumb">%s%s%s</div><div class="b"><div class="t">%s</div><div class="m">%s</div>'
            u'<div class="f">%s<span class="right">%d personas</span></div></div></a>'
            % (e(r["id"]), img, _nota(r.get("nota")), u'<div class="tags">%s</div>' % _tags_status(en), e(en.get("titulo") or en["url"]), e(tri.get("nicho") or u""), fim, len(r.get("modelagens") or [])))


def _nomes_bumps_html(t):
    """Os bumps marcados de um bump-, numa linha: o nome em pt-BR (quando a oferta tem a tradução) e o original menor."""
    ns = D.nomes_bumps(t)
    if not ns: return u""
    um = lambda i, pt, orig: (u'%d. %s <small style="opacity:.7">(%s)</small>' % (i, e(pt), e(orig))) if pt and pt != orig else u"%d. %s" % (i, e(orig))
    return u'<div class="m" style="margin-top:2px">%s: %s</div>' % (
        u"%d bump%s" % (len(ns), u"" if len(ns) == 1 else u"s"), u" · ".join(um(i + 1, pt, orig) for i, (pt, orig) in enumerate(ns)))


def _item_construcao(t, dia_do_grupo=""):
    # `dia_do_grupo`: o dia em que este cartão está aparecendo. Quando não é o dia da própria oferta
    # (ela subiu por causa de um bump ou de um entregável produzido depois), o cartão diz quando ela
    # foi construída, senão uma oferta de setembro aparecendo em outubro parece erro da tela.
    tl = D.linha_do_tempo(t); n = len(tl) or 1; feito = sum(1 for p in tl if p["estado"] in ("ok", "skip"))
    atual = next((p for p in tl if p["estado"] in ("run", "bad")), None)
    est = t.get("estado", "")
    tag = {"em_andamento": u'<span class="tag br"><i></i>em andamento</span>', "falhou": u'<span class="tag bad"><i></i>falhou</span>',
           "concluido": u'<span class="tag rodando"><i></i>concluída</span>', "pendente": u'<span class="tag"><i></i>na fila</span>',
           "aguardando_humano": u'<span class="tag br">%s esperando resposta</span>' % ic("chat"),
           "aguardando_estilo": u'<span class="tag br">%s escolher estilos</span>' % ic("spark")}.get(est, u'<span class="tag">%s</span>' % e(est))
    cod = I.de_entrada(t["entrada"])
    if cod != "pt": tag = u'<span class="tag info"><i></i>%s</span> ' % e(I.dados(cod)["tag"]) + tag
    # o derivado (bump-, compl-...) na fila usa a pasta da oferta pronta: 'pronta para a sua verificação' era da oferta, não dele
    sub = (atual["aviso"] or atual["nome"]) if atual else ({"pendente": u"na fila, esperando vaga", "pausado": u"segurado"}.get(est)
                                                            or (u"pronta para a sua verificação" if D.construcao_pronta(t) else u"aguardando"))
    dia_dela = _dia_do_historico(t)
    if dia_do_grupo and dia_dela and dia_dela != dia_do_grupo:
        sub += u" · construída em %s" % _curta(dia_dela)
    capa = D.capa_construcao(t)
    th = (u'<img class="th" loading="lazy" src="/arq/%s" alt="">' % e(D.rel(capa))) if capa else (u'<div class="nota">%d<small style="font-size:11px;color:var(--mu)">/%d</small></div>' % (feito, n))
    return (u'<a class="item" href="/construcao/%s">%s'
            u'<div class="grow"><div class="t">%s</div>%s<div class="m">passo %d de %d · %s</div><div class="bar" style="margin-top:8px;max-width:420px"><i style="width:%d%%"></i></div></div><div class="right">%s</div></a>'
            % (e(t["id"]), th, e(D.rotulo_ticket(t)), _nomes_bumps_html(t), feito, n, e(sub), int(100 * feito / n), tag))


# ---------- 1. início ----------
DIAS = (u"segunda-feira", u"terça-feira", u"quarta-feira", u"quinta-feira", u"sexta-feira", u"sábado", u"domingo")
MESES = (u"janeiro", u"fevereiro", u"março", u"abril", u"maio", u"junho", u"julho", u"agosto",
         u"setembro", u"outubro", u"novembro", u"dezembro")


def _hoje_por_extenso():
    """O eyebrow da tela de entrada. Antes dizia o nome da marca, escrito tambem na barra lateral dois
    centímetros ao lado: a data é a única coisa que alguma vez se olha ali."""
    t = time.localtime()
    return u"%s, %d de %s" % (DIAS[t.tm_wday], t.tm_mday, MESES[t.tm_mon - 1])


# A ordem aqui e a ordem do destaque, e ela NAO e a quantidade: e o que esta travado. Uma pergunta de
# agente ganha de 62 concepcoes porque alguem esta parado esperando, e as concepcoes nao seguram nada.
ESPERA = ((u"perguntas", u"perguntas de agente", True),
          (u"bumps", u"order bumps para escolher", True),
          (u"estilos", u"estilos para escolher", True),
          (u"paginas", u"páginas para verificar", False),
          (u"concepcoes", u"concepções para aprovar", False))

# O tipo que tem casa propria NAO e copiado para ca: o numero dele na faixa leva direto para a casa.
# O desenho pede as duas coisas em frases seguidas ("a lista mostra aquele tipo, sem teto" e "os dois
# que tem casa ganham um botao ... EM VEZ de serem copiados"), e elas se contradizem; esta e a leitura
# que atende as duas: "sem teto" vale para os tipos que moram aqui, e os outros dois so tem o link.
# Alem de ser o que o desenho quer, evita a pagina mais lenta do painel: 62 _item_concepcao, cada um
# varrendo ate tres diretorios atras da capa.
CASA = {u"concepcoes": u"/garimpo?so=esperando", u"paginas": u"/construcoes"}


def _levantamentos():
    """Os cinco montes, cada um inteiro e sem teto. O contador do painel soma exatamente estes."""
    conc = []
    for lote in D.lotes()[:5]:
        conc += [r for r in D.registros(lote) if r.get("aprovado_triagem") and not r.get("decisao")]
    conc.sort(key=lambda r: -(r.get("nota") or 0))
    return {u"perguntas": [t for t in D.tickets() if t.get("estado") == "aguardando_humano"],
            u"bumps": list(D.bumps_a_escolher()),
            u"estilos": [t for t in D.tickets() if t.get("estado") == "aguardando_estilo"],
            u"paginas": [t for t in D.tickets("constr-") if D.construcao_pronta(t) and not D.fases_liberadas(D.derivados(t))],
            u"concepcoes": conc}


def inventario_de_espera():
    """Os cinco tipos de espera, na ordem de prioridade, com os itens inteiros.

    O numero e a lista da tela saem daqui, do mesmo lugar, e e por isso que nao podem mais discordar.
    """
    L = _levantamentos()
    return [{"chave": c, "rotulo": r, "n": len(L[c]), "itens": L[c], "trava": tr} for c, r, tr in ESPERA]


def _campo_resposta(id_):
    """Onde a pergunta de um passo `humano` é respondida, sem passar pelo celular.

    Grava pela mesma função que o bot usa (`motor/humano.py`), e sem o teto de 4000 caracteres do
    `telegram.avisar`: aqui cabe o que o dono quiser escrever. Até 10/11/2026 este lugar era um
    span morto dizendo "responda ao bot no Telegram"."""
    return (u'<form method="post" action="/acao" style="max-width:640px">'
            u'<input type="hidden" name="id" value="%s">'
            u'<textarea name="resposta" rows="3" style="width:100%%" '
            u'placeholder="aprovado, ou o que mudar"></textarea>'
            u'<div style="margin-top:8px"><button class="btn p big" name="acao" value="responder">'
            u'%s Responder</button></div></form>' % (e(id_), ic("chat")))


def _item_espera(chave, x):
    """Uma linha da lista, no molde que aquele tipo sempre teve."""
    if chave == u"perguntas":
        h = x.get("humano") or {}
        return (u'<a class="item" href="/construcao/%s"><div class="nota hi">%s</div><div class="grow"><div class="t">%s</div>'
                u'<div class="m">%s</div></div>'
                u'<div class="right"><span class="btn p">%s Responder</span></div></a>'
                % (e(x["id"]), ic("chat"), e((x.get("entrada") or {}).get("titulo") or x["id"]),
                   e((h.get("pergunta") or "")[:140]), ic("chat")))
    if chave == u"estilos":
        return (u'<a class="item" href="/estilos/%s"><div class="nota hi">%s</div><div class="grow"><div class="t">%s</div>'
                u'<div class="m">persona aprovada; falta escolher os estilos do entregável e dos mockups</div></div>'
                u'<div class="right"><span class="btn p">%s Escolher estilos</span></div></a>'
                % (e(x["id"]), ic("spark"), e(x["entrada"].get("titulo") or x["id"]), ic("spark")))
    if chave == u"paginas":
        return (u'<a class="item" href="/construcao/%s"><div class="nota hi">%s</div><div class="grow"><div class="t">%s</div>'
                u'<div class="m">página montada, esperando a sua verificação</div></div>'
                u'<div class="right"><span class="btn p">%s Verificar página</span></div></a>'
                % (e(x["id"]), ic("eye"), e(x["entrada"].get("titulo") or x["id"]), ic("eye")))
    if chave == u"bumps":
        r, raiz = x
        alvo = raiz or r
        return (u'<a class="item" href="/construcao/%s"><div class="nota hi">%s</div><div class="grow"><div class="t">%s</div>'
                u'<div class="m">order bumps refeitos na regra nova (os do concorrente e os 3 nossos), esperando a sua escolha</div></div>'
                u'<div class="right"><span class="btn p">%s Escolher os bumps</span></div></a>'
                % (e(alvo["id"]), ic("doc"), e(alvo["entrada"].get("titulo") or alvo["id"]), ic("doc")))
    return _item_concepcao(x)


def _destaque(inv):
    """O cartao de cima: a proxima coisa que vale fazer, e por que ela e a primeira."""
    travado = next((x for x in inv if x["n"] and x["trava"]), None)
    if travado:
        x = travado["itens"][0]
        c = travado["chave"]
        if c == u"perguntas":
            h = x.get("humano") or {}
            pq, nome = u"Um agente está parado esperando você", x["id"]
            porque = u"A construção fica onde está até a pergunta ser respondida."
            extra = e((h.get("pergunta") or u"")[:160])
            alvo, bot = u"/construcao/%s" % x["id"], u"Responder"
        elif c == u"bumps":
            r, raiz = x
            alvo_t = raiz or r
            pq, nome = u"Uma construção espera a sua escolha de order bumps", alvo_t["entrada"].get("titulo") or alvo_t["id"]
            porque, extra = u"Os bumps foram refeitos na regra nova; nada segue sem a escolha.", u""
            alvo, bot = u"/construcao/%s" % alvo_t["id"], u"Escolher os bumps"
        else:
            pq, nome = u"Uma construção não começa sem os estilos", x["entrada"].get("titulo") or x["id"]
            porque, extra = u"A persona está aprovada; falta o estilo do entregável e dos mockups.", u""
            alvo, bot = u"/estilos/%s" % x["id"], u"Escolher estilos"
        return (u'<div class="destaque"><div class="q"><p class="pq">%s</p><p class="qm"><span class="nm">%s</span> · %s%s</p></div>'
                u'<a class="btn p" href="%s">%s %s</a></div>'
                % (e(pq), e(nome), e(porque), (u"<br>%s" % extra) if extra else u"", alvo, ic("spark"), e(bot)))
    maior = max(inv, key=lambda x: x["n"])
    if not maior["n"]:
        return (u'<div class="destaque calmo"><div class="q"><p class="pq">Nada travado agora</p>'
                u'<p class="qm">Nenhum agente parado, nenhuma construção esperando você. Nada na lista também.</p></div></div>')
    return (u'<div class="destaque calmo"><div class="q"><p class="pq">Nada travado agora</p>'
            u'<p class="qm">Nenhuma construção está parada esperando você. O maior monte é <span class="nm">%d %s</span>, '
            u'e ele é fila, não urgência.</p></div><a class="btn" href="%s">%s Ver</a></div>'
            % (maior["n"], e(maior["rotulo"]), CASA.get(maior["chave"], u"/?tipo=%s" % maior["chave"]), ic("eye")))


def _faixa(inv, tipo):
    """Os cinco numeros, que sao tambem a navegacao. Zero fica apagado e nao clicavel: a ausencia
    tambem e informacao, e um link que leva a uma lista vazia e uma promessa falsa."""
    out = []
    for x in inv:
        num = u'<span class="num%s">%d</span><span class="rot">%s</span>' % (u"" if x["n"] else u" apagado", x["n"], e(x["rotulo"]))
        if x["n"]:
            casa = CASA.get(x["chave"])
            out.append(u'<a class="qt%s" href="%s">%s</a>'
                       % (u"" if casa else (u" aqui" if x["chave"] == tipo else u""),
                          casa or (u"/?tipo=%s" % x["chave"]), num))
        else:
            out.append(u'<span class="qt">%s</span>' % num)
    return u'<div class="faixa">%s</div>' % u"".join(out)


def inicio(tipo=u""):
    c = D.contadores()
    inv = inventario_de_espera()
    por_chave = {x["chave"]: x for x in inv}
    # um tipo com casa propria nunca e o escolhido, nem por padrao nem por ?tipo=: a lista dele e o
    # trabalho que /garimpo e /construcoes fazem melhor, e copiar para ca foi o problema que a tela tinha
    pedido = por_chave.get(tipo) if tipo not in CASA else None
    escolhido = pedido or next((x for x in inv if x["n"] and x["chave"] not in CASA), por_chave[u"perguntas"])
    esquerda = _destaque(inv) + _faixa(inv, escolhido["chave"])
    esquerda += u'<h2>%s %s <small style="font-weight:400;color:var(--mu);font-size:13px">%d de %d na tela</small></h2>' % (
        ic("spark"), e(escolhido["rotulo"][:1].upper() + escolhido["rotulo"][1:]), escolhido["n"], escolhido["n"])
    if escolhido["n"]:
        esquerda += u'<div class="list">%s</div>' % u"".join(_item_espera(escolhido["chave"], x) for x in escolhido["itens"])
    else:
        esquerda += u'<div class="empty">Nada desse tipo esperando você.</div>'
    hoje = time.strftime("%Y-%m-%d"); rs = D.registros(hoje); info = D.info_lote(hoje)
    ult = D.lotes()[0] if D.lotes() else None
    direita = u""
    try:
        from painel import tela_contas
        direita += tela_contas.CSS + tela_contas.bloco_inicio().replace(u"<h2>", u'<h2 style="margin-top:0">', 1)
    except Exception as ex:
        direita += u'<p class="sub">contas: %s</p>' % e(str(ex)[:120])
    if rs or info:
        direita += u'<h2>%s Garimpo de hoje</h2><div class="kpis" style="grid-template-columns:1fr 1fr"><div class="kpi"><b>%d</b><span>na fila</span></div><div class="kpi"><b>%d</b><span>avaliadas</span></div><div class="kpi"><b>%d</b><span>com potencial</span></div><div class="kpi"><b>%d</b><span>aprovadas</span></div></div><p style="margin-top:10px"><a href="/garimpo/%s">ver o lote de hoje</a></p>' % (
            ic("pick"), len(info.get("ids", [])), len(rs), sum(1 for r in rs if r.get("aprovado_triagem")), sum(1 for r in rs if (r.get("decisao") or {}).get("tipo") == "aprovada"), hoje)
    elif ult:
        direita += u'<h2 style="margin-top:0">%s Garimpo</h2><p class="sub">Nenhum lote hoje ainda. Último: <a href="/garimpo/%s">%s</a>.</p>' % (ic("pick"), ult, ult)
    andamento = [t for t in D.tickets() if not t.get("lote") and t.get("estado") in ("em_andamento", "pendente", "falhou", "aguardando_humano") and t["id"] != "teste-1"]
    # os rbump- na fila são dezenas de uma vez (manutencao/refazer_bumps.py): uma linha só, e a fila tem a lista
    na_fila_rb = [t for t in andamento if D.eh_refazer(t["id"]) and t.get("estado") == "pendente"]
    na_fila_tb = [t for t in andamento if D.eh_traduzir_bumps(t["id"]) and t.get("estado") == "pendente"]
    andamento = [t for t in andamento if t not in na_fila_rb and t not in na_fila_tb]
    if andamento or na_fila_rb or na_fila_tb:
        direita += u'<h2>%s Construções</h2><div class="list">%s%s%s</div>' % (ic("build"), u"".join(_item_construcao(t) for t in andamento),
            (u'<a class="item" href="/fila"><div class="nota">%d</div><div class="grow"><div class="t">order bumps para refazer na regra nova</div>'
             u'<div class="m">na fila, com prioridade baixa: um por vez, depois das construções</div></div></a>' % len(na_fila_rb)) if na_fila_rb else u"",
            (u'<a class="item" href="/fila"><div class="nota">%d</div><div class="grow"><div class="t">order bumps para traduzir para o pt-BR (só para você ler)</div>'
             u'<div class="m">na fila, com prioridade baixa: um por vez</div></div></a>' % len(na_fila_tb)) if na_fila_tb else u"")
    corpo = u'<div class="grid2"><div>%s</div><div class="lado">%s</div></div>' % (esquerda, direita)
    total = sum(x["n"] for x in inv)
    return pagina(u"O que espera você", corpo, "inbox", c, olho=_hoje_por_extenso(), realce=u"espera",
                  sub=(u"%d coisas esperando você" % total) if total else u"Tudo em dia.")


# ---------- 2. garimpo ----------
def garimpo(lote=None, filtros=None):
    f = filtros or {}
    ls = D.lotes()
    if not ls: return pagina(u"Garimpo", u'<div class="empty">Nenhum lote ainda. O garimpo roda todo dia às 00:30.</div>', "garimpo", D.contadores())
    lote = lote or ls[0]
    rs = D.registros(lote)
    status = f.get("status", ""); nmin = f.get("nota", ""); so = f.get("so", "")
    if status: rs = [r for r in rs if r["entrada"].get("status") == status]
    if nmin:
        try: rs = [r for r in rs if (r.get("nota") or 0) >= float(nmin)]
        except Exception: pass
    if so == "esperando": rs = [r for r in rs if r.get("aprovado_triagem") and not r.get("decisao")]
    elif so == "aprovadas": rs = [r for r in rs if (r.get("decisao") or {}).get("tipo") == "aprovada"]
    elif so == "reprovadas": rs = [r for r in rs if not r.get("aprovado_triagem")]
    rs.sort(key=lambda r: (not r.get("aprovado_triagem"), -(r.get("nota") or 0)))
    opts = u"".join(u'<option value="%s"%s>%s</option>' % (l, " selected" if l == lote else "", l) for l in ls)
    sel = lambda nome, vals, atual: u'<select name="%s" onchange="this.form.submit()">%s</select>' % (nome, u"".join(u'<option value="%s"%s>%s</option>' % (v, " selected" if v == atual else "", r) for v, r in vals))
    filtros_html = (u'<form class="filters" method="get" action="/garimpo"><select name="lote" onchange="this.form.submit()">%s</select>%s%s%s</form>' % (
        opts, sel("status", [("", u"todos os status"), ("escalando", "escalando"), ("rodando", "rodando"), ("manual", u"adicionadas manualmente")], status),
        sel("nota", [("", u"qualquer nota"), ("7", u"nota 7+"), ("8", u"nota 8+"), ("9", u"nota 9+")], nmin),
        sel("so", [("", u"todas"), ("esperando", u"esperando você"), ("aprovadas", u"aprovadas"), ("reprovadas", u"reprovadas na triagem")], so)))
    info = D.info_lote(lote); todos = D.registros(lote)
    sub = u"%d avaliadas de %d · %d com potencial · %d aprovadas" % (len(todos), len(info.get("ids", [])) or len(todos), sum(1 for r in todos if r.get("aprovado_triagem")), sum(1 for r in todos if (r.get("decisao") or {}).get("tipo") == "aprovada"))
    corpo = filtros_html + ((u'<div class="cards">%s</div>' % u"".join(_card_concepcao(r) for r in rs)) if rs else u'<div class="empty">Nada com esses filtros.</div>')
    return pagina(u"Garimpo %s" % lote, corpo, "garimpo", D.contadores(), sub=sub)


# ---------- 3. concepção ----------
def _aprovacoes(r):
    ap = r.get("aprovacoes")
    if ap is None:
        dec = r.get("decisao") or {}
        ap = [dict(dec, persona=dec.get("modelagem"))] if dec.get("ticket") else []
    return ap


def _aprovavel(r, m):
    """O cartão aceita aprovação: não foi aprovado, não foi descartado e a concepção não foi descartada."""
    n = m.get("n")
    return (not next((x for x in _aprovacoes(r) if str(x.get("persona")) == str(n)), None)
            and (r.get("decisao") or {}).get("tipo") != "descartada"
            and n not in (r.get("ideias_descartadas") or []))


def _persona(r, m):
    n = m.get("n"); desc = n in (r.get("ideias_descartadas") or []); dec = r.get("decisao") or {}
    minha = next((x for x in _aprovacoes(r) if str(x.get("persona")) == str(n)), None)
    rank = m.get("rank") or u""; top = "minha nº 1" in str(rank).lower() or "nº 1" in str(rank)
    campos = [(u"Quem compra", "quem_compra"), (u"Muda no entregável", "o_que_muda_no_entregavel"),
              (u"Volume", "volume"), (u"Dor", "dor"), (u"Mecanismo", "traducao_mecanismo"),
              (u"Bônus natural", "bonus_natural"), (u"Linguagem", "ajuste_linguagem"), (u"Vantagem", "vantagem"),
              (u"Persona", "persona"), (u"Substrato", "substrato"), (u"Formato", "formato"), (u"Preço", "preco")]
    def fmt(v):
        if isinstance(v, dict): return u"; ".join(u"%s: %s" % (k, fmt(x)) for k, x in v.items())
        if isinstance(v, list): return u"; ".join(fmt(x) for x in v)
        return u"" if v is None else str(v)
    # a troca do slot vem primeiro: e a evidencia de que isto e modelagem e nao recorte do publico
    # do concorrente, e e a linha que o operador precisa ler antes da headline bonita
    troca = (u'<dt>Troca</dt><dd>%s: %s \u2192 %s</dd>' % (e(fmt(m.get("slot"))), e(fmt(m.get("valor_original"))), e(fmt(m.get("valor_novo"))))
             if m.get("slot") and m.get("valor_novo") else u"")
    dl = troca + u"".join(u"<dt>%s</dt><dd class=\"%s\">%s</dd>" % (rot, "vol" if k == "volume" else "", e(fmt(m.get(k)))) for rot, k in campos if m.get(k))
    fraco = (u'<dl><dt>Ponto fraco</dt><dd class="fraco">%s</dd></dl>' % e(fmt(m.get("ponto_fraco")))) if m.get("ponto_fraco") else u""
    acts = u""
    if minha:
        tk = D.ticket(minha["ticket"]) or {}
        acts = (u'<span class="tag br">%s aprovada</span> <a class="btn q" href="/construcao/%s">%s</a>' % (ic("check"), e(minha["ticket"]), e(u"escolher estilos" if tk.get("estado") == "aguardando_estilo" else u"ver construção")))
        if tk.get("estado") in ("aguardando_estilo", "pendente"):
            acts += _form(r["id"], "reabrir", u"Cancelar", "btn q", u'<input type="hidden" name="n" value="%s">' % e(n), confirmar=u"Cancelar a aprovação desta persona?")
    elif dec.get("tipo") == "descartada":
        acts = u""
    elif not desc:
        acts = (u'<label class="jntr"><input type="checkbox" name="n" value="%s" form="flote" onchange="lote()"> juntar</label>' % e(n)
                + _form(r["id"], "aprovar", u"Aprovar esta persona" if str(n).isdigit() else u"Aprovar e modelar assim", "btn p", u'<input type="hidden" name="n" value="%s">' % e(n), icone="check")
                + _form(r["id"], "descartar_ideia", u"Descartar", "btn q", u'<input type="hidden" name="n" value="%s">' % e(n)))
    else:
        acts = u'<span class="tag">descartada</span>'
    titulo = (u"Persona %s" % n) if str(n).isdigit() else (rank or str(n))   # os cartões de idioma se chamam LATAM, FRANCÊS, INGLÊS
    return (u'<div class="persona%s%s"><div class="rk">%s%s</div><div class="hl">%s</div><div style="color:var(--mu);font-size:13px">%s</div><dl>%s</dl>%s<div class="acts">%s</div></div>'
            % (" top" if top else "", " off" if desc else "", e(titulo), (u" · " + e(rank)) if (rank and rank != titulo) else "", e(fmt(m.get("headline")) or fmt(m.get("nome"))), e(fmt(m.get("nome"))) if m.get("headline") else "", dl, fraco, acts))


def _cartao_idioma(r, n, cod):
    """Um cartão de 'Outras formas de modelar': a oferta do concorrente levada para outro idioma.

    Usa o mesmo desenho das personas, então um idioma já aprovado vira link para a construção.
    """
    d = I.dados(cod)
    return _persona(r, {"n": n, "rank": d["tag"], "nome": d["rotulo"], "headline": r["entrada"].get("titulo", ""),
                        "quem_compra": u"a mesma persona do concorrente, no mercado %s (%s como referência)" % (d["mercado"], d["pais"]),
                        "traducao_mecanismo": u"oferta idêntica traduzida: headline e subheadline fiéis, demais blocos com frases reescritas",
                        "ponto_fraco": u"regras: mockups de outra família do arsenal, entregável em outro estilo do cofre, bônus novos (não os dele), nunca copiado do concorrente",
                        "vantagem": u"mesmo produto, outro idioma e outro leilão",
                        "preco": u"%s no básico e %s no completo, em %s" % (D.preco_idioma(d, d["preco_basico"]), D.preco_idioma(d, d["preco_completo"]), d["moeda"])})


def concepcao(id_):
    r = D.registro(id_)
    if not r: return None
    en = r["entrada"]; tri = r.get("triagem") or {}; dec = r.get("decisao") or {}
    anun = u", ".join(en.get("anunciantes") or [])
    sinais = u"%s <span class=\"tag\">score %s</span>%s" % (
        _tags_status(en), e(en.get("score")),
        (u" <span class=\"tag\">%s</span>" % e(anun[:60])) if anun else u"")
    cab = (u'<div class="head">%s<div class="grow"><div class="row">%s</div><p style="margin:8px 0 4px">%s</p>'
           u'<p style="color:var(--mu);margin:0;font-size:13.5px">%s / %s · preço deles: %s</p><p style="margin:8px 0 0"><a href="%s" target="_blank" rel="noopener">%s página do concorrente</a></p></div></div>'
           % (_nota(r.get("nota")), sinais, e(tri.get("motivo")), e(tri.get("nicho")), e(tri.get("subnicho")), e(tri.get("preco")), e(en["url"]), ic("ext")))
    # pasta do operador
    from painel import pastas as P
    pst = P.pasta_de(id_); todas = P.pastas()
    ops = u"".join(u'<option value="%s"%s>%s (%d)</option>' % (e(x["id"]), u" selected" if pst and x["id"] == pst["id"] else u"", e(x["nome"]), x["n"]) for x in todas)
    cab += (u'<form method="post" action="/acao" class="row" style="gap:8px;margin:6px 0 10px"><input type="hidden" name="id" value="%s">%s'
            u'<label class="sub" style="margin:0">Pasta <select name="pasta" onchange="this.form.nova.style.display=this.value==\'__nova__\'?\'\':\'none\'" style="background:var(--s1);border:1px solid var(--line);color:var(--tx);padding:7px 10px;border-radius:var(--r2);font-family:inherit">'
            u'<option value="">nenhuma</option>%s<option value="__nova__">+ nova pasta...</option></select></label>'
            u'<input type="text" name="nova" placeholder="nome da pasta nova" style="display:none;background:var(--s1);border:1px solid var(--line);color:var(--tx);padding:7px 10px;border-radius:var(--r2);font-family:inherit">'
            u'<button class="btn q" name="acao" value="pasta_guardar">%s Guardar</button>%s</form>'
            % (e(id_), ic("folder"), ops, ic("check"), (u'<span class="sub" style="margin:0">está em <a href="/pastas#%s">%s</a></span>' % (e(pst["id"]), e(pst["nome"]))) if pst else u""))
    aps = _aprovacoes(r)
    if aps:
        cab += u'<div class="dec">%s %d persona%s aprovada%s: %s. Você pode aprovar outras personas desta concepção.</div>' % (
            ic("check"), len(aps), "s" if len(aps) > 1 else "", "s" if len(aps) > 1 else "",
            u", ".join(u"persona %s (<a href=\"/construcao/%s\">construção</a>)" % (e(x.get("persona")), e(x.get("ticket"))) for x in aps))
    elif dec.get("tipo") == "descartada":
        cab += u'<div class="dec no">%s Concepção descartada em %s <span class="right">%s</span></div>' % (ic("x"), e(dec.get("quando")), _form(id_, "reabrir", u"Reabrir", "btn q"))
    # imagens do concorrente: pasta imagens/ (garimpo) ou 00-origem/imagens (construção)
    pasta = r.get("pasta", "")
    imgs = D.imagens(os.path.join(pasta, "imagens")) or D.imagens(os.path.join(pasta, "00-origem", "imagens"))
    if not imgs and dec.get("ticket"):
        tk = D.ticket(dec["ticket"])
        if tk: imgs = D.imagens(os.path.join(D.pasta_oferta(tk), "00-origem", "imagens"))
    gal = (u'<div class="gal">%s</div>' % u"".join(u'<a href="/arq/%s" target="_blank"><img loading="lazy" src="/arq/%s" alt=""><div class="cap">%s</div></a>' % (e(D.rel(p)), e(D.rel(p)), e(os.path.basename(p))) for p in imgs)) if imgs else u'<div class="empty">As imagens da página do concorrente ainda não foram baixadas para esta concepção.</div>'
    personas = (u'<div class="personas">%s</div>' % u"".join(_persona(r, m) for m in r.get("modelagens") or [])) if r.get("modelagens") else u'<div class="empty">Sem personas: a triagem reprovou esta concepção.</div>'
    if r.get("aprovado_triagem") and dec.get("tipo") != "descartada":
        personas += u'<h3 style="margin:18px 0 8px">%s Outras formas de modelar</h3><div class="personas">%s</div>' % (
            ic("spark"), u"".join(_cartao_idioma(r, n, cod) for n, cod in IDIOMAS_CONCEPCAO))
    if any(_aprovavel(r, m) for m in (r.get("modelagens") or [])) or (
            r.get("aprovado_triagem") and dec.get("tipo") != "descartada"
            and any(_aprovavel(r, {"n": nn}) for nn, _c in IDIOMAS_CONCEPCAO)):
        # as caixas vivem nos cartoes e apontam para cá por form="flote": formulário não aninha em HTML
        personas += (u'<style>.jntr{display:inline-flex;align-items:center;gap:6px;color:var(--mu);font-size:12.5px;'
                     u'margin-right:8px;cursor:pointer}.jntr input{accent-color:var(--br)}'
                     u'#barralote{position:sticky;bottom:0;margin-top:14px;padding:12px 14px;background:var(--s2);'
                     u'border:1px solid var(--br);border-radius:var(--r2);display:none;align-items:center;gap:12px}</style>'
                     u'<form id="flote" method="post" action="/acao"><input type="hidden" name="id" value="%s">'
                     u'<div id="barralote"><span class="grow" id="lotetxt"></span>'
                     u'<button class="btn p" name="acao" value="aprovar_lote">%s Aprovar as marcadas e escolher os estilos juntas</button>'
                     u'</div></form>'
                     u'<script>function lote(){var c=document.querySelectorAll("input[form=flote][name=n]:checked").length;'
                     u'var b=document.getElementById("barralote");b.style.display=c?"flex":"none";'
                     u'document.getElementById("lotetxt").textContent=c+(c==1?" modelagem marcada":" modelagens marcadas");}</script>'
                     % (e(id_), ic("check")))
    if r.get("aprovado_triagem") and not aps and dec.get("tipo") != "descartada":
        personas += u'<p style="margin-top:14px">%s</p>' % _form(id_, "descartar", u"Descartar a concepção inteira", "btn d", confirmar=u"Descartar esta concepção?", icone="x")
    tabs = (u'<div><div class="tabs"><button class="tab on" data-tab="personas">Personas</button><button class="tab" data-tab="concorrente">Concorrente</button><button class="tab" data-tab="triagem">Triagem</button><button class="tab" data-tab="tabelas">Tabelas</button></div>'
            u'<div class="pane on" data-pane="personas">%s</div><div class="pane" data-pane="concorrente">%s</div>'
            u'<div class="pane md" data-pane="triagem" data-md>%s</div><div class="pane md" data-pane="tabelas" data-md>%s</div></div>'
            % (personas, gal, e(r.get("triagem_md")), e(r.get("tabelas_md"))))
    volta = u'<p><a href="/garimpo/%s">%s lote %s</a></p>' % (id_[:10], ic("back"), id_[:10])
    capa = D.capa_concepcao(r)
    lado = (u'<a href="%s" target="_blank" rel="noopener"><img class="capa" src="/arq/%s" alt=""></a><p class="sub" style="margin-top:8px">a página do concorrente, como ele mostra a oferta</p>' % (e(en["url"]), e(D.rel(capa)))) if capa else u'<div class="empty">Sem imagem do concorrente ainda.</div>'
    topo = u'<div class="grid2"><div>%s</div><div class="lado">%s</div></div>' % (cab, lado)
    return pagina(en.get("titulo") or en["url"], volta + topo + tabs, "garimpo", D.contadores())


def _cartao_virar_oferta(t, pronta):
    """Cartão 'Promover a oferta': um botão por order bump JÁ PRODUZIDO desta oferta.

    Só bump pronto aparece, que é pasta com PDF: candidato que ficou no docs/05-bumps.md nunca foi
    produzido e não é promovível. A tese de por que ele venderia sozinho fica ao lado do botão, porque é
    o que o operador lê para decidir, e o sistema não decide isso por ele: termo de busca não existe
    como campo em lugar nenhum, então não há trava de canibalização possível. Planilha aparece com o
    motivo e sem botão. O título que a oferta vai ter aparece antes do clique, porque ela entra direto na
    fila: a tela de estilos era onde o operador conferia a headline sintetizada, e ela não para mais lá.
    """
    if not D.eh_raiz(t["id"]): return u""
    from construcao import oferta_do_bump as P
    en = t.get("entrada") or {}
    bs = D.bumps_que_viram_oferta(t)
    if not bs: return u""
    alvo_n, unidade, _fonte = P.alvo(D.pasta_oferta(t), en.get("titulo") or u"")
    linhas = []
    for b in bs:
        rot = b["nome"] + ((u" · " + b["preco"]) if b["preco"] else u"")
        if b["ticket_da_oferta"]:
            acao = (u'<a class="btn" href="/construcao/%s">%s %s, passo %s</a>'
                    % (e(b["ticket_da_oferta"]["id"]), ic("ext"), e(b["ticket_da_oferta"].get("estado") or u""),
                       e(b["ticket_da_oferta"].get("passo", 0))))
        elif b["planilha"]:
            acao = u'<span class="btn q" style="opacity:.55">planilha, não vira oferta por aqui</span>'
        elif not pronta or not alvo_n:
            acao = u'<span class="btn q" style="opacity:.55">%s virar oferta</span>' % ic("spark")
        else:
            acao = _form(t["id"], "virar_oferta", u"Virar oferta", "btn p",
                         u'<input type="hidden" name="bump" value="%s">' % e(b["id"]),
                         confirmar=u"Transformar %s em oferta, com promessa de %s %s? Ela entra como oferta normal, com os estilos e o ticket desta, e vai direto para a fila como: %s"
                                   % (b["nome"], alvo_n, unidade, P.headline(b["nome"], alvo_n)), icone="spark")
        if b["tese"]:
            tese = e(b["tese"])
        else:
            tese = u"este bump não tem tese de vender sozinho escrita no documento"
            if b.get("descricao"):
                tese += u", e o que ele é está só na descrição: %s" % e(b["descricao"])
        titulo = (u'<p class="sub" style="margin:2px 0 0">vai entrar como: <b>%s</b></p>'
                  % e(P.headline(b["nome"], alvo_n))) if alvo_n else u""
        linhas.append(u'<div class="row" style="gap:8px;align-items:flex-start;margin-top:8px">'
                      u'<div class="grow"><b>%s</b><p class="sub" style="margin:2px 0 0">%s</p>'
                      u'<p class="sub" style="margin:2px 0 0">o bump entrega %s; esta oferta entrega %s</p>%s</div>%s</div>'
                      % (e(rot), tese, e(str(b["paginas"])),
                         (u"%s %s" % (e(str(alvo_n)), e(unidade))) if alvo_n else u"?", titulo, acao))
    txt = (u"o order bump que validou no checkout vira oferta própria, com o entregável crescendo até o que esta oferta entrega"
           if pronta else u"disponível depois que a página desta oferta ficar pronta")
    alvo_txt = ((u" · alvo: %s %s" % (e(str(alvo_n)), e(unidade))) if alvo_n
                else u" · não consegui ler quantas peças esta oferta entrega")
    return (u'<div class="card" style="margin-bottom:16px"><h3 style="margin:0">%s Virar oferta</h3>'
            u'<p class="sub" style="margin:4px 0 10px">%s%s</p>%s</div>'
            % (ic("spark"), e(txt), alvo_txt, u"".join(linhas)))


def _concepcao_upsell(pasta):
    """O CONCEPCAO-<produto>.md que a fase escreveu, se já existe."""
    # "CONCEPCAO" e não "CONCEPCAO-": o fluxo escreve Upsell/CONCEPCAO.md, sem o nome do produto,
    # e com o hífen o link nunca aparecia. O nome com produto continua valendo se alguém renomear.
    d = os.path.join(pasta, "Upsell")
    try: nomes = sorted(n for n in os.listdir(d) if n.startswith("CONCEPCAO") and n.endswith(".md"))
    except OSError: return None
    return os.path.join(d, nomes[0]) if nomes else None


def _bloco_upsell(t, pasta, pronta):
    """O upsell em app na tela da oferta: o estado do ticket, o documento, ou o formulário.

    É aqui que o dono seleciona a dedo a oferta que vai ter upsell (decisão dele, 09/11/2026). Os
    quatro campos são o que nenhuma leitura do repositório deduz; o resto o {oferta_dir} já entrega
    ao agente. Formulário e não passo `humano` porque o telegram.avisar corta em 4000 caracteres e o
    painel não tem campo de resposta para um passo humano."""
    from construcao import upsell as UP
    app = D.ticket(D.id_derivado(UP.PREFIXO, t["id"]))
    if app:
        fora = u'<a class="btn" href="/construcao/%s">%s Upsell em app: %s, passo %s</a>' % (
            e(app["id"]), ic("spark"), e(_curto(app.get("estado"))), e(app.get("passo", 0)))
        fora += u'<a class="btn" href="/upsell/%s">%s Editar a página do app</a>' % (e(app["id"]), ic("img"))
        doc = _concepcao_upsell(pasta)
        if doc:
            fora += u'<a class="btn" href="/arq/%s" target="_blank">%s %s</a>' % (
                e(D.rel(doc)), ic("doc"), e(os.path.basename(doc)))
        return fora
    if not pronta:
        return u'<span class="btn q" style="opacity:.55">%s Upsell em app (depois da página)</span>' % ic("spark")
    chips = u"".join(
        u'<button type="button" class="btn q" style="font-size:12px" data-b="%s" '
        u'onclick="document.getElementById(\'app_faz\').value=this.dataset.b">%s</button>' % (e(b), e(b))
        for b in UP.bumps_sugeridos(t))
    sug = (u'<div class="sub" style="margin:4px 0 8px">bumps desta oferta, para começar de um deles: %s</div>'
           % chips) if chips else u""
    # o mercado da oferta já vem marcado: a oferta em francês com BR fixo mandaria o passo das
    # normas pesquisar o CFMV por três horas para um produto que vai ser vendido na França
    atual = UP.mercados({}, t)[0]
    caixa = lambda m: u'<label><input type="checkbox" name="mercados" value="%s"%s> %s</label> ' % (
        m, u" checked" if m == atual else u"", m)
    return (
        u'<details class="upsell"><summary class="btn">%s Projetar upsell em app</summary>'
        u'<form method="post" action="/acao" style="margin-top:10px;max-width:640px">'
        u'<input type="hidden" name="id" value="%s">'
        u'<label class="sub"><b>O que o app faz</b>, em uma linha: "o &lt;profissional&gt; informa X, clica e recebe Y"</label>'
        u'%s'
        u'<textarea id="app_faz" name="app_faz" rows="2" style="width:100%%" '
        u'placeholder="o produtor marca o que viu no pomar, clica e recebe o laudo pronto para entregar ao dono"></textarea>'
        u'<div class="sub" style="margin:10px 0 4px"><b>Mercados da v1</b></div>'
        u'%s%s%s%s'
        u'<div class="sub" style="margin:10px 0 4px"><b>Regras fixas</b>: o que o sistema nunca pode fazer</div>'
        u'<textarea name="regras_fixas" rows="2" style="width:100%%" '
        u'placeholder="nunca sugerir diagnóstico"></textarea>'
        u'<div class="sub" style="margin:10px 0 4px"><b>Forma de venda</b></div>'
        u'<label><input type="radio" name="forma_venda" value="pagamento único" checked> pagamento único</label> '
        u'<label><input type="radio" name="forma_venda" value="assinatura"> assinatura</label>'
        u'<div style="margin-top:12px"><button class="btn p" name="acao" value="projetar_upsell">%s Começar</button></div>'
        u'</form></details>' % (ic("spark"), e(t["id"]), sug,
                                caixa(u"BR"), caixa(u"LATAM"), caixa(u"EN"), caixa(u"FR"), ic("play")))


def _grupo(rotulo, sub, botoes, cls=u""):
    u"""Um grupo de acoes: rotulo com coluna propria a esquerda, botoes a direita.

    A largura do rotulo esta no CSS (.gp2), nao no conteudo. Era essa coluna que faltava: o bloco "Levar
    para outro idioma" dividia uma linha flex com os tres botoes de idioma, o texto colapsava para uns 30px
    e saia uma palavra por linha (visto em 1440 de largura, 07/11/2026). Grupo sem botao nenhum nao aparece.
    """
    botoes = u"".join(b for b in botoes if b)
    if not botoes: return u""
    return (u'<div class="gp2%s"><div class="lbl"><b>%s</b><span>%s</span></div><div class="bts">%s</div></div>'
            % (cls, e(rotulo), e(sub), botoes))


# o estado do ticket na tela: o arquivo guarda "concluido", o operador le "pronta"
CURTO = {"concluido": u"pronta", "em_andamento": u"em andamento", "pendente": u"na fila",
         "falhou": u"falhou", "pausado": u"pausada", "cancelado": u"cancelada",
         "aguardando_estilo": u"esperando os estilos", "aguardando_humano": u"esperando você"}


def _curto(estado):
    return CURTO.get(estado or u"", estado or u"")


def _grupo_idiomas(t, pronta):
    u"""O grupo "Levar para": um botao por idioma que esta oferta ainda nao tem, e link para os que ja tem.

    Devolve (html, quantos idiomas ela ja tem), porque esse numero tambem entra na faixa. O idioma dela
    nunca aparece como botao. So a oferta leva para outro idioma: num derivado o servidor recusa o pedido,
    entao o grupo nao sai.
    """
    if not D.eh_raiz(t["id"]): return u"", 0
    cod = I.de_entrada(t["entrada"]); vs = D.versoes(t); botoes = []
    quantos = sum(1 for v in vs.values() if v)          # o idioma da propria oferta conta: ela existe nele
    for d in I.outros(cod):
        feito = vs.get(d["codigo"])
        if feito:
            botoes.append(u'<a class="btn" href="/construcao/%s">%s %s: %s</a>'
                          % (e(feito["id"]), ic("check"), e(d["tag"]), e(_curto(feito.get("estado")))))
        elif not pronta:
            botoes.append(u'<span class="btn q" style="opacity:.55">%s %s</span>' % (ic("ext"), e(d["rotulo"])))
        else:
            botoes.append(_form(t["id"], "levar_idioma", d["rotulo"], "btn", u'<input type="hidden" name="idioma" value="%s">' % e(d["codigo"]),
                                confirmar=u"%s: começar agora? Consome a barra do Codex." % d["rotulo"], icone="ext"))
    sub = (u"a página e as 30 primeiras do entregável no novo idioma, em construção própria"
           if pronta else u"disponível depois que a página desta oferta ficar pronta")
    return _grupo(u"Levar para", sub, botoes), quantos


def _levou(t):
    u"""Quanto tempo a construcao levou, do inicio do primeiro passo ao fim do ultimo que terminou."""
    h = [x for x in (t.get("historico") or []) if x.get("inicio") and x.get("fim")]
    if not h: return u""
    import datetime
    f = "%Y-%m-%d %H:%M:%S"
    try:
        a = datetime.datetime.strptime(h[0]["inicio"], f); b = datetime.datetime.strptime(h[-1]["fim"], f)
    except (ValueError, TypeError):
        return u""
    seg = int((b - a).total_seconds())
    if seg < 0: return u""
    if seg < 60: return u"%d s" % seg
    if seg < 3600: return u"%d min" % (seg // 60)
    return u"%d h %02d min" % (seg // 3600, (seg % 3600) // 60)


def _qt(n, rotulo):
    u"""Um numero da faixa, no mesmo molde do Inicio: zero sai apagado."""
    return (u'<span class="qt"><span class="num%s">%d</span><span class="rot">%s</span></span>'
            % (u"" if n else u" apagado", n, e(rotulo)))


def _copy_bump(b):
    """A copy do checkout do bump, para o operador escolher vendo a caixa como o cliente vai ver: a chamada da caixa de
    seleção, o nome e o preço (quando a copy traz outro que o do cabeçalho) e os dois parágrafos. Documento de antes do
    molde de sete campos mostra a copy corrida; sem copy nenhuma, nada."""
    c = b.get("copy") or {}
    est = u"margin-top:4px;font-size:13px;line-height:1.4"
    if any(c.values()):
        out = u""
        if c.get("chamada"):
            out += u'<div class="m" style="%s;font-weight:700">☐ %s</div>' % (est, e(c["chamada"]))
        outro = [x for x, d in ((c.get("nome"), b.get("nome")), (c.get("preco"), b.get("preco"))) if x and x != d]
        if outro:
            out += u'<div class="m" style="%s">%s</div>' % (est, e(u" · ".join(outro)))
        for k in ("paragrafo1", "paragrafo2"):
            if c.get(k): out += u'<div class="m" style="%s;opacity:.85">%s</div>' % (est, e(c[k]))
        return out
    corrida = (b.get("copy_corrida") or u"").replace(u"**", u"").replace(u"__", u"").replace(u"`", u"").strip()
    return (u'<div class="m" style="%s;opacity:.85">%s</div>' % (est, e(corrida))) if corrida else u""


def _item_bump(b, pasta=None):
    """Uma caixa de seleção, sempre DESMARCADA (decisão do operador, 28/09/2026: ele escolhe um a um, os do
    concorrente e os nossos): o nosso nome e o nosso preço, a copy do checkout dele (_copy_bump) e, só quando o
    produzir-bumps já fez, a miniatura da capa 1:1 (Bumps/<pasta>/capa.*; candidato não tem imagem, decisão de
    29/09/2026); embaixo, discreto, o original dele quando houver."""
    dele = b.get("dele") or {}
    extra = u""
    if dele:
        from construcao import bumps as B
        arqs = u" e ".join(a.split(u"-")[0] for a in dele.get("checkouts") or [] if a)
        if dele.get("confianca") == u"operador":        # sem arquivo de checkout: veio do que o operador viu no dele
            arqs = u"informado por você" + (u" · “%s”" % dele["chamada"] if dele.get("chamada") else u"")
        extra = u'<div class="m" style="opacity:.75">dele: “%s” %s%s</div>' % (
            e(dele.get("nome") or u""), e(B._dinheiro(dele.get("moeda"), dele.get("preco"))), e(u" · " + arqs) if arqs else u"")
    etq = u' <span class="tag">legado</span>' if b.get("legado") else u""
    from construcao import capas_bumps as CAP
    capa = CAP.produzida(pasta, b.get("id")) if pasta else None
    mini = (u'<img loading="lazy" src="/arq/%s" alt="capa do bump" style="width:72px;height:72px;object-fit:cover;'
            u'border-radius:8px;flex:none">' % e(D.rel(capa))) if capa else u""
    tr = b.get("ptbr") or {}
    copia = _copy_bump(b)
    if _copy_ptbr(tr):   # a oferta não é em português e o sidecar traz a tradução: o pt-BR na frente, o original menor
        copia = _copy_ptbr(tr) + ((u'<div class="m" style="margin-top:6px;font-size:12px;opacity:.7">original: %s</div>' % copia) if copia else u"")
    return (u'<label class="item" style="cursor:pointer;align-items:flex-start"><input type="checkbox" name="bumps" value="%s" style="width:18px;height:18px;accent-color:var(--br);flex:none">'
            u'%s<div class="grow"><div class="t">%s%s</div><div class="m">%s</div>%s%s</div></label>'
            % (e(b["id"]), mini, _nome_ptbr(b), etq, e(b["preco"] or u"preço não informado"), copia, extra))


def _nome_ptbr(b):
    """O nome do bump para o operador: em pt-BR quando o sidecar traz a tradução, com o original menor ao lado."""
    pt, orig = ((b or {}).get("ptbr") or {}).get("nome"), (b or {}).get("nome") or (b or {}).get("id") or u"?"
    if pt and pt != orig: return u'%s <small style="opacity:.7;font-weight:400">(%s)</small>' % (e(pt), e(orig))
    return e(orig)


def _copy_ptbr(tr):
    """A copy do checkout traduzida (docs/05-bumps-ptbr.json): chamada, abertura, os parágrafos e o fechamento, ou o
    parágrafo corrido dos documentos antigos. Sem tradução, vazio."""
    est = u"margin-top:4px;font-size:13px;line-height:1.4"
    out = u""
    if tr.get("chamada"): out += u'<div class="m" style="%s;font-weight:700">☐ %s</div>' % (est, e(tr["chamada"]))
    for k in ("abertura", "paragrafo_1", "paragrafo_2", "fechamento", "copy_corrida"):
        if tr.get(k): out += u'<div class="m" style="%s;opacity:.85">%s</div>' % (est, e(tr[k]))
    return out


def _mb(n):
    return u"%.0f MB" % (n / 1e6) if n >= 1e6 else u"%.1f MB" % (n / 1e6)


def _produzidos_bumps(t):
    """Os bumps que já têm material (Bumps/<NN-slug>/ com o PDF): um botão para baixar todos num zip (PDF, capa e a copy
    do checkout em .txt, no idioma da oferta e em pt-BR), um link discreto para o zip com as páginas em imagem e, por
    bump, o nome (em pt-BR quando houver), a capa e os links do PDF e da capa. Nada produzido: vazio."""
    prontos = D.bumps_para_baixar(t)
    if not prontos: return u""
    pasta = D.pasta_oferta(t)
    tam = lambda p: os.path.getsize(p) if p and os.path.isfile(p) else 0
    base = sum(tam(x["pdf"]) + tam(x.get("capa")) for x in prontos)
    pags = 0
    for x in prontos:
        sd = os.path.join(pasta, "Bumps", x["id"], "saida")
        if os.path.isdir(sd): pags += sum(tam(os.path.join(sd, f)) for f in os.listdir(sd) if f.lower().endswith((".png", ".jpg", ".jpeg", ".webp")))
    linhas = u""
    for x in prontos:
        b = x.get("bump") or {"nome": x["id"]}
        mini = (u'<img loading="lazy" src="/arq/%s" alt="capa do bump" style="width:56px;height:56px;object-fit:cover;border-radius:8px;flex:none">'
                % e(D.rel(x["capa"]))) if x.get("capa") else u""
        links = u'<a href="/arq/%s" target="_blank">PDF (%s)</a>' % (e(D.rel(x["pdf"])), _mb(tam(x["pdf"])))
        if x.get("capa"): links += u' · <a href="/arq/%s" download>capa</a>' % e(D.rel(x["capa"]))
        linhas += (u'<div class="item" style="align-items:center">%s<div class="grow"><div class="t">%s</div><div class="m">%s</div></div></div>'
                   % (mini, _nome_ptbr(b), links))
    paginas = (u' <a class="m" href="/zip-bumps/%s?paginas=1" style="font-size:12px">com as páginas em imagem (%s)</a>'
               % (e(t["id"]), _mb(base + pags))) if pags else u""
    novo = D.ticket(D.id_derivado("bump-", t["id"])) if not t["id"].startswith("bump-") else t
    if novo and novo.get("estado") in ("em_andamento", "pendente"):
        linhas = (u'<div class="m" style="color:var(--warn);margin-bottom:8px">Uma produção nova dos order bumps está %s: estes arquivos podem ser da rodada '
                  u'anterior ou estar pela metade. Baixe depois que ela terminar.</div>'
                  % (u"em andamento" if novo["estado"] == "em_andamento" else u"na fila")) + linhas
    return (u'<div class="m" style="margin:12px 0 6px;font-weight:700">Material produzido (%d)</div>'
            u'<div class="row" style="gap:10px;margin-bottom:8px"><a class="btn p" href="/zip-bumps/%s">%s Baixar todos os bumps (.zip, %s)</a>%s</div>'
            u'<div class="list">%s</div>' % (len(prontos), e(t["id"]), ic("doc"), _mb(base), paginas, linhas))


def _titulo_concorrente(fato, n_doc):
    """O título da seção dele: a contagem do checkout dele (o _bumps.json), nunca a do documento; checkout que o
    código não leu é 'não conferido'. Quando o documento traz outra contagem, ela vem junto (e o alerta explica)."""
    from construcao import bumps as B, checkout_bumps as CB
    est = (fato or {}).get("estado")
    voce = u", informados por você" if CB.do_operador(fato) else u""    # o operador viu no checkout dele (a plataforma bloqueia o código)
    if est in (u"ok", u"parcial") and not B.nao_conferido(fato):      # parcial sem bump nenhum é 'não conferido'
        n = fato.get("total", 0)
        return u"Do concorrente (%d no checkout dele%s%s)" % (n, voce, (u", %d no documento" % n_doc) if n_doc != n else u"")
    if est == u"sem_bump":
        return u"Do concorrente (sem order bump no checkout dele%s%s)" % (voce.replace(u"informados", u"informado"),
                                                                        (u", %d no documento" % n_doc) if n_doc else u"")
    return u"Do concorrente (não conferido%s)" % ((u", %d no documento" % n_doc) if n_doc else u"")


def _cartao_bumps(t, pronta):
    """Cartão 'Order bumps': o que o concorrente tem (o fato do _bumps.json) e, em seções separadas, os bumps desta
    oferta que vieram dele e os que nós criamos, cada um com uma caixa de seleção desmarcada.

    Fica na coluna principal, ao lado do cartão de idioma, e não dentro de uma aba: é uma fase que o operador
    libera, como o entregável completo e os bônus. O botão produz só os marcados, num ticket bump-<slug>.
    Enquanto o rbump- desta oferta (refazer os bumps na regra nova) não termina, a escolha espera: o documento
    ainda é o antigo. Quando a fase foi pulada (documento antigo), o cartão mostra o motivo e some com a lista.
    O que não bate entre o documento e o checkout dele aparece em vermelho.
    """
    from construcao import bumps as B
    pasta = D.pasta_oferta(t)
    cartao = (u'<div class="card" id="bumps" style="margin-bottom:16px"><div class="cabcard"><div><h3 style="margin:0">%s Order bumps</h3>'
              u'<p class="sub" style="margin:4px 0 0">%s</p></div><div class="bts">%s</div></div>%s</div>')
    fato = B.competidor(pasta)
    conc = B.frase_concorrente(pasta, fato)
    divs = B.divergencias(pasta)
    graves = [d["texto"] for d in divs if not d["aviso"]]
    avisos = [d["texto"] for d in divs if d["aviso"]] + list((fato or {}).get("avisos") or [])
    alerta = ((u'<div class="dec no" style="margin-top:10px"><span class="tag bad">%s não bate com o checkout dele</span>%s</div>'
               % (ic("alert"), u"".join(u'<div style="width:100%%">%s</div>' % e(x) for x in graves))) if graves else u"")
    notas = u"".join(u'<div class="m" style="margin-top:6px;opacity:.75">%s</div>' % e(x) for x in avisos)
    refazendo = D.refazendo_bumps(t)
    refazer = (u'<div class="dec" style="margin-top:10px">%s Os bumps desta oferta estão sendo refeitos na regra nova '
               u'(%s: %s, passo %s): a escolha abre quando terminar.%s</div>'
               % (ic("clock"), e(refazendo["id"]), e(refazendo.get("estado", u"")), e(refazendo.get("passo", 0) + 1),
                  u"" if refazendo["id"] == t["id"] else u' <a href="/construcao/%s">ver</a>' % e(refazendo["id"]))) if refazendo else u""
    prod = _produzidos_bumps(t)
    if B.pulado(pasta):
        return cartao % (ic("doc"), e(conc if fato else B.motivo(pasta)), u"",
                         (u'<p class="sub" style="margin:8px 0 0">%s</p>' % e(B.motivo(pasta)) if fato else u"") + refazer + alerta + notas + prod)
    bs = B.ler(pasta)
    if not bs:
        return (cartao % (ic("doc"), e(conc), u"", refazer + prod)) if (refazendo or prod) else u""   # a fase de bumps ainda não rodou
    try: B.com_ptbr(pasta, bumps=bs)   # "ptbr" em cada bump: o nome e a copy traduzidos, quando a oferta tem o sidecar
    except Exception: pass
    conc_doc = [b for b in bs if b["origem"] == u"concorrente"]
    nossos = [b for b in bs if b["origem"] == u"nosso"]
    sem = [b for b in bs if b["origem"] not in (u"concorrente", u"nosso")]
    divisao = u"nesta oferta: %d do concorrente, %d criado%s por nós%s%s" % (
        len(conc_doc), len(nossos), u"" if len(nossos) == 1 else u"s", (u", %d sem origem" % len(sem)) if sem else u"",
        u", rodada antiga" if any(b.get("legado") for b in bs) else u"")
    grupos = ((_titulo_concorrente(fato, len(conc_doc)), conc_doc, u"nenhum bump dele nesta oferta"),
              (u"Criados por nós (%d)" % len(nossos), nossos, u"nenhum bump nosso neste documento"),
              (u"Origem não conferida (%d)" % len(sem), sem, None))
    lista = u""
    for titulo, itens, vazio in grupos:
        if not itens and vazio is None: continue
        corpo = u"".join(_item_bump(b, pasta) for b in itens) or u'<div class="m" style="opacity:.75">%s</div>' % e(vazio)
        lista += u'<div class="m" style="margin:12px 0 6px;font-weight:700">%s</div><div class="list">%s</div>' % (e(titulo), corpo)
    ja = D.ticket(D.id_derivado("bump-", t["id"]))
    if ja:
        estado = u"material dos order bumps: %s" % D.estado_bumps(t, bump=ja)["texto"]
        botao = u'<a class="btn" href="/construcao/%s">%s Ver a produção</a>' % (e(ja["id"]), ic("ext"))
    elif refazendo:
        estado = u"a escolha abre quando os bumps forem refeitos"
        botao = u'<span class="btn q" style="opacity:.55">%s Produzir material dos marcados</span>' % ic("play")
    elif D.eh_refazer(t["id"]) and t.get("origem"):
        estado = u"a escolha é feita na oferta"
        botao = u'<a class="btn p" href="/construcao/%s">%s Escolher na oferta</a>' % (e(t["origem"]), ic("ext"))
    elif not pronta:
        estado = u"disponível depois que a página desta oferta ficar pronta"
        botao = u'<span class="btn q" style="opacity:.55">%s Produzir material dos marcados</span>' % ic("play")
    else:
        estado = u"nenhum vem marcado: marque os que quer produzir"
        botao = (u'<button class="btn p" name="acao" value="produzir_bumps">%s Produzir material dos marcados</button>' % ic("play"))
    corpo = (u'%s%s%s<form method="post" action="/acao" data-confirm="Produzir o material dos order bumps marcados? Consome a barra do Codex.">'
             u'<input type="hidden" name="id" value="%s"><div style="margin:4px 0 10px">%s</div>'
             u'<div class="row" style="gap:10px">%s<span class="m">%s</span></div></form>%s' % (refazer, alerta, notas, e(t["id"]), lista, botao, e(estado), prod))
    return cartao % (ic("doc"), e(u"%s · %s" % (conc, divisao)), u"", corpo)


def _bloco_arquivar(t, pasta, mostrar):
    u"""O grupo "Arquivar": o primeiro clique SO mostra o plano, o segundo apaga.

    A maior parte do que ofertas/ ocupa e PNG de pagina de entregavel: uns poucos MB por pagina,
    centenas de MB por oferta, e src/ + docs/ (que nao chegam a um MB) sabem gerar tudo de novo.
    Multiplique pelas ofertas que voce tem no ar e a pasta vira a maior do servidor. A oferta que
    ja esta no ar nao precisa mais do intermediario.

    O primeiro clique e um link GET, nao um POST: assim ele nao tem como apagar nada nem por
    acidente nem por duplo clique, e a tela recarregada mostra as categorias com o peso, as
    caixas marcadas conforme o padrao e as impedidas desabilitadas com o motivo escrito. So o
    segundo clique, com a palavra digitada, apaga. Nada automatico e nada em segundo plano.

    Construcao rodando nao mostra o botao: o agente esta escrevendo dentro dessa pasta agora.
    """
    from construcao import arquivar as AQ
    if t.get("estado") in ("em_andamento", "pendente"):
        return []
    if not mostrar:
        return [u'<a class="btn d" id="arquivar" href="/construcao/%s?arquivar=1#arquivar">%s Arquivar o intermediário</a>'
                % (e(t["id"]), ic("trash"))]
    plano = AQ.planejar(pasta)
    marcado = sum(c["bytes"] for c in plano if c["padrao"] and not c["impedimento"])
    linhas = []
    for c in plano:
        imp = c["impedimento"]
        linhas.append(u'<label class="row" style="gap:8px"><input type="checkbox" name="chave" value="%s"%s%s>'
                      u'<span>%s</span><span class="m">%d arquivo(s) · %s%s</span></label>'
                      % (e(c["chave"]), u" checked" if (c["padrao"] and not imp) else u"",
                         u" disabled" if imp else u"", e(c["titulo"]), c["arquivos"],
                         e(AQ.peso(c["bytes"])), (u' · <b>%s</b>' % e(imp)) if imp else u""))
    confirma = (u'Arquivar o intermediário de "%s"? Sai o que está marcado (%s). O PDF, a página, '
                u'src/, docs/ e os textos ficam. Não dá para desfazer.\n\nDigite ARQUIVAR para confirmar:'
                % ((t["entrada"].get("titulo") or t["id"]), AQ.peso(marcado)))
    return [u'<form id="arquivar" method="post" action="/acao" data-palavra="ARQUIVAR" data-confirm="%s"'
            u' style="display:flex;flex-direction:column;gap:6px">'
            u'<input type="hidden" name="id" value="%s"><input type="hidden" name="palavra" value="">%s'
            u'<div class="row" style="gap:10px"><button class="btn d" name="acao" value="arquivar">%s Arquivar o que está marcado</button>'
            u'<span class="m">%s marcados agora</span></div></form>'
            % (e(confirma), e(t["id"]), u"".join(linhas), ic("trash"), e(AQ.peso(marcado)))]


# ---------- 4. construção ----------
def construcao(id_, arquivar=u""):
    u"""A tela de uma construcao.

    Desenho de 07/11/2026: titulo de uma linha, linha de estado com o que muda (estado, passos, tempo),
    ficha com a headline e o caminho, faixa de cinco numeros, UMA acao principal escolhida pelo estado e o
    resto em grupos de rotulo fixo. Antes eram doze botoes do mesmo peso em tres fileiras.
    """
    t = D.ticket(id_)
    if not t: return None
    pasta = D.pasta_oferta(t); d = D.derivados(t); pronta = D.construcao_pronta(t)
    tl = D.linha_do_tempo(t); feito = sum(1 for p in tl if p["estado"] in ("ok", "skip"))
    est = t.get("estado", ""); en = t["entrada"]; mod = en.get("modelagem") or {}
    pct = int(100 * feito / max(1, len(tl)))
    chip = {"em_andamento": u'<span class="tag br"><i></i>em andamento</span>',
            "falhou": u'<span class="tag bad"><i></i>falhou no passo %d</span>' % (t.get("passo", 0) + 1),
            "concluido": u'<span class="tag rodando"><i></i>concluída</span>',
            "pendente": u'<span class="tag"><i></i>na fila</span>',
            "pausado": u'<span class="tag"><i></i>pausada</span>',
            "aguardando_estilo": u'<span class="tag"><i></i>esperando os estilos</span>',
            "aguardando_humano": u'<span class="tag br"><i></i>esperando você</span>',
            "cancelado": u'<span class="tag bad"><i></i>cancelada</span>'}.get(est, e(est))
    levou = _levou(t)
    cab = (u'<div class="estado">%s<span>%d de %d passos</span>%s%s</div><div class="barra"><i style="width:%d%%"></i></div>'
           u'<p class="ficha">%s<span class="cam">%s</span></p>'
           % (chip, feito, len(tl),
              (u'<span>·</span><span>levou %s</span>' % e(levou)) if levou else u"",
              (u'<span>·</span>%s' % _tag_status(en.get("status", ""))) if en.get("status") else u"",
              pct, e(mod.get("headline") or en.get("titulo") or u""), e(pasta)))

    # ------------------------------------------------------------------ acoes
    def fase(x, rotulo, acao, icone):
        if x: return u'<a class="btn" href="/construcao/%s">%s %s: %s, passo %s</a>' % (e(x["id"]), ic(icone), e(rotulo), e(_curto(x.get("estado"))), e(x.get("passo", 0)))
        if not pronta: return u'<span class="btn q" style="opacity:.55">%s %s (depois da página)</span>' % (ic(icone), e(rotulo))
        return _form(t["id"], acao, rotulo, "btn", confirmar=u"%s: começar agora? Consome a barra do Codex." % rotulo, icone=icone)

    # a acao principal: uma so, e ela responde "e agora?" sem o operador ler doze botoes
    if est == "aguardando_estilo":
        pr_tit, pr_sub = u"Persona aprovada", u"falta escolher os estilos para a construção começar"
        pr_btn = u'<a class="btn p big" href="/estilos/%s">%s Escolher os estilos</a>' % (e(t["id"]), ic("spark"))
    elif est == "falhou":
        pr_tit = u"Falhou no passo %d" % (t.get("passo", 0) + 1)
        pr_sub = e((tl[t.get("passo", 0)]["nome"] if t.get("passo", 0) < len(tl) else u"")) or u"o agente parou"
        pr_btn = _form(t["id"], "retomar", u"Tentar de novo", "btn p big", icone="refresh")
    elif est in ("pendente", "em_andamento"):
        pr_tit = u"Em andamento" if est == "em_andamento" else u"Na fila"
        pr_sub = u"passo %d de %d; pausar faz o agente parar onde está" % (t.get("passo", 0) + 1, len(tl))
        pr_btn = _form(t["id"], "pausar", u"Pausar", "btn p big", icone="clock",
                       confirmar=u"Pausar esta construção? O agente para no passo atual e você retoma quando quiser.")
    elif est == "aguardando_humano":
        # nenhum fluxo de produção usava este estado antes da fase de upsell em app: sem este ramo,
        # a tela caía no "Abrir a página" e não dizia uma palavra sobre a pergunta que espera
        pr_tit = u"Esperando você"
        # inteira: cortada em 220, a pergunta da primeira fase de produção parava antes do
        # "Aprovado?", que é justamente o que se pede ao dono
        pr_sub = e((t.get("humano") or {}).get("pergunta") or u"o agente fez uma pergunta").replace(u"\n", u"<br>")
        pr_btn = _campo_resposta(t["id"])
    elif est in ("pausado", "cancelado"):
        pr_tit = u"Parada no passo %d" % (t.get("passo", 0) + 1)
        pr_sub = u"retomar recomeça do mesmo passo"
        pr_btn = _form(t["id"], "retomar", u"Retomar", "btn p big", icone="play")
    elif pronta:
        pr_tit, pr_sub = u"A página está pronta", u"abra para conferir antes de pôr checkout e pixel"
        pr_btn = u'<a class="btn p big" href="/arq/%s/pagina/index.html" target="_blank">%s Abrir a página</a>' % (e(D.rel(pasta)), ic("ext"))
    else:
        pr_tit, pr_sub, pr_btn = u"Concluída", u"a página ainda não foi montada", u""
    principal = (u'<div class="principal"><div class="q"><b>%s</b><span>%s</span></div>%s</div>'
                 % (e(pr_tit), e(pr_sub), pr_btn)) if pr_btn else u""

    g_pagina = _grupo(u"Página", u"o que o comprador vê", [
        u'<a class="btn" href="/pagina/%s">%s Editar checkout, pixel e paleta</a>' % (e(t["id"]), ic("doc")),
        u'<a class="btn" href="/carrossel/%s">%s Carrosséis</a>' % (e(t["id"]), ic("img")),
        u'<a class="btn" href="/criativos/%s">%s Criativos</a>' % (e(t["id"]), ic("play")),
    ] if pronta else [])
    g_produzir = _grupo(u"Produzir", u"consome a barra do Codex", [
        fase(d["compl"], u"Entregável completo", "entregavel_completo", "play") if D.eh_raiz(t["id"]) else u"",
        fase(d["bonus"], u"Material dos bônus", "produzir_bonus", "play") if D.eh_raiz(t["id"]) else u"",
        (_form(t["id"], "refazer_mockups", u"Refazer mockups", "btn", icone="img",
               confirmar=u"Refazer os mockups com os estilos que estão escolhidos agora? O pacote anterior é guardado, o Codex gera as peças de novo e a página só troca no fim. Consome a barra do Codex.")
         if (pronta and est not in ("pendente", "em_andamento")) else u""),
    ])
    g_idiomas, n_idiomas = _grupo_idiomas(t, pronta)
    esc = en.get("estilos") or {}
    g_estilos = _grupo(u"Estilos", u"escolhidos antes de começar", [
        u'<span class="btn q">entregável: %s</span>' % e(esc.get("entregavel", "?")),
        u'<span class="btn q">mockups: %s</span>' % e(esc.get("mockup_principal", "?")),
        u'<a class="btn" href="/estilos/%s">%s %s</a>' % (e(t["id"]), ic("doc"), u"Trocar" if est in ("aguardando_estilo", "pendente") else u"Ver"),
    ] if esc else ([u'<a class="btn" href="/estilos/%s">%s Escolher</a>' % (e(t["id"]), ic("doc"))] if est == "aguardando_estilo" else []))
    g_arquivos = _grupo(u"Arquivos", u"", [
        u'<a class="btn" href="/zip/%s">%s Baixar docs e página (zip)</a>' % (e(t["id"]), ic("zip")),
    ])
    g_arquivar = _grupo(u"Arquivar", u"libera disco e deixa o produto", _bloco_arquivar(t, pasta, arquivar == "1"))
    fim = []
    if est in ("pendente", "em_andamento"):
        fim.append(_form(t["id"], "fila_cancelar", u"Cancelar", "btn d", icone="x",
                         confirmar=u"Cancelar esta produção? Ela sai da fila e o agente para. Nada é apagado: dá para retomar depois."))
    if est != "em_andamento":
        mb = D.tamanho_pasta(pasta) / 1e6
        fim.append(_form(t["id"], "apagar_construcao", u"Apagar a construção", "btn d", icone="trash", palavra=u"APAGAR",
                         confirmar=u"Apagar \"%s\" de vez? Some a pasta inteira da oferta (%.1f MB) e os tickets dela. Não dá para desfazer.\n\nDigite APAGAR para confirmar:"
                                   % ((en.get("titulo") or t["id"]), mb)))
    g_fim = _grupo(u"Encerrar", u"pede a palavra digitada", fim, cls=u" fim")
    g_upsell = _grupo(u"Upsell em app", u"o micro-SaaS que vira o próximo produto",
                      [_bloco_upsell(t, pasta, pronta)] if D.eh_raiz(t["id"]) else [])
    acoes = u'<div class="acoes">%s%s%s%s%s%s%s%s%s</div>' % (principal, g_pagina, g_produzir, g_upsell, g_idiomas, g_estilos, g_arquivos, g_arquivar, g_fim)
    if est == "falhou":
        acoes += u'<div class="dec no" style="margin-top:12px">%s Falhou no passo %d (%s).</div>' % (ic("alert"), t.get("passo", 0) + 1, e((tl[t.get("passo", 0)]["nome"] if t.get("passo", 0) < len(tl) else "")))

    # ------------------------------------------------------------------ faixa e capa
    ci = D.contagens_imagens(t); capa = D.capa_construcao(t)
    faixa = u'<div class="faixa">%s%s%s%s%s</div>' % (_qt(ci["mockups"], u"mockups"), _qt(ci["paginas"], u"páginas"),
                                                      _qt(ci["depoimentos"], u"depoimentos"), _qt(ci["bonus"], u"bônus"),
                                                      _qt(n_idiomas, u"idiomas"))
    lado = ((u'<div class="capa2"><img src="/arq/%s" alt=""></div>' % e(D.rel(capa))) if capa else u'<div class="empty">Ainda sem mockup.</div>')
    # o mockup na esquerda, os numeros encostados embaixo na direita (pedido do operador, 07/11/2026).
    # Os dois sao filhos DIRETOS da grade: so assim o align-self:end da faixa tem onde descer.
    meio = u'<div class="meio">%s%s</div>' % (lado, faixa)

    # ------------------------------------------------------------------ linha do tempo, galerias, docs
    def passo(p):
        icone = {"ok": ic("check"), "skip": u"", "run": ic("clock"), "bad": ic("x"), "pend": u""}[p["estado"]]
        nota = (u'<div class="dt">%s</div>' % e((p["nota"] or "")[:160])) if (p["estado"] in ("bad", "skip") or p.get("alerta")) and p["nota"] else u""
        dt = u"fluxo antigo: o passo com este número tinha outro nome quando rodou" if p.get("fluxo_antigo") else (p["nome"] if p["aviso"] else u"")
        return u'<li class="step %s"><i>%s</i><div><div class="nm">%s</div><div class="dt">%s</div>%s</div><div class="dur">%s</div></li>' % (
            p["estado"], icone, e(p["aviso"] or p["nome"]), e(dt), nota, e(p["dur"]))
    linha = u'<ul class="steps">%s</ul>' % u"".join(passo(p) for p in tl)

    def gal(sub, tall=False, max_n=60):
        imgs = D.imagens(os.path.join(pasta, *sub), max_n=max_n, recursivo=True)
        if not imgs: return u'<div class="empty">ainda nada aqui</div>'
        return u'<div class="gal">%s</div>' % u"".join(u'<a class="%s" href="/arq/%s" target="_blank"><img loading="lazy" src="/arq/%s" alt=""><div class="cap">%s</div></a>' % ("tall" if tall else "", e(D.rel(p)), e(D.rel(p)), e(os.path.basename(p))) for p in imgs)
    from construcao import captacao as CAP
    ce = CAP.estado(pasta); pronto = ce["disponiveis"] >= ce["n"]
    if ce["montada"]:
        cap_txt = u"pasta montada com %d página(s)" % ce["na_pasta"] + (u"; há %d páginas geradas, dá para completar" % ce["disponiveis"] if ce["na_pasta"] < min(ce["n"], ce["disponiveis"]) else u"") + (u"" if ce["tem_capa"] else u" · a capa ainda não foi gerada")
        cap_btn = (_form(t["id"], "montar_captacao", u"Atualizar pasta", "btn q", icone="refresh") + u'<a class="btn" href="/zip-captacao/%s">%s Baixar pasta (zip)</a>' % (e(t["id"]), ic("zip")))
    else:
        cap_txt = (u"%d páginas geradas: dá para montar a pasta de captação" % ce["disponiveis"]) if pronto else (u"%d de %d páginas geradas; a pasta fica disponível com %d" % (ce["disponiveis"], ce["n"], ce["n"]))
        cap_btn = _form(t["id"], "montar_captacao", u"Montar pasta de captação (%d páginas)" % ce["n"], "btn p", icone="play") if pronto else (
            _form(t["id"], "montar_captacao", u"Montar mesmo assim com %d" % ce["disponiveis"], "btn q", icone="play") if ce["disponiveis"] else u"")
    captacao = (u'<div class="card" style="margin-bottom:16px"><div class="cabcard"><div><h3 style="margin:0">%s Captação</h3>'
                u'<p class="sub" style="margin:4px 0 0">%s</p></div><div class="bts">%s</div></div>%s</div>'
                % (ic("play"), e(cap_txt), cap_btn, u""))
    galeria = captacao + u"<h3>Mockups</h3>%s<h3 style=\"margin-top:16px\">Páginas do entregável</h3>%s<h3 style=\"margin-top:16px\">Depoimentos</h3>%s" % (gal(["Mockups", "saida"]), gal(["Entregavel", "saida"], True, 220), gal(["Depoimentos", "saida"], True))
    bon = os.path.join(pasta, "Bonus")
    if os.path.isdir(bon):
        for b in sorted(os.listdir(bon)):
            if os.path.isdir(os.path.join(bon, b, "saida")) and D.imagens(os.path.join(bon, b, "saida")):
                galeria += u"<h3 style=\"margin-top:16px\">Bônus %s</h3>%s" % (e(b), gal(["Bonus", b, "saida"], True))
    if D.imagens(os.path.join(pasta, "Bumps", "_capas", "saida")):
        galeria += u"<h3 style=\"margin-top:16px\">Capas dos order bumps</h3>%s" % gal(["Bumps", "_capas", "saida"])
    docs = sorted([f for f in os.listdir(os.path.join(pasta, "docs"))] if os.path.isdir(os.path.join(pasta, "docs")) else [])
    extras = [f for f in ("ENTREGA.md", "persona.md", "ORIGEM.md") if os.path.exists(os.path.join(pasta, f))]
    extras += [os.path.join("pagina", f) for f in ("PENDENCIAS.md", "IMAGENS.md") if os.path.exists(os.path.join(pasta, "pagina", f))]
    extras += [os.path.join("Depoimentos", "TEXTOS.md")] if os.path.exists(os.path.join(pasta, "Depoimentos", "TEXTOS.md")) else []
    todos_docs = [("docs/" + f) for f in docs] + extras
    dtabs = u"".join(u'<button class="tab%s" data-tab="d%d">%s</button>' % (" on" if i == 0 else "", i, e(os.path.basename(f).replace(".md", ""))) for i, f in enumerate(todos_docs))
    dpanes = u"".join(u'<div class="pane md%s" data-pane="d%d" data-md%s>%s</div>' % (" on" if i == 0 else "", i, u"" if i == 0 else u' data-src="/arq/%s/%s"' % (e(D.rel(pasta)), e(f.replace("\\", "/"))), e(D.ler(os.path.join(pasta, f))) if i == 0 else u"") for i, f in enumerate(todos_docs))
    docs_html = (u'<div><div class="tabs">%s</div>%s</div>' % (dtabs, dpanes)) if todos_docs else u'<div class="empty">ainda sem documentos</div>'
    preview = (u'<iframe class="frame" src="/arq/%s/pagina/index.html" title="página"></iframe>' % e(D.rel(pasta))) if pronta else u'<div class="empty">A página ainda não foi montada.</div>'
    tabs = (u'<div><div class="tabs"><button class="tab on" data-tab="progresso">Progresso</button><button class="tab" data-tab="pagina">Página</button><button class="tab" data-tab="imagens">Imagens</button><button class="tab" data-tab="docs">Documentos</button></div>'
            u'<div class="pane on" data-pane="progresso">%s</div><div class="pane" data-pane="pagina">%s</div><div class="pane" data-pane="imagens">%s</div><div class="pane" data-pane="docs">%s</div></div>'
            % (linha, preview, galeria, docs_html))
    volta = u'<p><a href="/construcoes">%s construções</a></p>' % ic("back")
    corpo = (volta + cab + meio + acoes + _chip_bumps(t, d)
             + _cartao_bumps(t, pronta) + _cartao_virar_oferta(t, pronta) + tabs)
    olho = u"construções · persona %s" % (mod.get("rank") or mod.get("n") or u"?")
    titulo = D.rotulo_ticket(t)
    return pagina(titulo, corpo, "construcoes", D.contadores(), olho=olho,
                  titulo_attr=u' class="uma-linha" title="%s"' % e(titulo))


def _chip_bumps(t, d):
    """Na página da oferta: 'order bumps: produzindo · passo N de M · <aviso>' ou 'prontos (N)', com link para o
    cartão dos bumps. Na página do próprio bump-: de qual oferta ele é e quais bumps ele produz."""
    if t["id"].startswith("bump-"):
        pai = D.ticket(t.get("origem") or u"")
        de = (u'<a href="/construcao/%s#bumps">%s</a>' % (e(pai["id"]), e(pai["entrada"].get("titulo") or pai["id"]))) if pai else e(t["oferta"])
        return u'<div class="dec" style="margin-top:10px">%s Produção do material dos order bumps da oferta %s.%s</div>' % (ic("doc"), de, _nomes_bumps_html(t))
    sb = D.estado_bumps(t, bump=d.get("bump") or {})
    if not sb: return u""
    cls = {"em_andamento": "br", "falhou": "bad", "concluido": "rodando", "prontos": "rodando"}.get(sb["estado"], "")
    return u'<div class="row" style="gap:6px;margin-top:10px"><a class="tag %s" href="#bumps"><i></i>order bumps: %s</a></div>' % (cls, e(sb["texto"]))


def _linha_fila(i, t, total):
    tipo = {"constr-": u"construção", "compl-": u"entregável completo", "bonus-": u"material dos bônus"}.get(t["id"][:6] + ("-" if t["id"][6:7] == "-" else ""), u"garimpo" if t.get("lote") else u"ticket")
    if t["id"].startswith("compl-"): tipo = u"entregável completo"
    elif t["id"].startswith("bonus-"): tipo = u"material dos bônus"
    elif t["id"].startswith("bump-"): tipo = u"material (PDF e capa) dos order bumps marcados"
    elif D.eh_refazer(t["id"]): tipo = u"regra nova: os do concorrente e os 3 nossos, para você escolher depois"
    elif D.eh_traduzir_bumps(t["id"]): tipo = u"tradução do nome e da copy do checkout de cada bump; o checkout continua no idioma da oferta"
    elif t["id"].startswith("constr-"): tipo = u"construção"
    pausado = t.get("estado") == "pausado"; retomando = t.get("estado") == "em_andamento"
    if retomando: tipo += u" · retoma do passo %d quando abrir vaga" % (t.get("passo", 0) + 1)
    elif not t.get("lote"):
        tl = D.linha_do_tempo(t) if t.get("fluxo") else []
        prox = tl[t.get("passo", 0)] if t.get("passo", 0) < len(tl) else None
        # como no cartão (_item_construcao): N = os passos já feitos; depois, o que roda quando ele subir
        if tl: tipo += u" · passo %d de %d%s" % (min(t.get("passo", 0), len(tl)), len(tl), (u" · próximo: " + (prox["aviso"] or prox["nome"])) if prox else u"")
    def b(acao, rotulo, icone=None, cls="btn q"):
        return _form(t["id"], "fila_" + acao, rotulo, cls, icone=icone)
    ctl = (b("topo", u"Topo") + b("subir", u"▲") + b("descer", u"▼") + (b("retomar", u"Retomar", "play", "btn") if pausado else b("pausar", u"Segurar", "clock"))
           + _form(t["id"], "fila_cancelar", u"Cancelar", "btn d", icone="x",
                   confirmar=u"Cancelar a produção de \"%s\"? Ela sai da fila e o agente para. Nada é apagado: dá para retomar depois."
                             % D.rotulo_ticket(t))
           + ((u'<a class="btn q" href="/editar/%s">%s Editar</a>' % (e(t["id"]), ic("doc"))) if (t.get("passo", 0) == 0 and not t.get("lote")) else u""))
    return (u'<div class="item"%s><div class="nota%s">%d</div><div class="grow"><div class="t">%s</div>%s<div class="m">%s%s</div></div><div class="right row" style="gap:6px">%s</div></div>'
            % (u' style="opacity:.6"' if pausado else "", " lo" if pausado else "", i, e(D.rotulo_ticket(t)), _nomes_bumps_html(t), e(tipo), u" · segurado (não sobe até você retomar)" if pausado else u"", ctl))


def fila():
    todos = D.rodando(); rod = [(t, v) for t, v in todos if v]
    # em andamento sem agente vivo = vai retomar do passo salvo quando abrir vaga: entra na lista de espera, na ordem
    pend = D.fila_pendente() + [t for t, v in todos if not v]
    pend.sort(key=lambda t: (t.get("ordem", 1e9), t.get("prioridade", 5), t["id"]))
    corpo = u"<h2 style=\"margin-top:0\">%s Rodando agora</h2>" % ic("play")
    corpo += (u'<div class="list">%s</div>' % u"".join(_item_construcao(t) if not t.get("lote") else u'<div class="item"><div class="nota">%s</div><div class="grow"><div class="t">%s</div><div class="m">garimpo · passo %s</div></div><div class="right">%s</div></div>'
          % (ic("pick"), e(t["id"]), t.get("passo", 0),
             _form(t["id"], "fila_cancelar", u"Cancelar", "btn d", icone="x",
                   confirmar=u"Cancelar a avaliação de \"%s\"? O agente para e o ticket sai da fila." % (t["entrada"].get("titulo") or t["id"]))) for t, vivo in rod)) if rod else u'<div class="empty">Nenhum agente rodando.</div>'
    corpo += u"<h2>%s Na fila, na ordem em que vão subir</h2><p class=\"sub\">Teto: %s agentes ao mesmo tempo (no máximo %s construções e %s garimpos). A fila anda nesta ordem; construções e criativos entram antes do garimpo, que só ocupa vaga que sobrou. Use Topo / ▲ / ▼ para mudar a ordem e Segurar para deixar um ticket esperando sem cancelar.</p>" % (ic("clock"), e(os.environ.get("MAX_AGENTES", "2")), e(os.environ.get("MAX_CONSTRUCOES", "2")), e(os.environ.get("MAX_GARIMPO", "2")))
    corpo += (u'<div class="list">%s</div>' % u"".join(_linha_fila(i + 1, t, len(pend)) for i, t in enumerate(pend))) if pend else u'<div class="empty">Nada esperando para começar.</div>'
    return pagina(u"Fila", corpo, "fila", D.contadores(), sub=u"%d rodando · %d esperando" % (len(rod), len(pend)))


def _curta(dia):
    """'2026-09-17' -> '17/09'."""
    p = (dia or u"").split(u"-")
    return u"%s/%s" % (p[2], p[1]) if len(p) == 3 else (dia or u"")


def _dia_do_historico(t):
    """O dia da última atividade DESTE ticket, ou None quando ele ainda não rodou."""
    h = [x for x in (t.get("historico") or []) if x.get("fim") or x.get("inicio")]
    if not h: return None
    ult = h[-1]
    return (ult.get("fim") or ult.get("inicio"))[:10]


def _data_ticket(t, derivados_=()):
    """Dia da construção para a lista: o dia da última atividade da oferta OU de qualquer ticket que saia dela.

    O entregável completo, os bônus e os order bumps são tickets separados (compl-, bonus-, bump-), e
    olhando só o histórico da oferta ela ficava para sempre no dia em que foi construída: o operador
    produzia os bumps de nove ofertas e nenhuma se mexia na tela, obrigando a caçar uma a uma. Agora
    vale o que o subtítulo da tela já prometia, o dia da última atividade.

    Derivado ainda sem rodar não conta (ticket criado não é trabalho feito), e derivado mais antigo não
    puxa a oferta para trás: quem manda é sempre a atividade mais recente.

    O tbump- fica de fora: ele só traduz para o pt-BR a copy dos bumps, para o operador ler a tela, e
    não produz nada. Uma leva dele empilha de uma vez todas as ofertas que ela toca, todas com a mesma
    data, que é exatamente o amontoado que esta função existe para desfazer."""
    import time
    vale = [x for x in (derivados_ or ()) if not (x.get("id") or "").startswith(D.TRADUZIR_BUMPS)]
    dias = [d for d in [_dia_do_historico(t)] + [_dia_do_historico(x) for x in vale] if d]
    if dias: return max(dias)
    try: return time.strftime("%Y-%m-%d", time.localtime(os.path.getmtime(os.path.join(config.FILA_DIR, t["id"] + ".json"))))
    except Exception: return "0000-00-00"


def _fases_da(t, derivados):
    """Etiquetas das fases 2, 3 e criativos de uma construção (sem links: o card inteiro já é um link)."""
    slug = t["id"][7:]; chips = []; criativos = []
    cls = {"em_andamento": "br", "falhou": "bad", "concluido": "rodando", "pendente": "", "pausado": ""}
    txt = {"em_andamento": u"em andamento", "falhou": u"falhou", "concluido": u"pronto", "pendente": u"na fila", "pausado": u"segurado"}
    bump = next((d for d in derivados if d["id"].startswith("bump-")), None)
    sb = D.estado_bumps(t, bump=bump or {}) if D.eh_raiz(t["id"]) or bump else None
    if sb:
        chips.append(u'<span class="tag %s"><i></i>order bumps: %s</span>' % (
            {"em_andamento": "br", "falhou": "bad", "concluido": "rodando", "prontos": "rodando"}.get(sb["estado"], ""), e(sb["curto"])))
    for d in derivados:
        pref = d["id"][:6]; est = d.get("estado", "")
        if pref == "criat-": criativos.append(est); continue
        if d["id"].startswith("bump-"): continue            # já entrou no chip de cima
        if pref not in ("compl-", "bonus-", "bump-", D.REFAZER_BUMPS, D.TRADUZIR_BUMPS): continue     # 'rbump-x'[:6] já é o prefixo inteiro
        chips.append(u'<span class="tag %s"><i></i>%s %s</span>' % (cls.get(est, ""), {"compl-": u"entregável", "bonus-": u"bônus", D.REFAZER_BUMPS: u"refazer bumps",
                                                                                       D.TRADUZIR_BUMPS: u"bumps em pt-BR"}.get(pref, u"order bumps"), txt.get(est, est)))
    if criativos:
        prontos = sum(1 for x in criativos if x == "concluido"); rod = sum(1 for x in criativos if x == "em_andamento"); ruim = sum(1 for x in criativos if x == "falhou")
        chips.append(u'<span class="tag %s"><i></i>criativos %d/%d%s</span>' % ("bad" if ruim else ("br" if rod else ("rodando" if prontos == len(criativos) else "")), prontos, len(criativos), (u", %d falhou" % ruim) if ruim else u""))
    return (u'<div class="row" style="gap:6px;margin-top:8px">%s</div>' % u"".join(chips)) if chips else u""


def _filtros_fases(compl, bonus, bump, q, quantos):
    """A barra: a busca por nome e os três filtros de fase, no molde da do garimpo.

    A busca é um formulário só com os filtros, e não um à parte, para os dois valerem ao mesmo tempo:
    quem digita "poda" e escolhe "sem bônus" quer as duas coisas, não a última que mexeu."""
    def sel(nome, rotulo, atual):
        vals = ((u"", u"%s: todas" % rotulo), (u"com", u"%s: com" % rotulo), (u"sem", u"%s: sem" % rotulo))
        return u'<select name="%s" onchange="this.form.submit()">%s</select>' % (nome, u"".join(
            u'<option value="%s"%s>%s</option>' % (v, u" selected" if v == atual else u"", r) for v, r in vals))
    busca = (u'<input type="text" name="q" value="%s" placeholder="nome da oferta" style="min-width:200px">'
             u'<button class="btn" type="submit">%s</button>' % (e(q), ic("zoom")))
    limpar = (u' <a class="btn q" href="/construcoes">limpar</a>') if (q or compl or bonus or bump) else u""
    return (u'<form class="filters" method="get" action="/construcoes">%s%s%s%s%s</form>'
            u'<p class="sub" style="margin:0 0 12px">%s</p>'
            % (busca, sel("compl", u"entregável", compl), sel("bonus", u"bônus", bonus),
               sel("bump", u"order bumps", bump), limpar, e(quantos)))


def construcoes(compl="", bonus="", bump="", q=""):
    import datetime as dt
    todos = [t for t in D.tickets() if not t.get("lote") and t["id"] != "teste-1"]
    # a oferta traduzida é uma construção como as outras, no dia dela: não é fase da oferta de origem
    # o rbump- de uma pasta sem ticket de oferta não tem de quem ser fase: entra na lista como item próprio
    raiz = lambda t: D.eh_raiz(t["id"]) or ((D.eh_refazer(t["id"]) or D.eh_traduzir_bumps(t["id"])) and not t.get("origem"))
    pais = [t for t in todos if raiz(t)]
    filhos = {}
    for t in todos:
        if raiz(t): continue
        pai = t.get("origem") or ("constr-" + t["id"][7:])
        filhos.setdefault(pai, []).append(t)
    ordem = {"aguardando_estilo": 0, "em_andamento": 1, "falhou": 1, "aguardando_humano": 1, "pendente": 2, "pausado": 2, "concluido": 3}
    # a contagem é de TODAS as ofertas, não das filtradas: é ela que diz o tamanho do buraco, e se
    # encolhesse junto com o filtro deixaria de responder "quantas ainda faltam"
    feitas = [D.fases_feitas(t) for t in pais]
    quantos = u" · ".join(u"%d com %s, %d sem" % (sum(1 for f in feitas if f[k]), r, sum(1 for f in feitas if not f[k]))
                          for k, r in (("compl", u"entregável"), ("bonus", u"bônus"), ("bump", u"order bumps")))
    pais = D.buscar_nome(D.filtrar_fases(pais, compl=compl, bonus=bonus, bump=bump), q)
    grupos = {}
    for t in pais: grupos.setdefault(_data_ticket(t, filhos.get(t["id"], [])), []).append(t)
    dias = [u"segunda", u"terça", u"quarta", u"quinta", u"sexta", u"sábado", u"domingo"]
    corpo = u""
    for data in sorted(grupos, reverse=True):
        ts = sorted(grupos[data], key=lambda t: (ordem.get(t.get("estado"), 4), t["id"]))
        try: d = dt.date.fromisoformat(data); rotulo = u"%s, %s" % (d.strftime("%d/%m/%Y"), dias[d.weekday()])
        except Exception: rotulo = u"sem data"
        itens = u"".join(_item_construcao(t, dia_do_grupo=data).replace(u'</div><div class="right">', _fases_da(t, sorted(filhos.get(t["id"], []), key=lambda x: x["id"])) + u'</div><div class="right">', 1) for t in ts)
        corpo += u'<h2 style="margin:22px 0 10px">%s %s <span class="tag" style="margin-left:6px">%d</span></h2><div class="list">%s</div>' % (ic("clock"), e(rotulo), len(ts), itens)
    if not corpo:
        corpo = u'<div class="empty">%s</div>' % (
            (u'Nenhuma construção com "%s" nesses filtros.' % e(q)) if q else
            (u"Nenhuma construção com esses filtros." if (compl or bonus or bump)
             else u"Nenhuma construção ainda. Aprove uma persona no garimpo."))
    corpo = _filtros_fases(compl, bonus, bump, q, quantos) + corpo
    return pagina(u"Construções", corpo, "construcoes", D.contadores(), sub=u"%d em andamento · agrupadas pelo dia em que terminaram (ou da última atividade)" % sum(1 for t in todos if t.get("estado") == "em_andamento"))


# ---------- 6. adicionar à mão ----------
def adicionar(q="", resultados=None, aviso=""):
    corpo = u""
    if aviso: corpo += u'<div class="dec" style="margin-bottom:12px">%s %s</div>' % (ic("spark"), e(aviso))
    corpo += (u'<form class="filters" method="get" action="/adicionar"><input type="text" name="q" value="%s" placeholder="URL da página ou nome do anunciante" style="flex:1;min-width:260px" autofocus>'
              u'<button class="btn p" type="submit">%s Buscar</button></form>' % (e(q), ic("zoom")))
    if resultados:
        itens = u""
        for c in resultados:
            ja = c.get("ja_avaliada")
            itens += (u'<label class="item" style="cursor:pointer"><input type="checkbox" name="url" value="%s"%s style="width:18px;height:18px;accent-color:var(--br)"><div class="grow"><div class="t">%s</div><div class="m">%s · %s · %s%s</div></div><div class="right">%s</div></label>'
                      % (e(c["url"]), " checked" if (not ja and len(resultados) == 1) else "", e(c.get("titulo") or c["url"]), e(c["url"]), _tag_status(c.get("status_fonte", "")) if c.get("status_fonte") else u"fora da fonte do garimpo", e(u", ".join(c.get("anunciantes") or []) or u"anunciante não identificado"),
                         (u" · score %s · %s anúncios" % (c.get("score"), len(c.get("anuncios") or []))) if c.get("anuncios") else u"",
                         (u'<a class="tag" href="/concepcao/%s">já avaliada: %s</a>' % (e(ja), e(ja))) if ja else u'<span class="tag manual"><i></i>vai entrar como adicionada manualmente</span>'))
        corpo += (u'<form method="post" action="/acao"><input type="hidden" name="acao" value="adicionar"><p class="sub">%d página(s) encontrada(s). Marque as que quer; cada uma vira uma concepção no lote de hoje, avaliada por um agente como as do garimpo (extração, triagem, personas, recomendação de estilos), com a tag "adicionada manualmente".</p>'
                  u'<div class="list">%s</div><div class="row" style="margin:14px 0"><button class="btn p" type="submit">%s Adicionar ao garimpo</button></div></form>' % (len(resultados), itens, ic("plus")))
    elif q:
        corpo += u'<div class="empty">Nada encontrado para "%s".</div>' % e(q)
    manuais = [t for t in D.tickets() if t.get("manual")]
    manuais.sort(key=lambda t: t["id"], reverse=True)
    if manuais:
        rot = {"pendente": u"na fila", "em_andamento": u"agente avaliando", "concluido": u"avaliada", "falhou": u"falhou", "aguardando_humano": u"esperando resposta"}
        itens = u""
        for t in manuais:
            en = t["entrada"]; r = D.registro(t["id"])
            link = (u'<a class="btn" href="/concepcao/%s">%s Abrir</a>' % (e(t["id"]), ic("eye"))) if r else u""
            itens += (u'<div class="item"><div class="nota%s">%s</div><div class="grow"><div class="t">%s</div><div class="m">%s · adicionada em %s · %s%s</div></div><div class="right">%s</div></div>'
                      % (" hi" if r and r.get("aprovado_triagem") else "", e(r.get("nota") if r and r.get("nota") is not None else u"–"), e((r or {}).get("entrada", en).get("titulo") or en["url"]), e(en["url"]), e(en.get("adicionada_em", "")),
                         e(rot.get(t.get("estado"), t.get("estado"))), (u" (passo %d)" % (t.get("passo", 0) + 1)) if t.get("estado") == "em_andamento" else u"", link))
        corpo += u"<h2>%s Adicionadas por você</h2><div class=\"list\">%s</div>" % (ic("pick"), itens)
    return pagina(u"Adicionar oferta", corpo, "adicionar", D.contadores(), sub=u"Cole a URL de uma página de vendas, ou o nome de um anunciante da Biblioteca de Anúncios para ver todas as páginas dele.")


def pastas(aviso=""):
    """Pastas do operador com as concepções guardadas em cada uma."""
    from painel import pastas as P
    ps = P.pastas()
    corpo = u""
    if aviso: corpo += u'<div class="dec" style="margin-bottom:12px">%s %s</div>' % (ic("spark"), e(aviso))
    corpo += (u'<form method="post" action="/acao" class="row" style="gap:8px;margin-bottom:18px"><input type="hidden" name="id" value="-">'
              u'<input type="text" name="nome" placeholder="nome da pasta nova" style="min-width:260px;background:var(--s1);border:1px solid var(--line);color:var(--tx);padding:9px 11px;border-radius:var(--r2);font-family:inherit;font-size:14px">'
              u'<button class="btn p" name="acao" value="pasta_criar">%s Criar pasta</button></form>' % ic("plus"))
    if not ps: corpo += u'<div class="empty">Nenhuma pasta ainda. Crie uma aqui ou guarde uma concepção pela tela dela.</div>'
    for x in ps:
        regs = [D.registro(c) for c in P.itens(x["id"])]; regs = [r for r in regs if r]
        regs.sort(key=lambda r: -(float(r.get("nota") or 0)))
        lista = (u'<div class="list">%s</div>' % u"".join(_item_concepcao(r) for r in regs)) if regs else u'<div class="empty">vazia: abra uma concepção e escolha esta pasta em "Guardar"</div>'
        corpo += (u'<div class="card" id="%s" style="margin-bottom:16px"><div class="row" style="margin-bottom:10px"><h2 style="margin:0">%s %s <span class="tag" style="margin-left:6px">%d</span></h2>'
                  u'<form method="post" action="/acao" class="row right" style="gap:6px"><input type="hidden" name="id" value="%s"><input type="text" name="nome" value="%s" style="width:200px;background:var(--s1);border:1px solid var(--line);color:var(--tx);padding:6px 9px;border-radius:var(--r2);font-family:inherit;font-size:13px">'
                  u'<button class="btn q" name="acao" value="pasta_renomear" style="padding:6px 10px;font-size:13px">renomear</button>'
                  u'<button class="btn q d" name="acao" value="pasta_excluir" style="padding:6px 10px;font-size:13px" onclick="return confirm(&quot;Excluir a pasta %s? As concepções continuam existindo, só saem da pasta.&quot;)">excluir</button></form></div>%s</div>'
                  % (e(x["id"]), ic("folder"), e(x["nome"]), x["n"], e(x["id"]), e(x["nome"]), e(x["nome"]), lista))
    return pagina(u"Pastas", corpo, "pastas", D.contadores(), sub=u"Concepções que você marcou para achar rápido. Cada concepção fica em uma pasta só; guardar noutra é mover.")


def legendas():
    """Mostruário dos modelos de legenda em movimento (mesma frase em cada um)."""
    from construcao import criativos as C
    cards = u""
    for k, nome in C.estilos_legenda():
        v = C.mostruario_legenda(k)
        vid = (u'<video autoplay muted loop playsinline preload="metadata" src="/legenda-video/%s.mp4" style="width:100%%;aspect-ratio:9/16;background:#000;border-radius:var(--r2);display:block"></video>' % e(k)) if v else u'<div class="empty">não consegui gerar a amostra</div>'
        cards += u'<div class="card" style="padding:12px"><div style="font-weight:800;margin-bottom:8px">%s <code style="color:var(--mu);font-size:12px">%s</code></div>%s</div>' % (e(nome.split(":")[0]), e(k), vid)
        cards += u""
    corpo = (u'<p class="sub">A mesma frase em cada modelo, com os tempos de uma narração real. Os vídeos rodam em loop; abra em tela cheia para ver o detalhe. '
             u'O modelo é escolhido por criativo, na tela de criativos da oferta. Diga quais ficam, quais saem e o que mudar em cada um (cor, tamanho, posição): cada modelo é um bloco de 5 linhas na skill.</p>'
             u'<div style="display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:14px">%s</div>' % cards)
    return pagina(u"Modelos de legenda", corpo, "criativos", D.contadores())
