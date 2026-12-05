# -*- coding: utf-8 -*-
"""Refaz os order bumps das ofertas já construídas na regra do operador de 28/09/2026: os bumps ATIVOS do concorrente
(o _bumps.json é o fato: a contagem e os nomes) MAIS exatamente 3 nossos, cada um um produto irmão do principal com
força de oferta principal nova. Um ticket rbump-* por oferta, com prioridade baixa; depois o operador escolhe no painel.

    python3 manutencao/refazer_bumps.py                    só a lista (padrão): não grava nada
    python3 manutencao/refazer_bumps.py 11-mat 05-diag     só as pastas cujo nome contém um dos trechos
    python3 manutencao/refazer_bumps.py --enfileirar       grava um ticket rbump-* por oferta da lista (rode como agentes)
    python3 manutencao/refazer_bumps.py --guardar <oferta_dir> [--rodada N]   o primeiro passo do fluxo refazer-bumps (ver guardar)

RODADA NOVA (29/09/2026): o rbump que já terminou (concluído, falhou ou cancelado) roda de novo só com --de-novo e os
trechos das pastas; o ticket velho vai para fila/_arquivo/<id>.<data>.json (nunca é apagado) e o novo entra com a
rodada seguinte e as instruções do operador para ESTA oferta na entrada "instrucoes" (o preâmbulo do fluxo já as lê):

    python3 manutencao/refazer_bumps.py --de-novo NN-poda-de-fruteiras NN-apicultura --manter-nossos [--enfileirar]
    python3 manutencao/refazer_bumps.py --de-novo NN-poda-de-fruteiras --nossos-novos [--enfileirar]
    python3 manutencao/refazer_bumps.py --de-novo <trecho> --instrucoes "<texto livre>" [--enfileirar]

--manter-nossos: os 3 nossos da rodada anterior (docs/05-bumps-rodada-anterior.md) ficam exatamente como estão, com o
conteúdo completo; --nossos-novos: 3 nossos novos, distantes dos bumps do concorrente. --instrucoes junta um texto seu
(também sem --de-novo, no ticket que for gravado). rbump rodando (em andamento ou com a trava de um agente vivo) é
recusado, e o que ainda está na fila fica como está. Na rodada nova a oferta e as traduções dela andam juntas: se um
ticket de qualquer uma delas ainda mexe na pasta (a produção dos bumps, o entregável completo), todas ficam de fora
desta vez, "ocupada" (decisão do operador em 29/09/2026: pular a que está em produção e as que estão junto dela).

Entram TODAS as pastas de OFERTAS_DIR/CONSTRUCAO com docs/05-bumps.md: construções, as -latam, as traduções -en/-fr
(que herdaram o 05-bumps.md da origem, no idioma dela) e as que já estão certas pelo checkout dele (faltam os 3 nossos).

O ticket: rbump-<slug> quando a oferta é uma construção, rbump-<sufixo>-<slug> quando é tradução (painel/dados.py,
id_derivado), com a entrada da oferta (idioma, moeda e preços do ticket), "origem" apontando para ela, o fluxo
refazer-bumps e prioridade 5, a mais baixa (construções 2, criativos 3, garimpo 4); o despachante sobe um por vez
(MAX_REFAZER). Pasta sem ticket de oferta ganha rbump-<pasta>, com o idioma do sufixo e os preços da tabela dele.
NUNCA sobrescreve: rbump que já existe fica como está e aparece como "já na fila", em qualquer estado. Oferta com
outro ticket na fila ou rodando (a construção, uma fase) fica de fora desta vez: "ocupada". Oferta cujo 05-bumps.md já
passa na conferência de hoje (feita depois da regra nova: a construção ou a tradução já tem o passo bumps) também
fica de fora: "já na regra".

O checkout (passo bumps-checkout, construcao/checkout_concorrente.py --reusar): o salvo na pasta é reaproveitado; a
tradução sem checkout copia o da origem; a rede só quando nada está salvo. A tradução vem depois da origem na fila
(o id da origem ordena antes), então a tradução copia o que o rbump da origem acabou de visitar. A lista diz, por
oferta, qual dos três acontece, e quantos links a rede visitaria (calculado offline pelo pagina.html do garimpo).
"""
import filecmp, io, json, os, shutil, sys, time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor import config
from construcao import bumps as B, checkout_bumps as CB, checkout_concorrente as CC, idiomas as I
from painel import dados as D

FLUXO = "refazer-bumps"
PRIORIDADE = 5                          # a mais baixa da fila: construções 2, criativos 3, garimpo 4
PREFIXO = D.REFAZER_BUMPS               # rbump-
ANTERIOR = os.path.join("docs", "05-bumps-rodada-anterior.md")
BLOQUEADAS = ("kirvano", "wiven")      # respondem 403 a um GET simples (medido em 23/09): o fato sai "inacessivel"
# estados em que outro ticket da mesma pasta ainda vai mexer nela: a oferta fica de fora desta vez
OCUPADO = ("pendente", "em_andamento", "pausado", "aguardando_humano", "aguardando_estilo")
TERMINADO = ("concluido", "falhou", "cancelado")      # o rbump que --de-novo pode rodar de novo
ARQUIVO_FILA = "_arquivo"                            # fila/_arquivo/: o rbump que a rodada nova substituiu (nunca apagado)
MANTER_NOSSOS = (u"mantenha exatamente os 3 bumps nossos da rodada anterior (docs/05-bumps-rodada-anterior.md), com o conteúdo "
                 u"completo de cada um (nome, preço, copy do checkout, descrição, objeção e especificação), sem trocar nenhum; "
                 u"refaça a parte do concorrente pelo _bumps.json de hoje")
NOSSOS_NOVOS = (u"gere 3 bumps nossos novos, distantes dos bumps do concorrente (nenhum no aparelho, público ou sub-nicho de "
                u"um bump dele) e diferentes dos nossos da rodada anterior (docs/05-bumps-rodada-anterior.md)")


class Erro(Exception):
    pass


def _tickets():
    out = []
    if not os.path.isdir(config.FILA_DIR): return out
    for f in sorted(os.listdir(config.FILA_DIR)):
        if not f.endswith(".json") or f.startswith("_"): continue
        try:
            with io.open(os.path.join(config.FILA_DIR, f), encoding="utf-8") as fh: t = json.load(fh)
        except (IOError, OSError, ValueError):
            continue
        if isinstance(t, dict) and t.get("id") and t.get("oferta"): out.append(t)
    return out


def _idioma_da_pasta(nome):
    """O idioma de uma pasta sem ticket, pelo sufixo ('-latam' -> es, '-en', '-fr'); sem sufixo, português."""
    return next((c for c in I.CODIGOS if c != "pt" and nome.endswith(u"-" + I.dados(c)["sufixo"])), "pt")


def _entrada_sem_ticket(nome):
    cod = _idioma_da_pasta(nome); d = I.dados(cod)
    return {"titulo": nome, "idioma": cod, "moeda": d["moeda"], "preco_basico": D.preco_idioma(d, d["preco_basico"]),
            "preco_completo": D.preco_idioma(d, d["preco_completo"])}


def _do_prompt(t):
    """O que o prompt do passo bumps vai receber deste ticket: o contexto do motor (idioma, moeda, básico)."""
    import agente
    c = agente.contexto(json.loads(json.dumps(t)))
    return c["entrada"]


def _plano_checkout(pasta, origem_rb, rb_id):
    """O que o bumps-checkout vai fazer nesta pasta, sem tocar na rede nem gravar nada: (tipo, texto).
    tipo: salvo | origem | rede | sem_pagina."""
    def fato_de(p):
        try:
            f = CB.consolidar(p)
            return u"%s, %d bump(s) ativo(s)" % (f.get("estado"), f.get("total", 0)) + (u" (%s)" % f["motivo"] if f.get("motivo") else u"")
        except Exception as ex:
            return u"erro ao ler: %s" % ex
    if CC.salvo(pasta):
        return u"salvo", u"salvo aqui: %s" % fato_de(pasta)
    for o in CC.origens(pasta):
        if CC.salvo(o):
            return u"origem", u"copia da origem %s: %s" % (os.path.basename(o), fato_de(o))
    def links(p):
        pg = CC.pagina_html(p)
        if not pg: return None
        with io.open(pg, encoding="utf-8", errors="replace") as f: return CC.links(f.read())
    for o in CC.origens(pasta):
        # a origem também vai ser refeita e vem antes na fila: a tradução copia o que ela visitar
        if origem_rb.get(o) and origem_rb[o] < rb_id:
            ls = links(o)
            if ls is not None:
                return u"origem", u"copia da origem %s depois do %s (que visita %d link(s): %s)" % (
                    os.path.basename(o), origem_rb[o], len(ls), u", ".join(sorted(set(CB.plataforma(u) or u"?" for u in ls))) or u"nenhum")
    ls = links(pasta)
    if ls is None:
        return u"sem_pagina", u"sem pagina.html do concorrente: não conferido, só os 3 nossos"
    if not ls:
        return u"rede", u"a página dele não tem link de checkout conhecido: não conferido, só os 3 nossos"
    plats = sorted(set(CB.plataforma(u) or u"?" for u in ls))
    return u"rede", u"rede: %d link(s) (%s)%s" % (len(ls), u", ".join(plats), u"; %s responde 403: deve sair não conferido, "
                                                  u"só os 3 nossos" % u" e ".join(plats) if set(plats) <= set(BLOQUEADAS) else u"")


def _trava_viva(id_):
    """Um agente vivo segura este ticket (a trava fila/<id>.json.lock com o pid de um processo que existe)."""
    lock = os.path.join(config.FILA_DIR, id_ + ".json.lock")
    if not os.path.exists(lock): return False
    try:
        with io.open(lock, encoding="utf-8") as f: pid = int(f.read().split()[1])
        os.kill(pid, 0)
        return True
    except PermissionError:
        return True                                      # o processo existe, só é de outro usuário
    except Exception:
        return False


def rodando(t):
    """O ticket está rodando: em andamento, ou travado por um agente vivo."""
    return bool(t) and (t.get("estado") == "em_andamento" or _trava_viva(t["id"]))


def _rbump_da_pasta(nome, daqui):
    """(o ticket da oferta ou None, o id do rbump) de uma pasta de OFERTAS_DIR/CONSTRUCAO."""
    raiz = next((t for t in daqui if D.eh_raiz(t["id"])), None)
    return raiz, (D.id_derivado(PREFIXO, raiz["id"]) if raiz else PREFIXO + nome)


def texto_instrucoes(pedido, da_construcao=u"", rodada=None):
    """A entrada "instrucoes" do rbump: o que o operador pediu para esta rodada, e depois as da construção da oferta
    (o preâmbulo do fluxo diz qual vale sobre qual)."""
    s = u"PARA ESTA RODADA DOS BUMPS%s, o operador pediu: %s." % ((u" (rodada %d)" % rodada) if rodada else u"",
                                                                  pedido.strip().rstrip(u"."))
    return s + ((u" DA CONSTRUÇÃO DESTA OFERTA: %s" % da_construcao.strip()) if (da_construcao or u"").strip() else u"")


def candidatas(filtro=(), de_novo=False, instrucoes=u""):
    """Uma entrada por pasta de OFERTAS_DIR/CONSTRUCAO com docs/05-bumps.md, as origens antes das traduções.
    Cada uma: pasta, nome, oferta, raiz (o ticket da oferta ou None), id (do rbump), ticket (o rbump a gravar),
    situacao (enfileirar | já na fila | já na regra | ocupada | refazer | rodando), motivo, traducao, checkout
    (tipo, texto), documento, prompt, rodada. `de_novo` roda de novo o rbump terminado ("refazer"); `instrucoes` é o
    pedido do operador para esta rodada, que vai para a entrada "instrucoes" do ticket gravado."""
    raiz_dir = os.path.join(config.OFERTAS_DIR, "CONSTRUCAO")
    if not os.path.isdir(raiz_dir): return []
    ts = _tickets()
    por_oferta = {}
    for t in ts: por_oferta.setdefault(os.path.normpath(t["oferta"]), []).append(t)
    # a oferta e as traduções dela andam juntas na rodada nova: o que ainda mexe numa segura todas (a família é o slug
    # do rbump sem o idioma, 'rbump-fr-x-latam' -> 'x-latam'); o rbump não conta, a rodada nova grava vários de uma vez
    familia_ocupada = {}
    if de_novo:
        for nome in sorted(os.listdir(raiz_dir)):
            daqui = por_oferta.get(os.path.normpath(os.path.join("CONSTRUCAO", nome)), [])
            _, id_ = _rbump_da_pasta(nome, daqui)
            for t in daqui:
                if not D.eh_refazer(t["id"]) and t.get("estado", "pendente") in OCUPADO:
                    familia_ocupada.setdefault(D.slug_base(id_), []).append(u"%s %s" % (t["id"], t.get("estado", "pendente")))
    regs = []
    for nome in sorted(os.listdir(raiz_dir)):
        pasta = os.path.join(raiz_dir, nome)
        if not os.path.isfile(B.caminho(pasta)): continue
        if filtro and not any(f in nome for f in filtro): continue
        oferta = os.path.join("CONSTRUCAO", nome)
        daqui = por_oferta.get(os.path.normpath(oferta), [])
        raiz, id_ = _rbump_da_pasta(nome, daqui)
        ja = D.ticket(id_)
        entrada = dict(raiz.get("entrada") or {}) if raiz else (dict(ja.get("entrada") or {}) if ja else _entrada_sem_ticket(nome))
        if entrada.pop("instrucoes_rodada", None) is not None:
            entrada["instrucoes"] = u""                  # o pedido da rodada de antes (pasta sem ticket) não passa para a nova
        rodada = None
        if ja and de_novo:
            try: rodada = int((ja.get("entrada") or {}).get("rodada") or 1) + 1
            except (TypeError, ValueError): rodada = 2
            entrada["rodada"] = rodada
        if instrucoes:
            base = (raiz.get("entrada") or {}).get("instrucoes", u"") if raiz else u""
            entrada.update(instrucoes=texto_instrucoes(instrucoes, base, rodada), instrucoes_rodada=instrucoes)
        novo = {"id": id_, "oferta": oferta, "fluxo": FLUXO, "prioridade": PRIORIDADE, "estado": "pendente", "passo": 0,
                "entrada": entrada, "criado_por": "manutencao/refazer_bumps.py"}
        if raiz: novo["origem"] = raiz["id"]
        ocup = [t for t in daqui if t["id"] != id_ and t.get("estado", "pendente") in OCUPADO]
        fmt = B.formato(pasta); bs = B.ler(pasta)
        do_prompt = _do_prompt(novo)
        graves = [d for d in B.divergencias(pasta, estrito=True, basico=do_prompt.get("preco_basico"), moeda=do_prompt.get("moeda"),
                                          idioma=do_prompt.get("lang"))
                  if not d["aviso"]]
        if ja and de_novo and rodando(ja):
            situacao, motivo = u"rodando", u"%s está rodando (%s, passo %s): recusado, rode de novo quando ele terminar" % (
                id_, ja.get("estado"), ja.get("passo", 0))
        elif ja and de_novo and ja.get("estado") in TERMINADO and ocup:
            situacao, motivo = u"ocupada", u"; ".join(u"%s %s" % (t["id"], t.get("estado", "pendente")) for t in ocup)
        elif ja and de_novo and ja.get("estado") in TERMINADO:
            situacao, motivo = u"refazer", u"%s %s (passo %s) vai para fila/%s/ e o novo entra na rodada %d" % (
                id_, ja.get("estado"), ja.get("passo", 0), ARQUIVO_FILA, rodada)
        elif ja:
            situacao, motivo = u"já na fila", u"%s já existe (%s, passo %s): não é sobrescrito" % (id_, ja.get("estado"), ja.get("passo", 0))
        elif not graves:
            situacao, motivo = u"já na regra", u"o 05-bumps.md de hoje já passa na conferência (a regra de 28/09/2026): nada a refazer"
        elif ocup:
            situacao, motivo = u"ocupada", u"; ".join(u"%s %s" % (t["id"], t.get("estado", "pendente")) for t in ocup)
        else:
            situacao, motivo = u"enfileirar", u""
        junto = familia_ocupada.get(D.slug_base(id_))
        if junto and situacao in (u"refazer", u"enfileirar"):
            situacao, motivo = u"ocupada", u"junto com a oferta em produção: %s (a oferta e as traduções dela andam juntas)" % u"; ".join(junto)
        traducao = bool(raiz and (raiz["id"].startswith("trad-") or (raiz.get("entrada") or {}).get("origem_dir")))
        material = D.ticket(D.id_derivado("bump-", raiz["id"] if raiz else id_))
        regs.append({"pasta": pasta, "nome": nome, "oferta": oferta, "raiz": raiz, "id": id_, "ticket": novo,
                     "situacao": situacao, "motivo": motivo, "traducao": traducao, "prompt": do_prompt,
                     "sem_ticket": not raiz, "material": material, "rodada": rodada, "anterior": ja,
                     "documento": u"%s, %d bump(s): %d do concorrente, %d nossos%s; conferência de hoje: %s" % (
                         fmt or u"?", len(bs), len([b for b in bs if b["origem"] == u"concorrente"]),
                         len([b for b in bs if b["origem"] == u"nosso"]),
                         (u", %d sem origem" % len([b for b in bs if b["origem"] not in (u"concorrente", u"nosso")]))
                         if any(b["origem"] not in (u"concorrente", u"nosso") for b in bs) else u"",
                         (u"reprova (%d %s)" % (len(graves), u"item" if len(graves) == 1 else u"itens")) if graves else u"passa")})
    # a lista mostra as construções primeiro e as traduções no fim; na fila, quem põe a origem antes é o id dela
    regs.sort(key=lambda r: (r["traducao"], r["nome"]))
    origem_rb = dict((r["pasta"], r["id"]) for r in regs if r["situacao"] in (u"enfileirar", u"já na fila", u"refazer"))
    for r in regs:
        r["checkout"] = _plano_checkout(r["pasta"], origem_rb, r["id"])
    return regs


def _dono_ok():
    """Quem grava o ticket tem de ser o dono da fila: ticket de root o agente (usuário agentes) não regrava."""
    try: return not hasattr(os, "geteuid") or os.geteuid() == os.stat(config.FILA_DIR).st_uid
    except OSError: return True


def gravar(r):
    """Cria o ticket do rbump sem sobrescrever nada (O_EXCL: existindo, devolve False)."""
    p = os.path.join(config.FILA_DIR, r["id"] + ".json")
    t = dict(r["ticket"], criado_em=time.strftime("%Y-%m-%d %H:%M:%S"))
    try: fd = os.open(p, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o664)
    except FileExistsError: return False
    with io.open(fd, "w", encoding="utf-8") as f: f.write(json.dumps(t, ensure_ascii=False, indent=1))
    return True


def arquivar(id_):
    """Move fila/<id>.json para fila/_arquivo/<id>.<data>.json, sem apagar nem sobrescrever nada; devolve o caminho novo.
    A pasta _arquivo/ não termina em .json: quem lê a fila (despachante, agente, painel, bot) não a enxerga."""
    origem = os.path.join(config.FILA_DIR, id_ + ".json")
    pasta = os.path.join(config.FILA_DIR, ARQUIVO_FILA)
    os.makedirs(pasta, exist_ok=True)
    base = u"%s.%s" % (id_, time.strftime("%Y%m%d-%H%M%S"))
    alvo, k = os.path.join(pasta, base + u".json"), 2
    while os.path.exists(alvo):
        alvo, k = os.path.join(pasta, u"%s-%d.json" % (base, k)), k + 1
    os.rename(origem, alvo)
    return alvo


def refazer(r):
    """A rodada nova de um rbump terminado: relê o ticket (se voltou a rodar ou saiu do estado terminado, recusa), move o
    velho para fila/_arquivo/ e grava o novo, com "refeito_de" apontando para o arquivado. Devolve (ok, texto)."""
    atual = D.ticket(r["id"])
    if atual and (rodando(atual) or atual.get("estado") not in TERMINADO):
        return False, u"recusado: %s está %s (passo %s) agora" % (r["id"], atual.get("estado"), atual.get("passo", 0))
    t = dict(r["ticket"])
    if atual:
        t["refeito_de"] = os.path.relpath(arquivar(r["id"]), config.FILA_DIR).replace(os.sep, u"/")
    if not gravar(dict(r, ticket=t)):
        return False, u"não gravado: fila/%s.json apareceu no meio do caminho%s" % (
            r["id"], (u" (o de antes está em fila/%s)" % t["refeito_de"]) if t.get("refeito_de") else u"")
    return True, u"gravado: fila/%s.json, rodada %s%s" % (r["id"], r.get("rodada") or 1,
                                                         (u" (o de antes: fila/%s)" % t["refeito_de"]) if t.get("refeito_de") else u"")


def _antes_da_rodada(oferta_dir, n):
    return os.path.join(oferta_dir, "docs", u"05-bumps-antes-da-rodada-%d.md" % n)


def _rodada(valor):
    """O número da rodada do ticket ({rodada} da entrada); sem ele (o placeholder cru, vazio ou 1), a primeira: None."""
    try: n = int(str(valor or u"").strip())
    except ValueError: return None
    return n if n >= 2 else None


def guardar(oferta_dir, rodada=None):
    """O primeiro passo do fluxo refazer-bumps. Guarda o docs/05-bumps.md de antes em docs/05-bumps-rodada-anterior.md
    e apaga o 05-bumps-conferencia.txt velho: o prompt do passo bumps manda corrigir o que esse arquivo lista, e ele
    seria lido como se fosse a conferência da tentativa anterior deste ticket.

    Primeira rodada (sem `rodada`): só na primeira vez (rodar de novo não troca a cópia pela versão já refeita).
    Rodada N (a partir de 2, a de --de-novo): o 05-bumps.md de agora é o que a rodada N-1 entregou, e é ele que o operador
    manda manter ou trocar. Ele fica em docs/05-bumps-antes-da-rodada-N.md (uma vez só: a retomada do mesmo ticket não
    troca pela versão já refeita) e vira o 05-bumps-rodada-anterior.md; a cópia que estava lá antes não se perde, fica em
    docs/05-bumps-antes-da-rodada-<N-1>.md. Nada é apagado além da conferência velha."""
    atual, anterior = B.caminho(oferta_dir), os.path.join(oferta_dir, ANTERIOR)
    n = _rodada(rodada)
    if n:
        foto = _antes_da_rodada(oferta_dir, n)
        if not os.path.exists(foto):
            if not os.path.isfile(atual):
                print(u"sem docs/05-bumps.md de antes: nada a guardar")
            else:
                shutil.copy2(atual, foto)
                print(u"guardado: %s (o que a rodada %d entregou)" % (os.path.relpath(foto, oferta_dir), n - 1))
        if os.path.exists(foto):
            if os.path.exists(anterior) and filecmp.cmp(foto, anterior, shallow=False):
                print(u"%s já é o documento de antes da rodada %d: mantido" % (ANTERIOR, n))
            else:
                if os.path.exists(anterior) and not any(
                        filecmp.cmp(os.path.join(oferta_dir, "docs", f), anterior, shallow=False)
                        for f in os.listdir(os.path.join(oferta_dir, "docs")) if f.startswith(u"05-bumps-antes-da-rodada-")):
                    velha, k = _antes_da_rodada(oferta_dir, n - 1), 2
                    while os.path.exists(velha):
                        velha, k = _antes_da_rodada(oferta_dir, n - 1)[:-3] + u"-%d.md" % k, k + 1
                    shutil.copy2(anterior, velha)
                    print(u"a cópia da rodada de antes ficou em %s" % os.path.relpath(velha, oferta_dir))
                shutil.copy2(foto, anterior)
                print(u"guardado: %s (o documento da rodada %d, para a rodada %d)" % (ANTERIOR, n - 1, n))
    elif os.path.isfile(atual) and not os.path.exists(anterior):
        shutil.copy2(atual, anterior)
        print(u"guardado: %s" % ANTERIOR)
    elif os.path.exists(anterior):
        print(u"%s já existia: mantido" % ANTERIOR)
    else:
        print(u"sem docs/05-bumps.md de antes: nada a guardar")
    conf = os.path.join(oferta_dir, B.CONFERENCIA)
    if os.path.exists(conf):
        os.remove(conf)
        print(u"apagado: %s (era da rodada anterior)" % B.CONFERENCIA)
    return 0


def ler_args(args):
    """{"enfileirar", "de_novo", "instrucoes", "filtro"} da linha de comando; Erro com o motivo."""
    op = {"enfileirar": False, "de_novo": False, "instrucoes": [], "filtro": [], "presets": []}
    i = 0
    while i < len(args):
        a = args[i]; i += 1
        if a == "--enfileirar": op["enfileirar"] = True
        elif a == "--de-novo": op["de_novo"] = True
        elif a == "--manter-nossos": op["presets"].append(a); op["instrucoes"].append(MANTER_NOSSOS)
        elif a == "--nossos-novos": op["presets"].append(a); op["instrucoes"].append(NOSSOS_NOVOS)
        elif a == "--instrucoes":
            if i >= len(args) or not args[i].strip() or args[i].startswith("--"):
                raise Erro(u"--instrucoes pede o texto")
            op["instrucoes"].append(args[i].strip()); i += 1
        elif a.startswith("--"):
            raise Erro(u"opção desconhecida: %s (use --enfileirar, --de-novo, --manter-nossos, --nossos-novos, --instrucoes "
                       u"\"<texto>\", ou nada para só listar)" % a)
        else: op["filtro"].append(a)
    if len(op["presets"]) > 1:
        raise Erro(u"--manter-nossos e --nossos-novos se contradizem: escolha um")
    if op["de_novo"] and not op["filtro"]:
        raise Erro(u"--de-novo pede os trechos das pastas (rodar todas de novo de uma vez não é permitido)")
    op["instrucoes"] = u"; ".join(x.rstrip(u". ") for x in op["instrucoes"])
    return op


def main(args):
    if args[:1] == ["--guardar"]:
        if len(args) == 2: return guardar(args[1])
        if len(args) == 4 and args[2] == "--rodada": return guardar(args[1], args[3])
        print(u"uso: python3 manutencao/refazer_bumps.py --guardar <oferta_dir> [--rodada N]"); return 2
    try:
        op = ler_args(args)
    except Erro as ex:
        print(u"%s" % ex); return 2
    enfileirar, filtro, de_novo = op["enfileirar"], op["filtro"], op["de_novo"]
    if enfileirar and not _dono_ok():
        print(u"rode como o dono da fila (sudo -u agentes ...): o ticket gravado por outro usuário o agente não regrava")
        return 2
    regs = candidatas(filtro, de_novo=de_novo, instrucoes=op["instrucoes"])
    raiz = os.path.join(config.OFERTAS_DIR, "CONSTRUCAO")
    print(u"refazer os order bumps na regra de 28/09/2026: %d pasta(s) com docs/05-bumps.md em %s%s" % (
        len(regs), raiz, u"" if enfileirar else u" (só a lista: nada é gravado; --enfileirar grava os tickets)"))
    if de_novo: print(u"rodada nova (--de-novo): o rbump terminado vai para fila/%s/ e um novo entra no lugar" % ARQUIVO_FILA)
    if op["instrucoes"]: print(u"instruções do operador para esta rodada: %s" % op["instrucoes"])
    gravados = 0
    for r in regs:
        pr = r["prompt"]
        print(u"[%s] %s | %s | oferta: %s | %s, %s, básico %s" % (
            r["situacao"], r["id"], r["oferta"], (r["raiz"] or {}).get("id") or u"(sem ticket)",
            pr.get("idioma_nome"), pr.get("moeda"), pr.get("preco_basico")))
        print(u"    checkout: %s" % r["checkout"][1])
        print(u"    05-bumps.md hoje: %s" % r["documento"])
        if r["situacao"] == u"ocupada": print(u"    fora desta vez, outro ticket mexe nesta pasta: %s" % r["motivo"])
        elif r["motivo"]: print(u"    %s" % r["motivo"])
        if r["sem_ticket"]: print(u"    sem ticket da oferta: idioma pelo sufixo da pasta e preços da tabela do idioma (confira); a escolha é feita na página do rbump")
        if r["material"]: print(u"    atenção: %s já existe (material pedido com a lista antiga)" % r["material"]["id"])
        if enfileirar and r["situacao"] == u"enfileirar":
            if gravar(r): gravados += 1; print(u"    gravado: fila/%s.json" % r["id"])
            else: print(u"    não gravado: fila/%s.json apareceu no meio do caminho" % r["id"])
        elif enfileirar and r["situacao"] == u"refazer":
            ok, txt = refazer(r)
            gravados += 1 if ok else 0
            print(u"    %s" % txt)
    conta = lambda chave, valor: sum(1 for r in regs if r[chave] == valor)
    tipos = {}
    for r in regs:
        if r["situacao"] in (u"enfileirar", u"refazer"): tipos[r["checkout"][0]] = tipos.get(r["checkout"][0], 0) + 1
    print(u"resumo: %d oferta(s): %d a enfileirar, %d já na fila, %d já na regra, %d ocupada(s)%s | checkout das que entram: "
          u"%d salvo na pasta, %d da origem, %d pela rede, %d sem página | %d tradução(ões), %d sem ticket da oferta%s" % (
              len(regs), conta("situacao", u"enfileirar"), conta("situacao", u"já na fila"), conta("situacao", u"já na regra"),
              conta("situacao", u"ocupada"),
              (u", %d a refazer, %d rodando (recusada%s)" % (conta("situacao", u"refazer"), conta("situacao", u"rodando"),
                                                            u"" if conta("situacao", u"rodando") == 1 else u"s")) if de_novo else u"",
              tipos.get(u"salvo", 0), tipos.get(u"origem", 0), tipos.get(u"rede", 0), tipos.get(u"sem_pagina", 0),
              sum(1 for r in regs if r["traducao"]), sum(1 for r in regs if r["sem_ticket"]),
              (u" | gravados: %d" % gravados) if enfileirar else u""))
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
