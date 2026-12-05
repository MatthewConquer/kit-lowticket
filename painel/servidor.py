# -*- coding: utf-8 -*-
"""Painel do operador. Um processo só, sem dependências, em localhost (túnel SSH do PC).

    python3 servidor.py            porta PAINEL_PORTA (padrão 8080); PAINEL_BIND (padrão 127.0.0.1); senha opcional (PAINEL_SENHA)

Rotas: /  (início: o que espera você)  /garimpo[/<lote>]  /concepcao/<id>  /construcoes  /construcao/<id>
       /arq/<caminho relativo a OFERTAS_DIR>  (arquivos das ofertas, só leitura)   /zip/<id>   /zip-bumps/<id>[?paginas=1]   POST /acao
Ações: aprovar, descartar_ideia, descartar, reabrir (concepção); entregavel_completo, produzir_bonus, produzir_bumps, projetar_upsell, retomar, levar_idioma (construção).
"""
import base64, io, mimetypes, os, re, sys, time, urllib.parse, zipfile
from http.server import ThreadingHTTPServer, BaseHTTPRequestHandler
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor import config, humano, notificacoes, telegram
from construcao import idiomas
from motor import parar
from painel import dados as D, telas, tela_estilos, tela_pagina, tela_pagina_app, tela_criativos, tela_contas, tela_laboratorio, tela_editor, estilos as E
from painel.ui import pagina, e
from painel import ui as _ui

USUARIO = os.environ.get("PAINEL_USUARIO", "operador")
SENHA = os.environ.get("PAINEL_SENHA", "")
# Vários usuários: PAINEL_USUARIOS="voce:senha1,socio:senha2" (tem precedência sobre PAINEL_USUARIO/SENHA)
USUARIOS = {u.split(":", 1)[0].strip(): u.split(":", 1)[1] for u in os.environ.get("PAINEL_USUARIOS", "").split(",") if ":" in u} or ({USUARIO: SENHA} if SENHA else {})
SEGREDO = os.environ.get("PAINEL_SEGREDO") or (os.environ.get("TELEGRAM_BOT_TOKEN", "") + "painel")
import hmac, hashlib, threading
_ator = threading.local()

# como cada escolha de mockup se chama na mensagem que o operador lê quando falta a confirmação
NOME_MOCKUP = {"mockup_principal": u"mockup principal", "mockup_bonus": u"mockup dos bônus",
               "mockup_completo": u"arranjo do completo"}


def ator(): return getattr(_ator, "nome", "") or "operador"


_ui.ator = lambda: getattr(_ator, "nome", "")


def _assinar(nome): return hmac.new(SEGREDO.encode(), nome.encode("utf-8"), hashlib.sha256).hexdigest()[:32]


def _json_seguro(s):
    import json as _j
    try:
        v = _j.loads(s or "[]"); return v if isinstance(v, list) else []
    except Exception: return []


def registrar(ac, id_, extra=""):
    """Quem fez o quê: logs/painel-acoes.log (uma linha por ação)."""
    try:
        with io.open(os.path.join(config.LOGS_DIR, "painel-acoes.log"), "a", encoding="utf-8") as f:
            f.write(u"%s\t%s\t%s\t%s\t%s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"), ator(), ac, id_, extra))
    except Exception: pass


def tela_login(erro="", volta="/"):
    corpo = (u'<style>.lg{max-width:360px;margin:8vh auto 0;background:var(--s1);border:1px solid var(--line);border-radius:var(--r);padding:24px}.lg input{width:100%%;background:var(--s2);border:1px solid var(--line);color:var(--tx);padding:10px 12px;border-radius:var(--r2);font-family:inherit;font-size:15px;margin:6px 0 14px}</style>'
             u'<form class="lg" method="post" action="/login"><input type="hidden" name="volta" value="%s">%s<label class="sub">Usuário</label><input type="text" name="usuario" autofocus autocomplete="username">'
             u'<label class="sub">Senha</label><input type="password" name="senha" autocomplete="current-password"><button class="btn p" type="submit" style="width:100%%;justify-content:center">Entrar</button></form>'
             % (e(volta), (u'<div class="dec no" style="margin-bottom:12px">%s</div>' % e(erro)) if erro else u""))
    return pagina(u"Entrar", corpo, "", {}, sub=u"Painel dos agentes. Acesso só pela rede privada.", com_sino=False)
PORTA = int(os.environ.get("PAINEL_PORTA", "8080"))
BIND = os.environ.get("PAINEL_BIND", "127.0.0.1")
FLUXO_CONSTRUCAO = os.environ.get("FLUXO_CONSTRUCAO", "construir-oferta")


def levar_idioma(t, cod):
    """Cria a construção da mesma oferta em outro idioma (fluxo levar-idioma), partindo desta, que já está pronta."""
    if cod not in idiomas.CODIGOS: return u"idioma desconhecido"
    de = idiomas.de_entrada(t["entrada"])
    if cod == de: return u"esta oferta já está em %s" % idiomas.dados(de)["idioma_nome"]
    if not D.construcao_pronta(t): return u"a página desta oferta ainda não está pronta"
    d = idiomas.dados(cod); slug = D.slug_base(t["id"]); novo = "trad-" + d["sufixo"] + "-" + slug
    if os.path.exists(os.path.join(config.FILA_DIR, novo + ".json")): return u"já existe: " + novo
    titulo = t["entrada"].get("titulo") or t["id"]
    # sem as chaves de idioma da origem (lang, skill, simbolo...): viajando, o espanhol vencia o idioma novo
    entrada = dict(idiomas.sem_idioma(t["entrada"]), idioma=cod, modo="traducao", origem_id=t["id"], origem_dir=D.pasta_oferta(t), origem_idioma=de,
                   moeda=d["moeda"], preco_basico=D.preco_idioma(d, d["preco_basico"]), preco_completo=D.preco_idioma(d, d["preco_completo"]),
                   preco_basico_num=d["preco_basico"], preco_completo_num=d["preco_completo"],
                   titulo=u"%s (%s)" % (titulo, d["tag"]))
    # nasce pendente, e não aguardando_estilo: os estilos da origem viajam na entrada e o entregável traduzido segue os mesmos
    D.salvar_json(os.path.join(config.FILA_DIR, novo + ".json"),
                  {"id": novo, "oferta": os.path.join("CONSTRUCAO", slug + "-" + d["sufixo"]), "fluxo": "levar-idioma",
                   "prioridade": 2, "origem": t["id"], "entrada": entrada, "estado": "pendente", "passo": 0})
    telegram.avisar(u"Tradução pedida por %s: %s vai para %s (ticket %s)" % (ator(), titulo, d["idioma_nome"], novo))
    return None


def produzir_bumps(t, form):
    """Cria o ticket que produz o material dos order bumps que o operador marcou no cartão da construção.

    Só os marcados entram em entrada["bumps_escolhidos"]; nenhum marcado não vira ticket vazio, vira recado.
    A caixa manda o id do bump ('01-kit-da-coluna'), porque o número se repete nos documentos antigos.
    Enquanto o rbump- da oferta (refazer os bumps na regra nova) não termina, o documento é o antigo: recado.
    """
    from construcao import bumps as B
    pasta = D.pasta_oferta(t)
    rb = D.refazendo_bumps(t)
    if rb:
        return (u"os bumps desta oferta estão sendo refeitos na regra nova (%s: %s); a escolha abre quando ele terminar"
                % (rb["id"], rb.get("estado", u"")))
    todos = B.ler(pasta)
    if not todos:
        if B.pulado(pasta) and B.nao_viu(pasta):
            return u"não foi possível ver o checkout do concorrente, então não há bump a produzir (%s)" % B.motivo(pasta)
        return (u"o concorrente não tinha order bump no checkout, então não há material a produzir"
                if B.pulado(pasta) else u"esta oferta ainda não tem order bumps em docs/05-bumps.md")
    if not D.construcao_pronta(t): return u"a página desta oferta ainda não está pronta"
    marcados = B.escolhidos(pasta, (form or {}).get("bumps", []))
    if not marcados: return u"marque pelo menos um order bump para produzir"
    novo = D.id_derivado("bump-", t["id"])
    if os.path.exists(os.path.join(config.FILA_DIR, novo + ".json")): return u"já existe: " + novo
    entrada = dict(t["entrada"], bumps_escolhidos=marcados, bumps_texto=B.texto(marcados))
    D.salvar_json(os.path.join(config.FILA_DIR, novo + ".json"),
                  {"id": novo, "oferta": t["oferta"], "fluxo": "produzir-bumps", "prioridade": 2,
                   "entrada": entrada, "estado": "pendente", "passo": 0, "origem": t["id"]})
    conc = len([b for b in marcados if b.get("origem") == u"concorrente"])
    nossos = len([b for b in marcados if b.get("origem") == u"nosso"])
    telegram.avisar(u"Material dos order bumps liberado por %s: %s, %d de %d bumps (%d do concorrente, %d nossos) (ticket %s)"
                    % (ator(), t["entrada"].get("titulo") or t["id"], len(marcados), len(todos), conc, nossos, novo))
    return None


def virar_oferta(t, form):
    """Cria a OFERTA que sai de um order bump já produzido desta oferta.

    Oferta normal, igual todas as outras: mesmo fluxo, mesmo primeiro passo, mesma tela de estilos e a
    mesma concepção, porque ela é outra persona da mesma concepção, como o `-p2` que já existia. Nada
    no sistema a trata diferente depois. O que ela tem de diferente cabe em dois campos que toda
    construção já tem: a modelagem, porque a persona e a promessa são do bump, e as instruções, que o
    preâmbulo injeta e que contam ao agente onde está o material que o bump já tem escrito.

    Só bump pronto, que é pasta com PDF: o que o operador mandou produzir e deixou de ser ideia.
    """
    from construcao import oferta_do_bump as P
    bump_id = ((form or {}).get("bump") or [u""])[0]
    b = next((x for x in D.bumps_que_viram_oferta(t) if x["id"] == bump_id), None)
    if not b:
        return u"esse order bump ainda não foi produzido"
    novo = b["oferta_id"]
    # por arquivo, como o levar_idioma faz: o ticket lido devolve None quando o JSON está pela metade
    # (o salvar_json trunca e escreve, e o painel é multi-thread), e None lido como "não existe" fazia a
    # oferta nova passar por cima do ticket do vizinho, levando com ele os estilos e o preço escolhidos
    if os.path.exists(os.path.join(config.FILA_DIR, novo + ".json")):
        return (u"já existe: %s (abra para ver de qual bump ela saiu; dois bumps com o mesmo número dão o "
                u"mesmo id, e aí renomeie a pasta de um deles em Bumps/)" % novo)
    if b["planilha"]:
        return u"planilha não vira oferta por este caminho, porque ela não tem índice de páginas para crescer"
    pasta = D.pasta_oferta(t)
    alvo_n, unidade, _fonte = P.alvo(pasta, (t.get("entrada") or {}).get("titulo") or u"")
    if not alvo_n:
        return (u"não consegui ler quantas peças esta oferta entrega: escreva a linha do produto no "
                u"docs/08-entregavel.md dela (**Produto:** +N Peças) ou ponha o número no título dela")
    unidade = P.unidade_do_bump(b["nome"], unidade)
    # a entrada da oferta de origem viaja inteira, menos o que é dela e não da nova. O TICKET fica:
    # regra do operador (05/11/2026), o preço da oferta nova segue o da oferta originária, e não o do
    # bump, que era preço de bump. Os estilos também, e a tela de estilos abre com eles marcados.
    en = dict(t["entrada"])
    for k in ("bumps_escolhidos", "bumps_texto",
              # a oferta que sai de um bump de uma tradução é oferta própria, não tradução de nada: com
              # estas chaves o saidas_ok compararia a saída dela com a da oferta raiz, o refazer_bumps a
              # classificaria como tradução e o painel a apontaria para a oferta errada
              "origem_dir", "origem_id", "origem_idioma"):
        en.pop(k, None)
    if en.get("modo") == "traducao":
        en["modo"] = "persona"
    # 'concorrente' quer dizer "ingira as páginas dele e grave um estilo novo", e esta oferta não
    # reingere nada: usa a folha que a de origem já ingeriu, cujo nome está no docs/07-estilo.md dela
    folha = P.estilo_da_mae(pasta)
    if folha:
        en["estilo_entregavel"] = folha
        en["estilos"] = dict(en.get("estilos") or {}, entregavel=folha)
    en["modelagem"] = P.modelagem(b, b["tese"], alvo_n)
    en["titulo"] = en["modelagem"]["headline"]
    en["instrucoes"] = P.instrucoes(b, pasta, alvo_n, unidade)
    # nasce pendente, e não aguardando_estilo, pelo mesmo motivo do levar_idioma: os estilos da oferta de
    # origem viajam na entrada e o ticket também, então a tela de estilos abriria com tudo marcado e sem nada
    # para perguntar. Num idioma que não é o português ela ainda exigiria digitar CONFIRMAR no pop-up do
    # entregável do concorrente, por uma decisão tomada quando a oferta de ORIGEM foi construída: esta aqui
    # não copia nada, usa a folha que já está no cofre. A entrada segue editável enquanto o passo for 0.
    # Sem o campo origem, que faria o versoes() dela devolver as traduções da oferta de origem como se fossem dela
    D.salvar_json(os.path.join(config.FILA_DIR, novo + ".json"),
                  {"id": novo, "oferta": os.path.join("CONSTRUCAO", novo[len("constr-"):]),
                   "fluxo": FLUXO_CONSTRUCAO, "prioridade": 2, "entrada": en,
                   "estado": "pendente", "passo": 0})
    registrar("virar_oferta", t["id"], b["id"])
    telegram.avisar(u"Order bump virou oferta por %s: %s (bump %s de %s, %s), promessa de %d %s, como “%s”. Os estilos e o ticket vieram da oferta de origem, então ela já entrou na fila; para trocar a headline, pause antes de o primeiro passo rodar (ticket %s)."
                    % (ator(), b["nome"], b["id"], t["entrada"].get("titulo") or t["id"], b["preco"] or u"sem preço",
                       alvo_n, unidade, en["titulo"], novo))
    return None

def acao_construcao(id_, ac, idioma="", form=None):
    """Fases liberadas pelo operador depois de verificar a página: entregável completo, material dos bônus e tradução; ou pausar, retomar."""
    t = D.ticket(id_)
    if not t: return u"ticket de construção não encontrado"
    if ac == "pausar":
        if t.get("estado") not in ("pendente", "em_andamento"): return u"esta construção não está na fila nem rodando"
        # grava o estado ANTES de matar: pausado o despachante não pega de volta
        t["estado"] = "pausado"; D.salvar_json(os.path.join(config.FILA_DIR, id_ + ".json"), t)
        alvos, teimosos = parar.parar_ticket(id_)
        aviso = u"construção pausada" + (u"; %d processo(s) parado(s)" % len(alvos) if alvos else u" (nenhum agente estava rodando)")
        if form is not None: form["_aviso"] = [aviso]
        telegram.avisar(u"%s: pausada por %s no passo %d (%d processos parados)" % (id_, ator(), t.get("passo", 0) + 1, len(alvos)))
        return None
    if ac == "responder":
        # o ticket de um passo humano é derivado (app-...), nunca raiz: isto precisa ser atendido
        # antes do portão eh_raiz lá embaixo, que existe para barrar fase nova pedida de um
        # derivado. Responder não pede fase nenhuma, só devolve o ticket para a fila.
        ok, recado = humano.responder(id_, (form or {}).get("resposta", [""])[0])
        if not ok: return recado
        if form is not None: form["_aviso"] = [recado]
        telegram.avisar(u"%s: respondida por %s no painel (passo %d): %s"
                        % (id_, ator(), t.get("passo", 0) + 1, (form or {}).get("resposta", [""])[0].strip()[:300]))
        return None
    if ac == "retomar":
        if t.get("estado") in ("falhou", "pausado", "cancelado"):
            t["estado"] = "pendente"; D.salvar_json(os.path.join(config.FILA_DIR, id_ + ".json"), t)
            if form is not None: form["_aviso"] = [u"construção na fila de novo, no passo %d" % (t.get("passo", 0) + 1)]
            telegram.avisar(u"%s: retomada pedida por você (passo %d)" % (id_, t.get("passo", 0) + 1))
        return None
    # idioma, bumps e fases 2/3 saem da construção ou da tradução, nunca de um derivado (compl-fr-x viraria trad-en-fr-x).
    # A exceção é o rbump- de uma pasta sem ticket de oferta: a escolha dos bumps refeitos só tem onde ser feita nele
    # (bump-<slug>, o mesmo id que sairia da construção)
    sem_oferta = ac == "produzir_bumps" and D.eh_refazer(id_) and not t.get("origem")
    if not D.eh_raiz(id_) and not sem_oferta: return u"isto sai da oferta, não de %s: abra %s" % (id_, t.get("origem") or u"a construção dela")
    if ac == "levar_idioma": return levar_idioma(t, (idioma or "").lower())
    if ac == "produzir_bumps": return produzir_bumps(t, form)
    # o botão já sai apagado antes da página; isto segura o POST que chega mesmo assim (aba velha, duplo clique)
    if not D.construcao_pronta(t): return u"a página desta oferta ainda não está pronta"
    if ac == "virar_oferta": return virar_oferta(t, form)
    if ac == "projetar_upsell":
        # quem escolhe a oferta que vai ter upsell é o dono, a dedo, neste formulário: a fase não ranqueia
        from construcao import upsell as UP
        tid, erro = UP.criar(t, form or {})
        if erro: return erro
        telegram.avisar(u"Upsell em app liberado por %s: %s (ticket %s)"
                        % (ator(), t["entrada"].get("titulo") or id_, tid))
        if form is not None: form["_aviso"] = [u"upsell em app na fila: " + tid]
        return None
    prefixo, fluxo = ("compl-", "completar-entregavel") if ac == "entregavel_completo" else ("bonus-", "produzir-bonus")
    # a oferta traduzida já tem as páginas escritas, no idioma da origem: o fluxo dela traduz em vez de escrever
    if id_.startswith("trad-"): fluxo += "-idioma"
    novo = D.id_derivado(prefixo, id_)
    if os.path.exists(os.path.join(config.FILA_DIR, novo + ".json")): return u"já existe: " + novo
    D.salvar_json(os.path.join(config.FILA_DIR, novo + ".json"), {"id": novo, "oferta": t["oferta"], "fluxo": fluxo, "prioridade": 2,
                  "entrada": t["entrada"], "estado": "pendente", "passo": 0, "origem": id_})
    telegram.avisar(u"%s liberado por %s: %s (ticket %s)" % (u"Entregável completo" if prefixo == "compl-" else u"Material dos bônus", ator(), t["entrada"].get("titulo") or id_, novo))
    return None


def _opts_legenda(form):
    """Personalização da legenda vinda do formulário (novo criativo ou trocar legenda)."""
    import re as _re
    f1 = lambda k: form.get(k, [""])[0]
    hexok = lambda v: v.strip() if _re.match(r"^#[0-9a-fA-F]{6}$", v.strip()) else ""
    cores = ",".join(c.strip() for c in f1("leg_cores").split(",") if _re.match(r"^#?[0-9a-fA-F]{6}$", c.strip()))
    return {"posicao": f1("leg_posicao"), "tamanho": f1("leg_tamanho") or "100", "destaque": f1("leg_destaque"), "cor": f1("leg_cor"), "cores": cores, "caixa": f1("leg_caixa"),
            "cor_texto": hexok(f1("leg_cor_texto")), "cor_contorno": hexok(f1("leg_cor_contorno")), "cor_sombra": hexok(f1("leg_cor_sombra")), "cor_marca": hexok(f1("leg_cor_marca"))}


def _inventariar_fundo(pasta):
    """Inventário dos takes numa thread do painel (quadros + duração), com o [fim] que a tela usa para saber que acabou."""
    from construcao import criativos as C
    def rodar():
        try: C.inventariar(pasta, C._log_takes(pasta))
        finally: io.open(C._log_takes(pasta), "a", encoding="utf-8").write(u"[fim]\n")
    threading.Thread(target=rodar, daemon=True).start()


def _inicio_do_take(pasta, criativo, idx, take, bruto):
    u"""O ponto de entrada no take que o operador digitou na troca de take. Devolve (inicio, erro).

    Vazio e o padrao: (None, None), e o trocar_take usa os 0,2 s de sempre. Era o unico caso que
    existia: em 18/11/2026, quando a troca de take rodou ao vivo pela primeira vez (dois tickets), o
    painel chamava C.trocar_take sem o sexto argumento, `inicio`, e quem quisesse a janela do take
    que mostra a ficha, e nao os primeiros 0,2 s, nao tinha como pedir.

    A recusa mora AQUI e nao so no trocar_take porque ele, quando o inicio estoura o fim do take, nao
    recusa: encolhe o inicio para caber, em silencio (criativos.py: `ini = max(0.0, dur_take - dur)`).
    Isso serve ao padrao de 0,2 s num take curto, e e errado para um inicio que o operador escolheu:
    ele pediu 17 s e o video sairia com 16 s, sem ninguem dizer. A conta e a mesma do
    conferir_timeline do render, com a mesma folga de 0,05 s: o que o painel aceita, o render aceita
    sem ajustar nada por baixo dos panos. Tanto o ponto quanto a virgula decimal valem: o operador digita 5,5.
    """
    import math
    bruto = (bruto or u"").strip()
    if not bruto: return None, None
    try: ini = float(bruto.replace(u",", u"."))
    except ValueError: ini = float("nan")
    if not math.isfinite(ini) or ini < 0:
        return None, u"início inválido: \"%s\". Informe os segundos dentro do take, como 5 ou 5,5." % bruto
    from construcao import criativos as C
    try:
        segs = (C._json(os.path.join(C.raiz(pasta), criativo, "timeline.json")) or {}).get("segments") or []
        dur = float(segs[idx]["duration"])
        dur_take = float(next((x.get("duracao") or 0 for x in C.takes(pasta) if x["path"] == take), 0))
    except (IndexError, KeyError, TypeError, ValueError):
        return ini, None     # trecho ou duracao que nao se le: quem diz isso e o trocar_take, com a mensagem dele
    if dur_take and dur <= dur_take and round(ini, 2) + dur > dur_take + 0.05:
        return None, (u"o início de %.1f s estoura o take %s: ele tem %.1f s e o trecho dura %.1f s, então o início vai até %.1f s"
                      % (ini, take, dur_take, dur, dur_take - dur))
    return ini, None


def tickets_do_caminho(txt):
    """Os tickets de /estilos/<a,b,c>, na ordem da URL. Devolve (lista, id que faltou ou None).

    A URL E o lote: sem estado novo, ela pode ser recarregada e guardada. Id repetido ou vazio nao
    vira oferta a mais; quem colapsa os repetidos e a tela.
    """
    ts, vistos = [], set()
    for x in (y.strip() for y in txt.split(",")):
        if not x or x in vistos: continue   # id repetido na URL nao vira oferta a mais nem grava duas vezes
        vistos.add(x)
        t = D.ticket(x)
        if not t: return [], x
        ts.append(t)
    return ts, None


def destino_do_aprovar(ac, id_, aviso=u""):
    """Depois de aprovar: a tela de estilos daquele ticket, ou a do lote inteiro.

    O aviso vai junto: no lote ele é o único lugar onde a falha parcial aparece (3 entraram, 1 foi
    recusada porque já estava aprovada), e o Telegram só conta as que entraram.
    """
    r2 = D.registro(id_) or {}
    if ac == "aprovar_lote": alvo = "/estilos/" + u",".join(r2.get("_ultimo_lote") or [])
    else: alvo = "/estilos/" + (r2.get("_ultimo_ticket") or ("constr-" + id_[11:]))
    return alvo + ("?aviso=" + urllib.parse.quote(aviso) if aviso else "")


def destino_depois_dos_estilos(id_, aviso=u""):
    """Depois de escolher os estilos: a construção, ou, no lote, a concepção de onde ele saiu.

    /construcao/<a,b> não existe, e a página da concepção é onde as N aparecem aprovadas com link.
    """
    if "," not in id_: return "/construcao/" + id_
    conc = ((D.ticket(id_.split(",")[0]) or {}).get("entrada") or {}).get("concepcao_id")
    alvo = ("/concepcao/" + conc) if conc else "/construcoes"
    return alvo + ("?aviso=" + urllib.parse.quote(aviso) if aviso else "")


def _aprovar_uma(r, conc_id, n, agora):
    """Aprova UMA modelagem da concepção `r` e devolve (tid, erro), um deles sempre None.

    Muta `r` (aprovacoes, decisao, _ultimo_ticket) e grava o ticket, mas NÃO grava o registro e NÃO
    avisa no Telegram: quem grava é o salvar_json único do fim da cadeia de ações, e quem avisa é
    quem chamou, que sabe se foi uma aprovação ou um lote.

    A ordem das chamadas importa e é de graça: `aprovacoes` é relida a cada volta, então a regra do
    sufixo (a primeira persona da concepção sem, as seguintes com -p<n>) vale num lote sem código novo.

    `conc_id` vem por parâmetro, e não de r["id"], que existe em todos os registros: quem chama acabou
    de abrir o arquivo por esse id, e é dele que o slug tem de sair, não de um campo lá dentro que pode
    discordar do nome do arquivo.
    """
    cod = dict(telas.IDIOMAS_CONCEPCAO).get(n, "")     # latam, frances, ingles: modelar o concorrente em outro idioma
    d = idiomas.dados(cod) if cod else None
    if d:
        m = {"n": n, "rank": d["tag"], "nome": d["rotulo"], "headline": r["entrada"].get("titulo", ""),
             "quem_compra": u"a mesma persona do concorrente, no mercado %s (%s como referência)" % (d["mercado"], d["pais"]),
             "vantagem": u"mesma oferta, outro idioma e outro leilão"}
    else:
        m = next((m for m in r.get("modelagens", []) if str(m.get("n")) == n), None)
    if not m: return None, u"persona não encontrada"
    aprov = r.get("aprovacoes") or ([] if not (r.get("decisao") or {}).get("ticket") else [dict(r["decisao"], persona=r["decisao"].get("modelagem"))])
    if any(str(x.get("persona")) == str(m.get("n")) for x in aprov): return None, u"essa persona já foi aprovada"
    slug = conc_id[11:] + (("-" + d["sufixo"]) if d else ("" if not aprov else "-p%s" % m.get("n")))
    tid = "constr-" + slug
    entrada = {"concepcao_id": conc_id, "concepcao_dir": r["pasta"], "url_concorrente": r["entrada"]["url"], "modelagem": m,
               "triagem": r.get("triagem"), "titulo": r["entrada"].get("titulo", ""), "status": r["entrada"].get("status", ""),
               "score": r["entrada"].get("score", 0), "dias": r["entrada"].get("dias", 0), "anuncios_txt": r["entrada"].get("anuncios_txt", ""),
               "modo": "persona"}
    if d:
        # o espanhol continua gravando modo latam porque as telas antigas dependem disso
        entrada.update({"idioma": cod, "modo": "latam" if cod == "es" else "idioma", "moeda": d["moeda"],
                        "preco_basico": D.preco_idioma(d, d["preco_basico"]), "preco_completo": D.preco_idioma(d, d["preco_completo"]),
                        "preco_basico_num": d["preco_basico"], "preco_completo_num": d["preco_completo"]})
    t = {"id": tid, "oferta": os.path.join("CONSTRUCAO", slug), "fluxo": ("construir-idioma" if d else FLUXO_CONSTRUCAO), "prioridade": 2,
         "entrada": entrada, "estado": "aguardando_estilo", "passo": 0}
    D.salvar_json(os.path.join(config.FILA_DIR, tid + ".json"), t)
    aprov.append({"persona": m.get("n"), "ticket": tid, "quando": agora})
    r["aprovacoes"] = aprov
    r["decisao"] = {"tipo": "aprovada", "modelagem": aprov[0]["persona"], "ticket": aprov[0]["ticket"], "quando": aprov[0]["quando"]}
    r["_ultimo_ticket"] = tid
    return tid, None


def _ticket_precos(t, form, sufixo=u""):
    """Moeda e preços do formulário -> entrada (preco_basico 'R$ 27,90' / '9,90 €', preco_basico_num '27,90', moeda).
    Moeda desconhecida fica a do ticket (a de uma oferta francesa é EUR), não vira BRL."""
    validas = [m for m, _, _ in D.MOEDAS]; atual = t["entrada"].get("moeda")
    moeda = form.get("moeda" + sufixo, [atual or "BRL"])[0]
    if moeda not in validas: moeda = atual if atual in validas else "BRL"
    cod = idiomas.de_entrada(t["entrada"])
    nb, tb = D.preco(form.get("preco_basico" + sufixo, [""])[0], moeda, cod); nc, tc = D.preco(form.get("preco_completo" + sufixo, [""])[0], moeda, cod)
    if not nb or not nc: return u"ticket inválido: use números como 27,90 (BRL), 9.90 (USD) ou 9,90 (EUR) nos dois planos"
    if float(nc.replace(",", ".")) <= float(nb.replace(",", ".")): return u"o plano completo precisa custar mais que o básico"
    t["entrada"].update({"moeda": moeda, "preco_basico": tb, "preco_completo": tc, "preco_basico_num": nb, "preco_completo_num": nc})
    t["entrada"].setdefault("instrucoes", "")
    return None



def acao_pagina_app(id_, ac, form):
    """A aba da página do app: faz a ação e depois passa a página pelo conformador.

    Conformar a cada salvamento é o que mantém a página dentro da norma sem ninguém olhar, como no
    low ticket. O que o conformador achou entra no aviso que a aba já mostra; aviso dele nunca
    derruba a ação, porque a ação em si deu certo. `app_restaurar` fica de fora de propósito:
    restaurar tem que devolver a página exatamente como estava."""
    erro = _acao_pagina_app(id_, ac, form)
    if erro or ac == "app_restaurar":
        return erro
    from construcao import conformar_pagina_app as CPA
    from construcao import editar_pagina_app as EA
    from construcao import idiomas as _I
    t = D.ticket(id_)
    pasta = D.pasta_oferta(t) if t else None
    if not pasta or not EA.existe(pasta):
        return None
    avisos = CPA.conformar(pasta, _I.de_entrada(t.get("entrada") or {}))
    if avisos:
        form["_aviso"] = (form.get("_aviso") or []) + avisos
    return None


def _acao_pagina_app(id_, ac, form):
    """A ação em si. Uma oferta, um checkout; nada do editor da casa serve aqui."""
    from construcao import editar_pagina_app as EA
    t = D.ticket(id_)
    if not t: return u"ticket não encontrado"
    pasta = D.pasta_oferta(t)

    if ac == "app_criar":
        template = os.path.join(config.SKILLS_DIR, "paginas-de-vendas", "templates", "pagina-app-consultor")
        ok, recado = EA.criar(pasta, template)
        if not ok: return recado
        telegram.avisar(u"%s: página do app criada por %s a partir do template" % (id_, ator()))
        form["_aviso"] = [recado]; return None

    if not EA.existe(pasta): return u"esta oferta ainda não tem página do app"

    if ac == "app_oferta":
        ok, recado = EA.salvar_oferta(pasta, form.get("checkout", [""])[0], form.get("pixel_id", [""])[0],
                                      form.get("head_extra", [""])[0])
        if not ok: return recado
        form["_aviso"] = [u"salvo: " + recado]; return None

    if ac == "app_textos":
        pares = []
        for chave, valores in form.items():
            if not chave.startswith("t_"): continue
            novo = (valores[0] or "").strip()
            velho = (form.get("o_" + chave[2:], [""])[0] or "").strip()
            if novo and velho: pares.append((velho, novo))
        n, faltando = EA.trocar_textos(pasta, pares)
        if faltando: return u"não achei na página: " + u" | ".join(faltando)
        form["_aviso"] = [u"%d texto(s) trocado(s)" % n]; return None

    if ac == "app_cores":
        mapa = {}
        for chave, valores in form.items():
            if not chave.startswith("c_"): continue
            nova = (valores[0] or "").strip()
            if nova: mapa["#" + chave[2:]] = nova
        try:
            n = EA.aplicar_cores(pasta, mapa)
        except ValueError as ex:
            return u"%s" % ex
        form["_aviso"] = [u"%d arquivo(s) repintado(s)" % n]; return None

    if ac == "app_paleta":
        mapa = {}
        for chave, valores in form.items():
            if not chave.startswith("p_"): continue
            nova = (valores[0] or "").strip()
            if nova: mapa[chave[2:]] = nova
        try:
            n = EA.salvar_paleta(pasta, mapa)
        except ValueError as ex:
            return u"%s" % ex
        form["_aviso"] = [u"%d arquivo(s) repintado(s) pela paleta" % n]; return None

    if ac in ("app_cta_por", "app_cta_tirar"):
        from construcao import idiomas as _I
        bloco = (form.get("bloco", [""])[0] or "").strip()
        if ac == "app_cta_por":
            ok, recado = EA.inserir_cta(pasta, bloco, _I.de_entrada(t.get("entrada") or {}))
        else:
            ok, recado = EA.remover_cta(pasta, bloco)
        if not ok: return recado
        form["_aviso"] = [recado]; return None

    if ac == "app_blocos":
        ligados = set(form.get("bloco", []))
        todos = [b["id"] for b in (EA.ler(pasta) or {}).get("blocos", [])]
        fora = [b for b in todos if b not in ligados]
        EA.desligar_blocos(pasta, fora)
        form["_aviso"] = [u"%d bloco(s) escondido(s)" % len(fora)]; return None

    if ac == "app_restaurar":
        if not EA.restaurar(pasta): return u"não há cópia original guardada"
        form["_aviso"] = [u"página restaurada"]; return None

    return u"ação desconhecida: " + ac

# As ações que saem da tela de uma construção. A primeira lista é quem o acao() manda para o
# acao_construcao; a segunda é para onde o POST volta, e é menor de propósito: pausar, levar_idioma
# e virar_oferta terminam em /concepcao/. Escritas aqui, e não no meio do código, pelo mesmo motivo
# da lista das ações da aba Criativos, logo abaixo: a mesma lista escrita em dois lugares
# distantes um dia discorda, e foi o que aconteceu em 07/10/2026.
ACOES_DA_CONSTRUCAO = ("entregavel_completo", "produzir_bonus", "produzir_bumps", "projetar_upsell",
                       "retomar", "pausar", "levar_idioma", "virar_oferta", "responder")
VOLTA_PARA_A_CONSTRUCAO = ("entregavel_completo", "produzir_bonus", "produzir_bumps", "projetar_upsell",
                           "retomar", "responder")

# As ações da aba Criativos. UMA lista, usada nos dois lugares que precisam dela: o bloco de acao()
# que as executa e o redirect do do_POST que volta para a aba. Estavam escritas duas vezes, a umas 500
# linhas de distância, e em 07/10/2026 uma ação nova entrou em nenhuma das duas: o botão existia, o
# POST saía, nada executava, nada reclamava, e o operador era mandado para /concepcao/<id>.
ACOES_CRIATIVOS = ("puxar_takes", "inventariar_takes", "novo_criativo", "escrever_copy", "refazer_copy", "trocar_take",
                   "refazer_criativo", "adicionar_voz", "remover_voz", "voz_padrao", "trocar_legenda",
                   "exportar_noticia", "preset_salvar", "preset_excluir", "ugc_previa")

# O editor de criativos: salvar (compilar + versao + render) e regerar os proxies. Tem lista
# propria, e nao a das acoes da aba de criativos, porque o destino sem JavaScript e a propria
# tela do editor.
ACOES_EDICAO = ("edicao_salvar", "edicao_proxies", "edicao_corte_previa", "edicao_cortar",
                "edicao_copy", "edicao_ajustes", "edicao_movimentos", "edicao_desfazer",
                "edicao_refazer")


# As sete capacidades que o motor ganhou em 18/11/2026 e que a tela passou a expor. Lista propria
# porque todas seguem o mesmo contrato (JSON de entrada num campo, JSON de saida em `_dados`) e
# nenhuma le o documento inteiro, que e o caso do `edicao_salvar`.
ACOES_EDICAO_EXTRA = ("edicao_corte_previa", "edicao_cortar", "edicao_copy", "edicao_ajustes",
                      "edicao_movimentos", "edicao_desfazer", "edicao_refazer")


def _dados(form, x):
    u"""A resposta rica da acao, para o navegador receber no mesmo POST em vez de perguntar outra vez."""
    import json as _j
    form["_dados"] = [_j.dumps(x, ensure_ascii=False)]
    return None


def _ler_json(bruto, onde):
    import json as _j
    try:
        return _j.loads(bruto or "null"), None
    except Exception:
        return None, u"o %s que o navegador enviou não é JSON válido: nada foi gravado" % onde


def acao_edicao_extra(id_, ac, form, t, pasta, f1):
    u"""O corte por palavra, a copy, os ajustes de legenda, os keyframes e o desfazer parcial.

    Toda recusa que importa e do motor e sobe INTEIRA: a frase dele ja explica o problema em
    portugues claro (a palavra em que o corte caiu, a janela de que o ponto saiu, a operacao de que
    outra depende), e reescrever aqui seria uma segunda verdade sobre a mesma recusa."""
    from painel import editor_corte as CT
    from painel import editor_legenda as LG
    from painel import editor_movimento as MV
    from painel import editor_salvar as ES
    if ac in ("edicao_corte_previa", "edicao_cortar"):
        ivs, erro = _ler_json(f1("intervalos"), u"intervalo do corte")
        if erro: return erro
        if ac == "edicao_corte_previa":
            p = CT.previa(ES.caminho(pasta, f1("pasta")), ivs or [])
            if p["erro"]: return p["erro"]
            return _dados(form, p)
        r, erro = CT.cortar(pasta, t, f1("pasta"), ivs or [])
        if erro: return erro
        registrar("edicao_cortar", id_, r["ticket"])
        telegram.avisar(u"corte de narração por %s: %s (%s, %s)"
                        % (ator(), t["entrada"].get("titulo") or id_, r["resumo"], r["ticket"]))
        form["_aviso"] = [u"%s · a copy.txt precisa de ajuste · re-render na fila: %s" % (r["resumo"], r["ticket"])]
        form["_ticket"] = [r["ticket"]]
        return _dados(form, r)
    if ac == "edicao_copy":
        r, erro = CT.gravar_copy(pasta, t, f1("pasta"), f1("copy"))
        if erro: return erro
        form["_aviso"] = [u"copy.txt gravada com %d palavras (a anterior ficou guardada) e re-render na fila: %s" % (r["palavras"], r["ticket"])]
        form["_ticket"] = [r["ticket"]]
        return _dados(form, r)
    if ac == "edicao_ajustes":
        lista, erro = _ler_json(f1("ajustes"), u"ajuste de legenda")
        if erro: return erro
        r, erro = LG.gravar(pasta, f1("pasta"), lista or [])
        if erro: return erro
        form["_aviso"] = [u"%d ajuste(s) de legenda gravados em %s" % (len(r["ajustes"]), r["arquivo"])]
        return _dados(form, r)
    if ac == "edicao_movimentos":
        movs, erro = _ler_json(f1("movimentos"), u"movimento de camada")
        if erro: return erro
        r, erro = MV.gravar(pasta, f1("pasta"), movs or {})
        if erro: return erro
        form["_aviso"] = [u"movimento de %d camada(s) gravado em %s" % (r["camadas"], r["arquivo"])]
        return _dados(form, r)
    # desfazer e refazer UMA operacao: passa pelo mesmo caminho do salvar (versao nova, timeline
    # reescrito, render na fila), porque o documento que sobra e um documento como qualquer outro
    r, erro = ES.desfazer(pasta, t, f1("pasta"), f1("op"), refazer=(ac == "edicao_refazer"))
    if erro: return erro
    registrar(ac, id_, r["ticket"])
    form["_aviso"] = [u"versão %d gravada (%s) e re-render na fila: %s" % (r["k"], r["resumo"], r["ticket"])]
    form["_ticket"] = [r["ticket"]]
    return _dados(form, r)


def acao_edicao(id_, ac, form):
    u"""Salvar o documento do editor, ou regerar os proxies daquele criativo.

    A frase de recusa do motor passa INTEIRA para a tela: ela ja explica o problema em
    portugues claro (edicao_operar.py), e reescrever aqui seria uma segunda verdade sobre a
    mesma recusa."""
    from painel import editor_salvar as ES
    t = D.ticket(id_)
    if not t: return u"ticket não encontrado"
    pasta, f1 = D.pasta_oferta(t), lambda k: form.get(k, [""])[0]
    if ac == "edicao_proxies":
        r, erro = ES.regerar(pasta, f1("pasta"))
        if erro: return erro
        # 88 s para os 13 blocos, 275 s com os takes (18/11/2026): quem acompanha e a tela
        form["_aviso"] = [u"gerando os proxies de %s em segundo plano (uns 88 s só os blocos, 275 s com os takes); recarregue a página para a prévia usar os novos" % r["criativo"]]
        return None
    if ac in ACOES_EDICAO_EXTRA:
        return acao_edicao_extra(id_, ac, form, t, pasta, f1)
    doc, erro = ES.ler_doc(f1("doc"))
    if erro: return erro
    # a lista de operacoes que o navegador fez desde a versao anterior. Sem ela a versao sai sem
    # registro e o desfazer parcial nao existe dali para a frente (painel/editor_ops.py)
    from painel import editor_ops as OP
    ops, erro = OP.ler(f1("ops"))
    if erro: return erro
    r, erro = ES.salvar(pasta, t, f1("pasta"), doc, operacoes=ops)
    if erro: return erro
    registrar("edicao_salvar", id_, r["ticket"])
    telegram.avisar(u"edição de criativo salva por %s: %s (%s, %s)"
                    % (ator(), t["entrada"].get("titulo") or id_, r["criativo"], r["ticket"]))
    form["_aviso"] = [u"versão %d gravada e re-render na fila: %s" % (r["k"], r["ticket"])]
    form["_ticket"] = [r["ticket"]]
    return None


def quer_json(form):
    """O POST veio por fetch da própria aba: a resposta é JSON e o navegador não navega.

    O formulário sem JavaScript não manda este campo e continua sendo redirecionado como sempre: o
    caminho antigo fica de pé, e é ele que atende quando o script falha."""
    return (form.get("_json", [""])[0] or "") == "1"


def acao(form):
    # `or [""]`: com o lote, n virou campo de varios valores, e a chave pode chegar presente e vazia
    id_, ac, n = form.get("id", [""])[0], form.get("acao", [""])[0], (form.get("n") or [""])[0]
    if ac == "notif_fechar": notificacoes.fechar([id_]); return None
    if ac.startswith("app_"): return acao_pagina_app(id_, ac, form)
    if ac == "notif_limpar": notificacoes.fechar_todas(); return None
    if ac in ACOES_DA_CONSTRUCAO:
        return acao_construcao(id_, ac, form.get("idioma", [""])[0], form)
    if ac == "montar_captacao":
        from construcao import captacao as CAP
        t = D.ticket(id_)
        if not t: return u"ticket não encontrado"
        n, capa = CAP.montar(D.pasta_oferta(t))
        if not n: return u"o entregável ainda não tem páginas geradas"
        telegram.avisar(u"Pasta de captação de %s montada por %s: %d páginas%s (Captacao/)" % (t["entrada"].get("titulo") or id_, ator(), n, u"" if capa else u", SEM a capa ainda"))
        return None
    if ac == "recomendar":
        import subprocess, threading
        t = D.ticket(id_)
        if not t: return u"ticket não encontrado"
        pasta = D.pasta_oferta(t)
        if not os.path.isdir(os.path.join(pasta, "00-origem")): pasta = t["entrada"].get("concepcao_dir", pasta)
        marca = os.path.join(pasta, "_recomendando")
        if os.path.exists(marca):
            form["_aviso"] = [u"já tem uma recomendação em andamento; recarregue em 1 min"]; return None
        io.open(marca, "w").write("1")
        cmd = [sys.executable, os.path.join(config.RAIZ, "garimpo", "recomendar_estilos.py"), pasta]
        if idiomas.de_entrada(t["entrada"]) != "pt":
            # oferta em outro idioma tem recomendação própria (sem o estilo do concorrente), num arquivo à parte
            u = t["entrada"].get("url_concorrente") or ""
            from motor import urls as U
            if U.chave_concorrente(u): cmd += ["--sem-concorrente", U.chave_concorrente(u)]
            cmd += ["--saida", "estilos_recomendados-latam.json"]
        def rodar():
            try: subprocess.run(cmd, capture_output=True, timeout=900)
            finally:
                try: os.remove(marca)
                except Exception: pass
        threading.Thread(target=rodar, daemon=True).start()
        form["_aviso"] = [u"recomendação em andamento (1 a 2 min); recarregue a página"]; return None
    if ac == "adicionar":
        from garimpo import adicionar as A
        urls = [u for u in form.get("url", []) if u.strip()]
        if not urls: return u"marque pelo menos uma página"
        msgs = []
        for u in urls:
            cands, aviso = A.buscar(u)
            if aviso or not cands: msgs.append(u"%s: %s" % (u, aviso or u"não encontrada")); continue
            id_, erro = A.adicionar(cands[0])
            msgs.append(u"%s: %s" % (u, erro or u"na fila como %s" % id_))
        form["_aviso"] = [u" | ".join(msgs)]; return None
    if ac == "atualizar_acervos":
        try: msg = E.atualizar_acervos(forcar=True)
        except Exception as ex: msg = u"falhou: %s" % ex
        form["_aviso"] = [msg]; return None
    if ac == "arquivar":
        # Apaga o intermediario pesado de uma oferta que ja esta no ar: o PNG reproduzivel, que
        # e centenas de MB por oferta, sai e a receita (src/ + docs/, menos de um MB) fica. Com
        # varias ofertas no ar, a primeira passada e a que tira o disco da lista de recursos
        # apertados; faca a conta com o seu numero de ofertas. A trava e a mesma do
        # apagar_construcao, a palavra digitada, e as tres travas do proprio
        # arquivar.executar valem por cima dela.
        if form.get("palavra", [""])[0].strip().upper() != "ARQUIVAR":
            return u"para arquivar é preciso digitar ARQUIVAR na confirmação"
        chaves = [c for c in form.get("chave", []) if c.strip()]
        if not chaves: return u"marque pelo menos uma categoria para arquivar"
        t = D.ticket(id_)
        if not t: return u"ticket não encontrado"
        from construcao import arquivar as AQ
        try: res = AQ.executar(D.pasta_oferta(t), chaves)
        except AQ.Recusado as ex: return u"recusado: %s" % ex
        rel = AQ.resumo(res)
        form["_aviso"] = [rel]
        telegram.avisar(u"%s (%s): intermediário arquivado por %s. %s"
                        % (t["entrada"].get("titulo") or id_, id_, ator(), rel))
        return None
    if ac == "apagar_construcao":
        if form.get("palavra", [""])[0].strip().upper() != "APAGAR":
            return u"para apagar é preciso digitar APAGAR na confirmação"
        t = D.ticket(id_)
        if not t: return u"ticket não encontrado"
        titulo = t["entrada"].get("titulo") or id_
        ok, rel = D.apagar_construcao(id_)
        if not ok: return rel
        form["_aviso"] = [rel]
        telegram.avisar(u"%s (%s) apagada por %s. %s" % (titulo, id_, ator(), rel))
        return None
    if ac == "fila_cancelar":
        t = D.ticket(id_)
        if not t: return u"ticket não encontrado"
        if t.get("estado") in ("concluido", "cancelado"): return u"esse ticket já saiu da fila"
        D.cancelar(id_)
        alvos, _ = parar.parar_ticket(id_)
        form["_aviso"] = [u"cancelado" + (u"; %d processo(s) parado(s)" % len(alvos) if alvos else u"")]
        telegram.avisar(u"%s: produção cancelada por %s no passo %d (%d processos parados)"
                        % (id_, ator(), t.get("passo", 0) + 1, len(alvos)))
        return None
    if ac.startswith("fila_"):
        D.reordenar(id_, ac[5:]); return None
    if ac == "salvar_ticket":
        t = D.ticket(id_)
        if not t: return u"ticket não encontrado"
        if t.get("passo", 0) > 0 or t.get("estado") not in ("aguardando_estilo", "pendente", "pausado"): return u"essa construção já começou; não dá mais para editar a entrada"
        en = t["entrada"]; m = en.get("modelagem") or {}
        en["titulo"] = form.get("titulo", [en.get("titulo", "")])[0].strip() or en.get("titulo", "")
        m["headline"] = form.get("headline", [m.get("headline", "")])[0].strip(); m["nome"] = form.get("persona", [m.get("nome", "")])[0].strip(); en["modelagem"] = m
        en["instrucoes"] = form.get("instrucoes", [""])[0].strip()
        if form.get("preco_basico", [""])[0].strip():
            erro = _ticket_precos(t, form)
            if erro: return erro
        D.salvar_json(os.path.join(config.FILA_DIR, id_ + ".json"), t); form["_aviso"] = [u"salvo"]; return None
    if ac in ("salvar_carrossel", "remover_carrossel", "add_carrossel", "salvar_pagina", "aplicar_paleta", "salvar_textos", "restaurar_pagina", "salvar_espaco"):
        # histórico da página: cópia de antes da mudança (ficam as últimas 5; o operador restaura pelo painel)
        from construcao import historico_pagina as H
        t = D.ticket(id_)
        if not t: return u"ticket não encontrado"
        pasta = D.pasta_oferta(t)
        if ac == "restaurar_pagina":
            erro = H.restaurar(pasta, form.get("versao", [""])[0], ator())
            if not erro: registrar("restaurar_pagina", id_, form.get("versao", [""])[0]); form["_aviso"] = [u"página restaurada para a versão escolhida (a versão anterior ficou no histórico)"]
            return erro
        if ac == "salvar_textos":
            resumo = u" || ".join(u"%s -> %s" % ((x.get("a") or "")[:40], (x.get("b") or "")[:40]) for x in _json_seguro(form.get("pares", ["[]"])[0]))[:400]
        else: resumo = u""
        H.guardar(pasta, ac, ator(), resumo)
    if ac in ("salvar_carrossel", "remover_carrossel", "add_carrossel"):
        from construcao import carrossel as C
        t = D.ticket(id_)
        if not t: return u"ticket não encontrado"
        pasta = D.pasta_oferta(t)
        def num(k, padrao):
            try: return max(100, min(900, int(float(form.get(k, [padrao])[0] or padrao))))
            except Exception: return padrao
        if ac == "salvar_carrossel":
            erro = C.salvar(pasta, int(form.get("idx", ["-1"])[0]), [u for u in form.get("img", []) if u], num("alt", 430), num("altm", 309))
            if not erro: form["_aviso"] = [u"carrossel salvo"]
            return erro
        if ac == "remover_carrossel":
            erro = C.remover(pasta, int(form.get("idx", ["-1"])[0]))
            if not erro: form["_aviso"] = [u"carrossel removido"]
            return erro
        srcs = [C.importar(pasta, r) for r in form.get("add", [])]; srcs = [s for s in srcs if s]
        if not srcs: return u"marque pelo menos uma imagem"
        dest = form.get("destino", [""])[0]
        if dest.startswith("c:"):
            cs, _ = C.listar(pasta); i = int(dest[2:])
            if i >= len(cs): return u"carrossel não encontrado"
            atuais = [x["src"] for x in cs[i]["imgs"]]
            erro = C.salvar(pasta, i, atuais + [s for s in srcs if s not in atuais], cs[i]["alt"], cs[i]["altm"])
        elif dest.startswith("nc:"):
            erro = C.novo(pasta, "c:" + dest[3:], srcs, num("alt", 430), num("altm", 309))
        else:
            erro = C.novo(pasta, dest, srcs, num("alt", 430), num("altm", 309), form.get("titulo", [""])[0].strip())
        if not erro: form["_aviso"] = [u"%d imagem(ns) adicionada(s)" % len(srcs)]
        return erro
    if ac in ("salvar_pagina", "aplicar_paleta", "paleta_ia", "salvar_textos", "salvar_espaco"):
        from construcao import editar_pagina as EP
        t = D.ticket(id_)
        if not t: return u"ticket não encontrado"
        pasta = D.pasta_oferta(t)
        if ac == "salvar_espaco":
            try: erro = EP.espacar(pasta, int(form.get("titulo", ["-1"])[0]), int(float(form.get("px", ["0"])[0])))
            except ValueError: erro = u"valor inválido"
            if erro: return erro
            form["_aviso"] = [u"espaçamento salvo"]; return None
        if ac == "salvar_textos":
            import json as _j
            try: pares = _j.loads(form.get("pares", ["[]"])[0])
            except Exception: return u"não entendi as mudanças de texto"
            registrar("salvar_textos:pares", id_, u" || ".join(u"%s -> %s" % ((x.get("a") or "")[:40], (x.get("b") or "")[:40]) for x in pares)[:600])
            n, falta = EP.trocar_textos(pasta, pares)
            try: blocos = _j.loads(form.get("blocos", ["[]"])[0])
            except Exception: blocos = []
            nb, faltab = EP.remover_blocos(pasta, blocos, limpar_vazios=True)
            form["_aviso"] = [u"%d texto(s) gravado(s)" % n + (u", %d bloco(s) removido(s)" % nb if nb else u"") + ((u"; não achei no HTML: " + u" | ".join(falta + faltab)) if (falta or faltab) else u"")]; return None
        if ac == "salvar_pagina":
            if form.get("restaurar"):
                d = EP.ler(pasta); return EP.aplicar(pasta, {"paleta": d["original"]}) if d else u"página não encontrada"
            pal = {k[4:]: v[0] for k, v in form.items() if k.startswith("pal:")}
            pulso = {"ativo": bool(form.get("pulso_ativo")), "seg": form.get("pulso_seg", ["2"])[0], "planos": bool(form.get("pulso_planos")), "escala": form.get("pulso_escala", ["1.035"])[0]}
            erro = EP.aplicar(pasta, {"checkout_basico": form.get("checkout_basico", [""])[0], "checkout_completo": form.get("checkout_completo", [""])[0], "pixel": form.get("pixel", [""])[0], "paleta": pal, "pulso": pulso})
            if not erro:
                ec, eb = form.get("economia_completo", [""])[0].strip().replace(",", "."), form.get("economia_basico", [""])[0].strip().replace(",", ".")
                msg = u"página atualizada"
                if ec or eb:
                    from construcao import precos_pagina as PP
                    try: av = PP.ajustar(pasta, float(ec) if ec else None, float(eb) if eb else None)
                    except ValueError: av = [u"economia inválida: use um número, ex.: 120"]
                    msg += u" | " + u" | ".join(av)
                form["_aviso"] = [msg]
            return erro
        if ac == "aplicar_paleta":
            d = EP.ler(pasta)
            if not d or not d.get("sugerida"): return u"não há sugestão para aplicar"
            erro = EP.aplicar(pasta, {"paleta": d["sugerida"]["paleta"]})
            if not erro: form["_aviso"] = [u"paleta %s aplicada" % d["sugerida"].get("nome", "")]
            return erro
        import subprocess, threading
        marca = os.path.join(pasta, "pagina", "_sugerindo")
        if os.path.exists(marca): form["_aviso"] = [u"já está gerando; recarregue em 1 min"]; return None
        io.open(marca, "w").write("1")
        def rodar():
            try: subprocess.run([sys.executable, os.path.join(config.RAIZ, "construcao", "paleta_ia.py"), pasta], capture_output=True, timeout=900)
            finally:
                try: os.remove(marca)
                except Exception: pass
        threading.Thread(target=rodar, daemon=True).start()
        form["_aviso"] = [u"gerando a paleta (1 a 2 min); recarregue a página"]; return None
    if ac.startswith("conta_"):
        from motor import contas as K
        f1 = lambda k: form.get(k, [""])[0]
        if ac == "conta_adicionar":
            c, erro = K.adicionar(f1("tipo"), f1("nome"))
            if erro: return erro
            registrar("conta_adicionar", c["id"], c["nome"]); form["_aviso"] = [u"conta %s criada em %s: falta o login" % (c["nome"], c["dir"])]; return None
        tipo, _, cid = id_.partition(":")
        c = K.conta(tipo, cid)
        if not c: return u"conta não encontrada"
        if ac in ("conta_ativar", "conta_desativar"):
            K.ativar(tipo, cid, ac == "conta_ativar"); registrar(ac, id_, c["nome"])
            form["_aviso"] = [(u"%s ativada: volta ao rodízio" % c["nome"]) if ac == "conta_ativar" else (u"%s desativada: nenhum processo novo vai usá-la; o que já roda nela termina" % c["nome"])]; return None
        if ac == "conta_redefinir":
            if tipo != "codex": return u"redefinição de barra só existe nas contas do Codex"
            ok, texto = K.usar_redefinicao(c)
            registrar(ac, id_, u"%s: %s" % (c["nome"], texto))
            if not ok: return texto
            form["_aviso"] = [u"%s: %s" % (c["nome"], texto)]; return None
        if ac == "conta_destravar":
            if K.situacao(tipo, c)[0] != "deslogada": return u"%s não está marcada como deslogada" % c["nome"]
            K.limpar_deslogada(tipo, c); registrar(ac, id_, c["nome"])
            form["_aviso"] = [u"%s voltou ao rodízio: a próxima rodada de verdade diz se o login ainda vale, e marca de novo se não valer" % c["nome"]]
            return None
        if ac == "conta_remover":
            erro = K.remover(tipo, cid)
            if erro: return erro
            registrar(ac, id_, c["nome"]); form["_aviso"] = [u"%s removida do registro" % c["nome"]]; return None
    if ac.startswith("lab_"):
        from construcao import laboratorio as L, criativos as C
        from painel import presets as P
        f1 = lambda k: form.get(k, [""])[0]
        t = D.ticket(id_)
        if not t: return u"ticket não encontrado"
        pasta = D.pasta_oferta(t)
        if ac == "lab_adicionar_solto":
            ids, erro = L.adicionar_solto(pasta, f1("tipo"), f1("texto"), um_por_linha=bool(f1("lote")))
            if erro: return erro
            form["_aviso"] = [u"%d bloco(s) adicionado(s) à biblioteca" % len(ids)]; return None
        if ac == "lab_remover_solto":
            erro = L.remover_solto(pasta, f1("solto"))
            if erro: return erro
            form["_aviso"] = [u"bloco apagado"]; return None
        if ac == "lab_etiquetar":
            L.etiquetar(pasta, f1("bloco"), f1("estado") or None, form.get("nota", [None])[0]); form["_aviso"] = [u"etiqueta salva"]; return None
        if ac in ("lab_corte", "lab_producao"):
            bs = {}
            for tp in L.TIPOS:
                bid = f1("b_" + tp)
                if bid:
                    b = L.bloco(pasta, bid)
                    if not b: return u"bloco não encontrado: " + bid
                    bs[tp] = b
            if not bs: return u"ponha pelo menos hook e body na mesa"
            if ac == "lab_corte":
                pst, erro = L.corte_rapido(pasta, bs, f1("nome"))
                if erro: return erro
                registrar("lab_corte", id_, pst); form["_aviso"] = [u"corte rápido em andamento: %s (aparece em Misturas feitas; a tela atualiza sozinha)" % pst]; return None
            pr = next((x for x in P.listar() if x["id"] == f1("preset")), None)
            tid, erro = L.producao_completa(pasta, t, bs, f1("nome"), dict(pr["campos"], _nome=pr["nome"]) if pr else None)
            if erro: return erro
            registrar("lab_producao", id_, tid); telegram.avisar(u"Mistura no laboratório por %s: %s (%s)" % (ator(), L.linhagem(bs), tid))
            form["_aviso"] = [u"mistura na fila: " + tid]; return None
        if ac == "lab_matriz":
            hooks, bodies, ctas = form.get("mx_hook", []), form.get("mx_body", []), form.get("mx_cta", [])
            ps = [(x["nome"], x["campos"]) for x in P.listar() if x["id"] in form.get("mx_preset", [])]
            pular = [int(x) for x in form.get("mx_pular", []) if x.isdigit()]
            tids, erros, total = L.gerar_matriz(pasta, t, hooks, bodies, ctas, ps, pular)
            if not tids: return u" | ".join(erros) or u"marque pelo menos um hook ou um body para a matriz"
            registrar("lab_matriz", id_, u"%d de %d" % (len(tids), total)); telegram.avisar(u"Matriz do laboratório por %s: %d criativo(s) na fila" % (ator(), len(tids)))
            form["_aviso"] = [u"%d criativo(s) na fila%s" % (len(tids), (u" | " + u" | ".join(erros)) if erros else u"")]; return None
    if ac.startswith("pasta_"):
        from painel import pastas as P
        f1 = lambda k: form.get(k, [""])[0]
        if ac == "pasta_criar":
            pid, erro = P.criar(f1("nome"))
            if erro: return erro
            form["_aviso"] = [u"pasta criada"]; return None
        if ac == "pasta_renomear": return P.renomear(id_, f1("nome"))
        if ac == "pasta_excluir": return P.excluir(id_)
        if ac == "pasta_guardar":
            pid = f1("pasta")
            if pid == "__nova__":
                pid, erro = P.criar(f1("nova"))
                if erro: return erro
            return P.guardar(id_, pid)
    if ac in ACOES_EDICAO:
        return acao_edicao(id_, ac, form)
    if ac in ACOES_CRIATIVOS:
        from construcao import criativos as C
        t = D.ticket(id_)
        if not t: return u"ticket não encontrado"
        pasta = D.pasta_oferta(t); f1 = lambda k: form.get(k, [""])[0]
        if ac == "puxar_takes":
            erro = C.puxar_drive(pasta, f1("drive"))
            if not erro: form["_aviso"] = [u"puxando os takes do Drive; a lista atualiza quando terminar (recarregue)"]
            return erro
        if ac == "inventariar_takes":
            _inventariar_fundo(pasta)
            form["_aviso"] = [u"inventariando os takes (quadros e duração); recarregue em 1 min"]; return None
        if ac == "ugc_previa":
            # O banco e da casa, nao desta oferta: a acao vive aqui porque o botao vive na aba de
            # criativos e o redirect sem JavaScript tem de voltar para ela.
            from construcao import previa_ugc as PU
            r, erro = PU.disparar()
            if erro: return erro
            form["_aviso"] = [u"gerando %d prévia(s) do Banco de UGC em segundo plano (uns 9,6 s por UGC, 8 min no banco inteiro); recarregue a página quando terminar" % r["faltam"]]
            return None
        if ac == "adicionar_voz":
            nome, erro = C.adicionar_voz(f1("voz"))
            if erro: return erro
            form["_aviso"] = [u"voz registrada: " + nome]; return None
        if ac == "remover_voz":
            C.remover_voz(f1("voz")); form["_aviso"] = [u"voz removida da lista"]; return None
        if ac == "voz_padrao":
            C.tornar_padrao(f1("voz")); form["_aviso"] = [u"voz padrão: " + C.nome_voz(f1("voz"))]; return None
        if ac == "preset_salvar":
            from painel import presets as P
            pr, erro = P.salvar(f1("preset_nome"), form)
            if erro: return erro
            registrar("preset_salvar", id_, pr["nome"]); form["_aviso"] = [u"preset salvo: " + pr["nome"]]; return None
        if ac == "preset_excluir":
            from painel import presets as P
            erro = P.excluir(f1("preset"))
            if erro: return erro
            form["_aviso"] = [u"preset excluído"]; return None
        if ac == "exportar_noticia":
            from construcao import formatos as F
            cd = os.path.join(pasta, "Criativos", os.path.basename(f1("pasta")))
            meta = C._json(os.path.join(cd, "meta.json"), {}) or {}
            png, erro = F.exportar_noticia(pasta, cd, meta, (meta.get("formato") or {}).get("imagem") or "capa")
            if erro: return erro
            form["_aviso"] = [u"imagem da notícia gerada: " + os.path.basename(f1("pasta")) + u"/noticia.png"]; return None
        if ac == "trocar_legenda":
            tid, erro = C.trocar_legenda(pasta, t, os.path.basename(f1("pasta")), f1("legenda") or "padrao", _opts_legenda(form))
            if erro: return erro
            form["_aviso"] = [u"legenda nova na fila: " + tid]; return None
        if ac == "escrever_copy":
            # O operador anexou os takes e escolheu o modo: a busca roda agora, o pedido fica gravado e
            # o ticket entra na fila. Quem escreve e o agente do fluxo escrever-copy-criativo.
            from construcao import copy_criativo as CC
            try: quantas = max(1, min(10, int(f1("quantas") or CC.QUANTAS)))
            except ValueError: quantas = CC.QUANTAS
            busca = (f1("busca_formato").strip(), f1("busca_nicho").strip(), f1("busca_persona").strip())
            tid, erro, ped = CC.enfileirar(pasta, t, f1("modo_copy") or "manual", busca[0], busca[1], busca[2], quantas)
            if erro:
                # Não é página de erro: toda mensagem desta ação se resolve na própria aba (corrigir os
                # três campos, anexar take, trocar de modo), e o 400 do /acao é um beco sem saída. Dizer o
                # que foi buscado é o que permite saber qual dos três campos corrigir.
                form["_aviso"] = [u"%s (busquei por formato %r, nicho %r e persona %r)"
                                  % (erro, busca[0], busca[1], busca[2])]
                return None
            quais = u", ".join(u"%s (%s)" % (m["destino"], m["slug"]) for m in ped["modelos"])
            telegram.avisar(u"copy de criativo na fila por %s: %s (%s)" % (ator(), t["entrada"].get("titulo") or id_, tid))
            form["_aviso"] = [u"%d copy(s) na fila (%s). Modelo de cada uma: %s" % (len(ped["modelos"]), tid, quais)]
            return None
        if ac == "refazer_copy":
            # Rejeitar e refazer sao a mesma acao: quem rejeita quer outra no lugar. O ticket escreve a
            # copy nova num arquivo a parte e um script a troca dentro do lote, sem tocar nas irmas.
            from construcao import copy_criativo as CC
            try: n = int(f1("copy_n") or 0)
            except ValueError: n = 0
            tid, erro, ped = CC.enfileirar_refazer(pasta, t, f1("lote").strip(), n)
            if erro:
                form["_aviso"] = [erro]
                return None
            m = (ped["modelos"] or [{}])[0]
            telegram.avisar(u"copy %d do lote refeita por %s em %s: %s, agora em cima de %s (%s)"
                            % (n, ator(), t["entrada"].get("titulo") or id_, tid, m.get("slug") or u"?", m.get("destino") or u"?"))
            form["_aviso"] = [u"copy %d na fila para refazer (%s). Modelo novo: %s, da oferta %s. A rejeitada fica em _copy/descartadas."
                              % (n, tid, m.get("slug") or u"?", m.get("destino") or u"?")]
            return None
        if ac == "novo_criativo":
            import re as _re
            cores = ",".join(c.strip() for c in f1("leg_cores").split(",") if _re.match(r"^#?[0-9a-fA-F]{6}$", c.strip()))
            # uma caixa por criativo (copy_1..copy_N); dentro de uma caixa, --- ainda separa, se o operador preferir
            from construcao import formatos as F
            fmt, el = F.opcoes_do_form(form)
            partes = []
            for i in range(1, C.MAX_LOTE + 1):
                cp = f1("copy_%d" % i)
                if cp.strip():
                    for nome, copy in C.separar_lote(cp): partes.append((nome or f1("nome_%d" % i).strip(), copy))
            if not partes and f1("copy").strip(): partes = C.separar_lote(f1("copy"))
            if not partes: return u"nenhuma copy preenchida"
            if len(partes) > C.MAX_LOTE: return u"máximo de %d criativos por vez" % C.MAX_LOTE
            tids, erros = [], []
            for i, (nome, copy) in enumerate(partes, 1):
                tid, erro = C.criar(pasta, t, nome, copy, f1("voz").strip(), f1("velocidade") or 1.0, f1("hook_take"), f1("legenda") or "padrao", _opts_legenda(form), fmt, el, f1("modo_copy") or "manual", f1("ugc").strip())
                if erro: erros.append(u"copy %d: %s" % (i, erro))
                else: tids.append(tid)
            if not tids: return u" | ".join(erros)
            telegram.avisar(u"%d criativo(s) liberado(s) por %s: %s (%s)" % (len(tids), ator(), t["entrada"].get("titulo") or id_, u", ".join(tids)))
            msg = (u"%d criativos na fila: %s" % (len(tids), u", ".join(tids))) if len(tids) > 1 else (u"criativo na fila: " + tids[0])
            if erros: msg += u" | " + u" | ".join(erros)
            form["_aviso"] = [msg]; return None
        if ac == "trocar_take":
            try: idx = int(f1("idx"))
            except ValueError: return u"trecho inválido"
            criativo = os.path.basename(f1("pasta"))
            inicio, erro = _inicio_do_take(pasta, criativo, idx, f1("take"), f1("inicio"))
            if erro: return erro
            tid, erro = C.trocar_take(pasta, t, criativo, idx, f1("take"), inicio)
            if erro: return erro
            form["_aviso"] = [u"re-render na fila: " + tid]; return None
        if ac == "refazer_criativo":
            tid, erro = C.refazer(pasta, t, os.path.basename(f1("pasta")))
            if erro: return erro
            form["_aviso"] = [u"nova versão na fila: " + tid]; return None
    if ac == "mover_mockup":
        return E.mover_arsenal(form.get("tipo", [""])[0], form.get("chave", [""])[0], form.get("destino", [""])[0], form.get("sub", [""])[0])
    if ac == "excluir_estilo":
        tipo, chave = form.get("tipo", [""])[0], form.get("chave", [""])[0]
        if tipo == "vault":
            cofre, _, nome = chave.partition("/"); return E.excluir_vault(cofre, nome)
        return E.excluir_arsenal(tipo, chave)
    if ac == "refazer_mockups":
        t = D.ticket(id_)
        if not t: return u"ticket não encontrado"
        from manutencao import refazer_mockups as RMK
        tid, erro = RMK.ticket(t)
        if erro: return erro
        registrar("refazer_mockups", id_, tid); form["_aviso"] = [u"mockups na fila: %s" % tid]; return None
    if ac == "escolher_estilos":
        # o id pode trazer o lote inteiro, separado por vírgula, que é o que a tela do lote posta
        ts, faltou = tickets_do_caminho(id_)
        if faltou: return u"ticket não encontrado: " + faltou
        if not ts: return u"ticket não encontrado"
        lote = len(ts) > 1
        t = ts[0]
        # no LOTE, alguém pode ter soltado uma das ofertas enquanto a tela estava aberta, e gravar por
        # cima ressuscitaria o que já andou. Com um ticket só não há guarda, como sempre foi: é por esse
        # mesmo caminho que o operador troca o estilo de uma construção pronta antes de refazer os mockups
        andou = [x["id"] for x in ts if x.get("passo", 0) > 0 or x.get("estado") not in ("aguardando_estilo", "pendente", "pausado")] if lote else []
        if andou: return u"essa construção já começou e não aceita mais escolha de estilos: %s" % u", ".join(andou)
        esc = {"entregavel": form.get("estilo_entregavel", ["concorrente"])[0], "mockup_principal": form.get("mockup_principal", ["concorrente"])[0],
               "mockup_bonus": form.get("mockup_bonus", ["concorrente"])[0], "mockup_completo": form.get("mockup_completo", ["concorrente"])[0]}
        # no lote vale o mais restrito: basta UMA oferta fora do português para a confirmação ser exigida,
        # e o carimbo depois só é gravado nas que realmente não são em português
        fora_do_pt = [x for x in ts if idiomas.de_entrada(x["entrada"]) != "pt"]
        outro_idioma = bool(fora_do_pt)
        # copiar do concorrente, ou escolher um estilo do cofre que foi destilado dele: mesma decisão
        conc_entregavel = (esc["entregavel"] == "concorrente"
                           or any(E.estilo_do_concorrente(esc["entregavel"], E.chave_do_concorrente(x)) for x in ts))
        # numa oferta em outro idioma, copiar qualquer coisa do concorrente pede a confirmação escrita do
        # operador (pop-up da tela de estilos), uma por escolha: o entregável e cada um dos três mockups
        mocks_conc = [k for k in ("mockup_principal", "mockup_bonus", "mockup_completo") if esc[k] == "concorrente"]
        if outro_idioma:
            tag = idiomas.dados(idiomas.de_entrada(fora_do_pt[0]["entrada"]))["tag"]
            if conc_entregavel and form.get("confirma_estilo_entregavel", [""])[0].strip().upper() != "CONFIRMAR":
                return u"Para usar o entregável do concorrente numa oferta %s é preciso confirmar no pop-up, digitando CONFIRMAR." % tag
            for k in mocks_conc:
                if form.get("confirma_" + k, [""])[0].strip().upper() != "CONFIRMAR":
                    return u"Para copiar o %s do concorrente numa oferta %s é preciso confirmar no pop-up, digitando CONFIRMAR." % (NOME_MOCKUP[k], tag)
        # a validação do ticket roda em CÓPIAS, para todas, antes de qualquer gravação: um preço errado numa
        # oferta recusa o lote inteiro, porque lote meio solto é pior que lote recusado
        sufixo = (lambda x: u"__" + x["id"]) if lote else (lambda x: u"")
        prontos = []
        for x in ts:
            # _ticket_precos só lê e escreve t["entrada"], então copiar ela basta para validar sem gravar
            prova = {"entrada": dict(x["entrada"])}
            erro = _ticket_precos(prova, form, sufixo(x))
            if erro: return (u"%s: %s" % (x["id"], erro)) if lote else erro
            prontos.append(dict(x, entrada=prova["entrada"]))
        agora_txt = time.strftime("%Y-%m-%d %H:%M")
        for x, novo in zip(ts, prontos):
            en = novo["entrada"]; cod = idiomas.de_entrada(en)
            en["estilos"] = esc
            if cod != "pt" and conc_entregavel:
                en["entregavel_concorrente"] = {"confirmado": True, "quando": agora_txt, "por": ator()}
            else:
                en.pop("entregavel_concorrente", None)
            if cod != "pt" and mocks_conc:
                en["mockups_concorrente"] = {"quais": mocks_conc, "quando": agora_txt, "por": ator()}
            else:
                en.pop("mockups_concorrente", None)
            for k, v in esc.items(): en["estilo_" + k if k == "entregavel" else k] = v
            if novo.get("passo", 0) == 0 and ("titulo" + sufixo(x)) in form:   # dados da oferta, enquanto nada rodou
                m = en.get("modelagem") or {}
                en["titulo"] = form.get("titulo" + sufixo(x), [""])[0].strip() or en.get("titulo", "")
                m["headline"] = form.get("headline" + sufixo(x), [m.get("headline", "")])[0].strip()
                m["nome"] = form.get("persona" + sufixo(x), [m.get("nome", "")])[0].strip(); en["modelagem"] = m
                en["instrucoes"] = form.get("instrucoes" + sufixo(x), [""])[0].strip()
            if novo.get("estado") == "aguardando_estilo": novo["estado"] = "pendente"
            D.salvar_json(os.path.join(config.FILA_DIR, x["id"] + ".json"), novo)
        aviso_conc = ((u"\nATENÇÃO: oferta %s com o entregável do concorrente, confirmado no painel."
                       % idiomas.dados(idiomas.de_entrada(fora_do_pt[0]["entrada"]))["tag"]) if (outro_idioma and conc_entregavel) else u"")
        if lote:
            telegram.avisar(u"Estilos escolhidos por %s para %d ofertas de uma vez (%s): entregável %s, mockup principal %s, bônus %s, completo %s. Construções na fila.%s"
                            % (ator(), len(ts), u", ".join(x["id"] for x in ts), esc["entregavel"], esc["mockup_principal"], esc["mockup_bonus"], esc["mockup_completo"], aviso_conc))
            form["_aviso"] = [u"%d construções na fila: %s" % (len(ts), u", ".join(x["id"] for x in ts))]
        else:
            telegram.avisar(u"Estilos escolhidos por %s para %s: entregável %s, mockup principal %s, bônus %s, completo %s. Construção na fila.%s"
                            % (ator(), t["entrada"].get("titulo") or id_, esc["entregavel"], esc["mockup_principal"], esc["mockup_bonus"], esc["mockup_completo"], aviso_conc))
        return None
    arq = os.path.join(D.DADOS, id_[:10], id_ + ".json")
    r = D.ler_json(arq)
    if not r: return u"registro não encontrado"
    agora = time.strftime("%Y-%m-%d %H:%M")
    if ac == "aprovar":
        tid, erro = _aprovar_uma(r, id_, n, agora)
        if erro: return erro
        m = ((D.ler_json(os.path.join(config.FILA_DIR, tid + ".json")) or {}).get("entrada") or {}).get("modelagem") or {}
        telegram.avisar(u"Aprovada por %s: %s\nPersona %s: %s\n%s\nFalta escolher os estilos no painel para a construção começar." % (ator(), r["entrada"].get("titulo") or r["entrada"]["url"], m.get("n"), m.get("nome"), m.get("headline")))
    elif ac == "aprovar_lote":
        # as caixas marcadas chegam na ordem dos cartoes da pagina, e e nessa ordem que o lote roda:
        # _aprovar_uma rele as aprovacoes a cada volta, entao a regra do sufixo sai certa sozinha
        ns = [x for x in form.get("n", []) if x]
        if not ns: return u"marque pelo menos uma modelagem"
        feitos, erros = [], []
        for x in ns:
            tid, erro = _aprovar_uma(r, id_, x, agora)
            if erro: erros.append(u"%s: %s" % (x, erro))
            else: feitos.append(tid)
        # nenhuma entrou: nada foi mudado em r, entao sair aqui nao perde nada
        if not feitos: return u" | ".join(erros)
        # falha parcial nao desfaz: ticket criado e trabalho valido, e o aviso conta os dois desfechos
        r["_ultimo_lote"] = feitos
        registrar("aprovar_lote", id_, u"%d de %d" % (len(feitos), len(ns)))
        form["_aviso"] = [u"%d aprovada(s): %s%s" % (len(feitos), u", ".join(feitos),
                          (u" | recusada(s): " + u" | ".join(erros)) if erros else u"")]
        telegram.avisar(u"Lote aprovado por %s: %d modelagens de %s (%s). Falta escolher os estilos das %d juntas no painel."
                        % (ator(), len(feitos), r["entrada"].get("titulo") or r["entrada"]["url"], u", ".join(feitos), len(feitos)))
    elif ac == "descartar_ideia":
        # persona comum vem como número; os cartões de idioma vêm como nome (latam, frances, ingles)
        r.setdefault("ideias_descartadas", [])
        v = int(n) if str(n).isdigit() else n
        if n and v not in r["ideias_descartadas"]: r["ideias_descartadas"].append(v)
    elif ac == "descartar":
        r["decisao"] = {"tipo": "descartada", "quando": agora}
    elif ac == "reabrir":
        # cancela a aprovação de UMA persona (n) que ainda não começou; sem n, a concepção inteira volta a esperar
        restantes = []
        for x in (r.get("aprovacoes") or ([dict(r["decisao"], persona=r["decisao"].get("modelagem"))] if (r.get("decisao") or {}).get("ticket") else [])):
            if n and str(x.get("persona")) != str(n): restantes.append(x); continue
            p = os.path.join(config.FILA_DIR, x["ticket"] + ".json"); tk = D.ler_json(p)
            if tk is None: continue        # ticket já não existe: aprovação cai
            if tk.get("estado") in ("pendente", "aguardando_fluxo", "aguardando_estilo"): os.remove(p)
            else: restantes.append(x)      # já rodando: não cancela
        r["aprovacoes"] = restantes
        r["decisao"] = ({"tipo": "aprovada", "modelagem": restantes[0]["persona"], "ticket": restantes[0]["ticket"], "quando": restantes[0]["quando"]} if restantes else None)
    D.salvar_json(arq, r)
    return None


def caminho_seguro(rel):
    """/arq/<rel>: só dentro de OFERTAS_DIR, sem subir de nível."""
    rel = urllib.parse.unquote(rel).replace("\\", "/").lstrip("/")
    base = os.path.realpath(config.OFERTAS_DIR)
    alvo = os.path.realpath(os.path.join(base, rel))
    if alvo != base and not alvo.startswith(base + os.sep): return None
    return alvo


PRODUCAO = ("src", "00-origem", "Entregavel", "Bonus", "Mockups", "Depoimentos")


def zip_construcao(t):
    """Docs, página e imagens finais (saida/), sem prompts, anexos, logs nem fontes."""
    pasta = D.pasta_oferta(t); buf = io.BytesIO()
    from construcao import gerar_pdfs
    try: gerar_pdfs.gerar(pasta)   # entregável e bônus vão como PDF, não como imagens soltas
    except Exception as ex: telegram.avisar(u"%s: não consegui montar os PDFs para o zip: %s" % (t["id"], ex))
    def entra(rel, f):
        topo = rel.split("/")[0] if rel != "." else ""
        if f.startswith("_") or f.endswith((".log", ".pyc")) or "__pycache__" in rel: return False
        if topo in ("src", "00-origem", "Captacao"): return False   # captação é cópia das páginas; tem zip próprio
        if topo == "Criativos": return not rel.startswith("Criativos/takes") and (f in ("final.mp4", "copy.txt", "_qa.md") or bool(re.match(r"final-v\d+\.mp4$", f)))
        if f.lower().endswith(".pdf"): return True
        if topo in ("Entregavel", "Bonus", "Bumps") and ("/saida" in "/" + rel + "/" or rel.endswith("saida")): return False   # páginas soltas ficam de fora: estão no PDF
        if topo in PRODUCAO:
            if "/saida" in "/" + rel + "/" or rel.endswith("saida"): return True
            return f.endswith((".md", ".xlsx", ".txt")) and f != "PROMPT-CODEX.txt" and "/prompts" not in rel and "/anexos" not in rel
        return True
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for raiz, dirs, fs in os.walk(pasta):
            rel = os.path.relpath(raiz, pasta).replace("\\", "/")
            for f in fs:
                if entra(rel, f): z.write(os.path.join(raiz, f), os.path.join(os.path.basename(pasta), "" if rel == "." else rel, f))
    return buf.getvalue()



def _dentro(base, p):
    """p (resolvidos os links) fica dentro de base."""
    b, r = os.path.realpath(base), os.path.realpath(p)
    return r == b or r.startswith(b + os.sep)


def arquivos_zip_bumps(t, paginas=False):
    """O que vai no zip dos order bumps de uma oferta: [(nome no zip, caminho no disco ou texto)]. Por bump: o PDF, a
    capa 1:1 do checkout e a copy do checkout em .txt no idioma da oferta, mais a versão em pt-BR quando a oferta não
    é em português e o sidecar traz a tradução. As páginas soltas (saida/, centenas de PNG) só com `paginas`.
    Só arquivos dentro da pasta da oferta, e ela dentro de OFERTAS_DIR; sem bump produzido, []."""
    pasta = D.pasta_oferta(t)
    if not _dentro(config.OFERTAS_DIR, pasta) or os.path.realpath(pasta) == os.path.realpath(config.OFERTAS_DIR): return []
    from construcao import bumps as B
    cod = idiomas.de_entrada(t.get("entrada"))
    topo = u"Bumps-" + os.path.basename(pasta)[:60]
    out = []
    def arq(nome, p):
        if p and os.path.isfile(p) and _dentro(pasta, p): out.append((nome, p))
    for x in D.bumps_para_baixar(t):
        d = u"%s/%s/" % (topo, x["id"])
        arq(d + os.path.basename(x["pdf"]), x["pdf"])
        if x.get("capa"): arq(d + os.path.basename(x["capa"]), x["capa"])
        b = x.get("bump")
        txt = D.copy_checkout_txt(b) if b else None
        if txt: out.append((d + u"copy-do-checkout-%s.txt" % cod, txt))
        if b and B.precisa_ptbr(cod):
            tr = D.copy_checkout_txt(b, ptbr=True)
            if tr: out.append((d + u"copy-do-checkout-pt-BR.txt", tr))
        if paginas:
            sd = os.path.join(pasta, "Bumps", x["id"], "saida")
            if os.path.isdir(sd):
                for f in sorted(os.listdir(sd)):
                    if f.lower().endswith((".png", ".jpg", ".jpeg", ".webp")): arq(d + u"saida/" + f, os.path.join(sd, f))
    return out


def zip_bumps(t, saida, paginas=False):
    """Grava em `saida` (arquivo aberto em binário) o zip dos order bumps (arquivos_zip_bumps); devolve quantos
    arquivos entraram. PDF e imagens já vêm comprimidos: vão sem recompressão (rápido e sem pesar a CPU); o .txt é
    comprimido. Lê os arquivos em blocos (zipfile.write), nunca um PDF inteiro na memória."""
    itens = arquivos_zip_bumps(t, paginas)
    with zipfile.ZipFile(saida, "w", zipfile.ZIP_STORED, allowZip64=True) as z:
        for nome, fonte in itens:
            if nome.endswith(".txt"): z.writestr(nome, fonte.encode("utf-8"), zipfile.ZIP_DEFLATED)
            else: z.write(fonte, nome)
    return len(itens)


class H(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"   # keep-alive: uma conexão por aba em vez de uma por arquivo (pesa muito pelo túnel com perda de pacotes)

    def send_response(self, code, message=None):
        BaseHTTPRequestHandler.send_response(self, code, message)
        if code in (303, 304, 416): self.send_header("Content-Length", "0")   # respostas sem corpo precisam dizer isso no HTTP/1.1
    def _auth(self):
        """Sessão por cookie assinado (sessao=nome|hmac). Sem usuários configurados, entra direto (só localhost)."""
        _ator.nome = ""
        if not USUARIOS: _ator.nome = "operador"; return True
        ck = self.headers.get("Cookie", "")
        for parte in ck.split(";"):
            k, _, v = parte.strip().partition("=")
            if k == "sessao" and "|" in v:
                nome, assin = v.split("|", 1)
                if nome in USUARIOS and hmac.compare_digest(assin, _assinar(nome)): _ator.nome = nome; return True
        volta = self.path if self.command == "GET" else "/"
        self.send_response(303); self.send_header("Location", "/login?volta=" + urllib.parse.quote(volta)); self.end_headers()
        return False

    def _html(self, s, code=200):
        b = s.encode("utf-8"); self.send_response(code); self.send_header("Content-Type", "text/html; charset=utf-8"); self.send_header("Cache-Control", "no-store")
        if "gzip" in (self.headers.get("Accept-Encoding") or "") and len(b) > 1500:   # 5 a 8x menos bytes: com 130 ms de latência é o que decide
            import gzip; b = gzip.compress(b, 6); self.send_header("Content-Encoding", "gzip")
        self.send_header("Content-Length", str(len(b))); self.end_headers(); self.wfile.write(b)

    def _bin(self, dados, tipo, nome=None, cache=None):
        self.send_response(200); self.send_header("Content-Type", tipo); self.send_header("Content-Length", str(len(dados)))
        if nome: self.send_header("Content-Disposition", 'attachment; filename="%s"' % nome)
        self.send_header("Cache-Control", cache or ("no-store" if tipo.startswith("text/html") else "max-age=300")); self.end_headers(); self.wfile.write(dados)

    def _arquivo_aberto(self, f, tipo, nome):
        """Um arquivo já aberto (o zip dos bumps no temporário) enviado em blocos de 1 MB, com Content-Length."""
        tam = f.seek(0, os.SEEK_END); f.seek(0)
        self.send_response(200); self.send_header("Content-Type", tipo); self.send_header("Content-Length", str(tam))
        self.send_header("Content-Disposition", 'attachment; filename="%s"' % nome); self.send_header("Cache-Control", "no-store"); self.end_headers()
        while True:
            b = f.read(1 << 20)
            if not b: break
            try: self.wfile.write(b)
            except (BrokenPipeError, ConnectionResetError): self.close_connection = True; return

    def _arquivo_range(self, alvo, tipo):
        """Vídeo/áudio com Range (o player precisa para buscar e mostrar a duração), sem carregar o arquivo inteiro."""
        tam = os.path.getsize(alvo); ini, fim = 0, tam - 1
        r = self.headers.get("Range", "")
        m = re.match(r"bytes=(\d*)-(\d*)", r) if r else None
        if m:
            if m.group(1): ini = int(m.group(1)); fim = int(m.group(2)) if m.group(2) else tam - 1
            elif m.group(2): ini = max(0, tam - int(m.group(2)))
            fim = min(fim, tam - 1)
            if ini > fim: self.send_response(416); self.send_header("Content-Range", "bytes */%d" % tam); self.end_headers(); return
        self.send_response(206 if m else 200); self.send_header("Content-Type", tipo); self.send_header("Accept-Ranges", "bytes")
        self.send_header("Content-Length", str(fim - ini + 1)); self.send_header("Cache-Control", "no-store")
        if m: self.send_header("Content-Range", "bytes %d-%d/%d" % (ini, fim, tam))
        self.end_headers()
        with open(alvo, "rb") as f:
            f.seek(ini); resto = fim - ini + 1
            while resto > 0:
                b = f.read(min(1 << 20, resto))
                if not b: break
                try: self.wfile.write(b)
                except (BrokenPipeError, ConnectionResetError): return
                resto -= len(b)

    def _upload(self):
        """POST /upload/<id> (multipart): grava os vídeos em Criativos/takes. O corpo vai para um arquivo temporário, não para a memória."""
        import tempfile, mmap
        from construcao import criativos as C
        id_ = os.path.basename(urllib.parse.urlparse(self.path).path[8:]); t = D.ticket(id_)
        if not t: return self._404()
        ctype = self.headers.get("Content-Type", ""); m = re.search(r'boundary="?([^";]+)"?', ctype)
        n = int(self.headers.get("Content-Length", "0"))
        if not m or not n: return self._html(pagina(u"Não deu", u'<div class="empty">envio sem arquivos</div>', "", D.contadores()), 400)
        if n > 2 * 1024 ** 3: return self._html(pagina(u"Não deu", u'<div class="empty">envio acima de 2 GB: use a pasta do Drive</div>', "", D.contadores()), 413)
        delim = b"--" + m.group(1).encode()
        with tempfile.TemporaryFile() as sp:
            resto = n
            while resto > 0:
                b = self.rfile.read(min(1 << 20, resto))
                if not b: break
                sp.write(b); resto -= len(b)
            sp.flush(); sp.seek(0); mm = mmap.mmap(sp.fileno(), 0, access=mmap.ACCESS_READ)
            pasta = D.pasta_oferta(t); ok, erros = [], []; pos = mm.find(delim)
            while pos != -1:
                fim_cab = mm.find(b"\r\n\r\n", pos)
                if fim_cab == -1: break
                cab = mm[pos:fim_cab].decode("utf-8", "replace"); prox = mm.find(b"\r\n" + delim, fim_cab)
                if prox == -1: break
                mf = re.search(r'filename="([^"]*)"', cab)
                if mf and mf.group(1):
                    nome, erro = C.receber_upload(pasta, mf.group(1), mm[fim_cab + 4:prox])
                    (ok.append(nome) if nome else erros.append(erro))
                pos = prox + 2
            mm.close()
        registrar("upload_takes", id_, u", ".join(ok)[:200])
        aviso = (u"%d take(s) recebido(s): %s" % (len(ok), u", ".join(ok))) if ok else u"nenhum vídeo recebido"
        if erros: aviso += u" | " + u" | ".join(erros)
        if ok: _inventariar_fundo(pasta); aviso += u" (inventariando)"
        self.send_response(303); self.send_header("Location", "/criativos/%s?aviso=%s" % (id_, urllib.parse.quote(aviso))); self.end_headers()

    def _upload_app(self):
        """POST /upload-app/<id> (multipart): troca um arquivo de mídia da página do app pelo mesmo nome."""
        import tempfile, mmap
        from construcao import editar_pagina_app as EA
        id_ = os.path.basename(urllib.parse.urlparse(self.path).path[12:]); t = D.ticket(id_)
        if not t: return self._404()
        ctype = self.headers.get("Content-Type", ""); m = re.search(r'boundary="?([^";]+)"?', ctype)
        n = int(self.headers.get("Content-Length", "0"))
        if not m or not n: return self._html(pagina(u"Não deu", u'<div class="empty">envio sem arquivo</div>', "", D.contadores()), 400)
        if n > 64 * 1024 ** 2: return self._html(pagina(u"Não deu", u'<div class="empty">imagem acima de 64 MB</div>', "", D.contadores()), 413)
        delim = b"--" + m.group(1).encode()
        destino, dados = "", None
        with tempfile.TemporaryFile() as sp:
            resto = n
            while resto > 0:
                b = self.rfile.read(min(1 << 20, resto))
                if not b: break
                sp.write(b); resto -= len(b)
            sp.flush(); sp.seek(0); mm = mmap.mmap(sp.fileno(), 0, access=mmap.ACCESS_READ)
            pos = mm.find(delim)
            while pos != -1:
                fim_cab = mm.find(b"\r\n\r\n", pos)
                if fim_cab == -1: break
                cab = mm[pos:fim_cab].decode("utf-8", "replace"); prox = mm.find(b"\r\n" + delim, fim_cab)
                if prox == -1: break
                corpo = mm[fim_cab + 4:prox]
                if 'name="destino"' in cab: destino = corpo.decode("utf-8", "replace").strip()
                elif re.search(r'filename="([^"]+)"', cab): dados = bytes(corpo)
                pos = prox + 2
            mm.close()
        nome, erro = EA.receber_imagem(D.pasta_oferta(t), destino, dados)
        aviso = (u"trocado: " + nome) if nome else (erro or u"não deu")
        registrar("upload_app", id_, aviso[:200])
        self.send_response(303); self.send_header("Location", "/upsell/%s?aviso=%s" % (id_, urllib.parse.quote(aviso))); self.end_headers()

    def _404(self, msg=u"não existe"):
        self._html(pagina(u"Não encontrado", u'<div class="empty">%s</div>' % e(msg), "", D.contadores()), 404)

    def _fechar_notificacoes(self, p, lote=""):
        u"""Abrir a página de que a notificação fala fecha a notificação (antes de desenhar o sino desta mesma página)."""
        p = urllib.parse.unquote(p)
        if not p.startswith(("/construcao/", "/concepcao/", "/criativos/", "/garimpo", "/lote/")): return
        caminhos = {p}
        if p.startswith("/lote/"): caminhos.add("/garimpo/" + p[6:])
        if p == "/garimpo":
            ls = D.lotes()
            if lote or ls: caminhos.add("/garimpo/" + (lote or ls[0]))
        try:
            for c in caminhos: notificacoes.fechar_por_link(c)
        except Exception: pass

    def do_GET(self):
        u = urllib.parse.urlparse(self.path); p = u.path; q = urllib.parse.parse_qs(u.query)
        f1 = lambda k: (q.get(k) or [""])[0]
        if p == "/login": return self._html(tela_login(volta=f1("volta") or "/"))
        if p == "/sair":
            self.send_response(303); self.send_header("Set-Cookie", "sessao=; Path=/; Max-Age=0"); self.send_header("Location", "/login"); self.end_headers(); return
        if not self._auth(): return
        self._fechar_notificacoes(p, f1("lote"))
        if p == "/": return self._html(telas.inicio(tipo=f1("tipo")))
        if p == "/garimpo": return self._html(telas.garimpo(f1("lote") or None, {"status": f1("status"), "nota": f1("nota"), "so": f1("so")}))
        if p.startswith("/garimpo/"): return self._html(telas.garimpo(os.path.basename(urllib.parse.unquote(p[9:]))))
        if p.startswith("/lote/"): return self._html(telas.garimpo(os.path.basename(urllib.parse.unquote(p[6:]))))
        if p == "/construcoes":
            return self._html(telas.construcoes(compl=(q.get("compl") or [""])[0], bonus=(q.get("bonus") or [""])[0],
                                                bump=(q.get("bump") or [""])[0], q=(q.get("q") or [""])[0]))
        if p == "/pastas": return self._html(telas.pastas(f1("aviso")))
        if p == "/contas": return self._html(tela_contas.contas(f1("aviso")))
        if p == "/legendas": return self._html(telas.legendas())
        if p.startswith("/legenda-video/"):
            from construcao import criativos as C
            alvo = C.mostruario_legenda(os.path.basename(p[15:]).replace(".mp4", ""))
            if not alvo: return self._404(u"amostra não existe")
            return self._arquivo_range(alvo, "video/mp4")
        if p == "/fila": return self._html(telas.fila())
        if p == "/adicionar":
            from garimpo import adicionar as A
            res, aviso = A.buscar(f1("q")) if f1("q") else ([], u"")
            return self._html(telas.adicionar(f1("q"), res, f1("aviso") or aviso))
        if p.startswith("/concepcao/"):
            h = telas.concepcao(os.path.basename(urllib.parse.unquote(p[11:])))
            return self._html(h) if h else self._404(u"concepção não encontrada")
        if p.startswith("/construcao/"):
            h = telas.construcao(os.path.basename(urllib.parse.unquote(p[12:])), arquivar=f1("arquivar"))
            return self._html(h) if h else self._404(u"construção não encontrada")
        if p.startswith("/upsell/"):
            t = D.ticket(os.path.basename(p[8:]))
            if not t: return self._404()
            return self._html(tela_pagina_app.editar(t, f1("aviso")))
        if p.startswith("/pagina/"):
            t = D.ticket(os.path.basename(p[8:]))
            if not t: return self._404()
            h = tela_pagina.editar_pagina(t, f1("aviso"))
            return self._html(h) if h else self._404(u"a página dessa construção ainda não foi montada")
        if p.startswith("/carrossel/"):
            t = D.ticket(os.path.basename(p[11:]))
            if not t: return self._404()
            h = tela_pagina.carrossel(t, f1("aviso"))
            return self._html(h) if h else self._404(u"a página dessa construção ainda não foi montada")
        if p.startswith("/legenda-preview/"):
            from construcao import criativos as C
            alvo = C.preview_legenda(os.path.basename(p[17:]).replace(".png", ""))
            if not alvo: return self._404(u"amostra da legenda não existe")
            return self._bin(open(alvo, "rb").read(), "image/png")
        if p.startswith("/voz/"):
            from construcao import criativos as C
            vid = os.path.basename(p[5:]).replace(".mp3", "")
            alvo = C.preview_voz(vid) if re.match(r"^[A-Za-z0-9]{10,40}$", vid) else None
            if not alvo: return self._404(u"amostra da voz não existe")
            return self._arquivo_range(alvo, "audio/mpeg")
        if p.startswith("/criativos-estado/"):
            from construcao import criativos as C
            t = D.ticket(os.path.basename(p[18:]))
            if not t: return self._404()
            import json as _j
            return self._bin(_j.dumps(C.estado_da_aba(D.pasta_oferta(t))).encode("utf-8"), "application/json; charset=utf-8")
        if p.startswith("/criativos-bloco/"):
            # Um pedaço da tela, para o navegador trocar só ele quando a assinatura mudar.
            partes = [x for x in p[17:].split("/") if x]
            t = D.ticket(partes[0]) if partes else None
            if not t or len(partes) < 2: return self._404()
            if partes[1] != "copys": return self._404()
            return self._bin(tela_criativos.bloco_copys(t).encode("utf-8"), "text/html; charset=utf-8")
        if p.startswith("/criativos/"):
            t = D.ticket(os.path.basename(p[11:]))
            if not t: return self._404()
            return self._html(tela_criativos.tela(t, f1("aviso")))
        if p.startswith("/estatico/"):
            # lista fechada dentro do tela_editor: isto NAO e servidor de arquivos, e o nome
            # passa por basename antes de chegar la, para ".." nunca virar caminho
            alvo, tipo = tela_editor.estatico(os.path.basename(urllib.parse.unquote(p[10:])))
            if not alvo: return self._404(u"arquivo estatico nao encontrado")
            with open(alvo, "rb") as fe: corpo = fe.read()
            # `no-cache` e revalidar, nao deixar de guardar: estes tres arquivos SAO a tela, e
            # com o max-age=300 do resto o operador fica com o editor velho por cinco minutos
            # depois de cada deploy. Custou um ciclo de depuracao em 18/11/2026, com a tela
            # aberta rodando um editor.js que nao estava mais no disco.
            return self._bin(corpo, tipo, cache="no-cache")
        if p.startswith("/edicao-estado/"):
            # o render leva uns 4 minutos (261 s e 268 s ao vivo em 18/11/2026): a tela
            # pergunta aqui em vez de recarregar e perder a edicao que esta na memoria
            from painel import editor_salvar as ES
            import json as _j
            tid = os.path.basename(urllib.parse.unquote(p[15:]))
            return self._bin(_j.dumps(ES.estado(tid), ensure_ascii=False).encode("utf-8"),
                             "application/json; charset=utf-8")
        if p.startswith("/edicao/"):
            t = D.ticket(os.path.basename(urllib.parse.unquote(p[8:])))
            if not t: return self._404()
            rel = f1("criativo") or ""
            pasta = os.path.join(D.pasta_oferta(t), rel)
            return self._html(tela_editor.tela(pasta=pasta if os.path.isdir(pasta) else None,
                                               ticket=t["id"], criativo=rel, aviso=f1("aviso")))
        if p.startswith("/laboratorio/"):
            t = D.ticket(os.path.basename(p[13:]))
            if not t: return self._404()
            return self._html(tela_laboratorio.tela(t, f1("aviso")))
        if p.startswith("/editar/"):
            t = D.ticket(os.path.basename(p[8:]))
            if not t: return self._404()
            return self._html(tela_pagina.editar_ticket(t, f1("aviso")))
        if p.startswith("/estilos/"):
            ts, faltou = tickets_do_caminho(os.path.basename(urllib.parse.unquote(p[9:])))
            if faltou: return self._404(u"construção não encontrada: " + faltou)
            if not ts: return self._404(u"construção não encontrada")
            t = ts
            try: E.atualizar_acervos()            # o que outro chat publicou no vault/arsenal aparece aqui
            except Exception: pass
            return self._html(tela_estilos.tela(t, aviso=f1("aviso")))
        if p.startswith("/vault/"):
            rel = urllib.parse.unquote(p[7:]).replace("\\", "/").lstrip("/")
            base = os.path.realpath(config.VAULT_DIR); alvo = os.path.realpath(os.path.join(base, rel))
            if not alvo.startswith(base + os.sep) or not os.path.isfile(alvo): return self._404(u"arquivo não encontrado")
            return self._bin(open(alvo, "rb").read(), mimetypes.guess_type(alvo)[0] or "application/octet-stream")
        if p.startswith("/arq/"):
            alvo = caminho_seguro(p[5:])
            if not alvo or not os.path.isfile(alvo): return self._404(u"arquivo não encontrado")
            tipo = mimetypes.guess_type(alvo)[0] or "application/octet-stream"
            if tipo.startswith("text/") or tipo == "application/json": tipo += "; charset=utf-8"
            if tipo.startswith("video/") or tipo.startswith("audio/") or tipo == "application/pdf": return self._arquivo_range(alvo, tipo)
            return self._bin(open(alvo, "rb").read(), tipo)
        if p.startswith("/zip-captacao/"):
            t = D.ticket(os.path.basename(urllib.parse.unquote(p[14:])))
            if not t: return self._404(u"construção não encontrada")
            cap = os.path.join(D.pasta_oferta(t), "Captacao")
            if not os.path.isdir(cap): return self._404(u"a pasta de captação ainda não foi montada")
            buf = io.BytesIO()
            with zipfile.ZipFile(buf, "w", zipfile.ZIP_STORED) as z:   # png já é comprimido: só empacota
                for raiz, ds, fs in os.walk(cap):
                    for f in fs: z.write(os.path.join(raiz, f), os.path.join("Captacao-" + os.path.basename(D.pasta_oferta(t))[:40], os.path.relpath(os.path.join(raiz, f), cap)))
            return self._bin(buf.getvalue(), "application/zip", "captacao-%s.zip" % t["id"][7:47])
        if p.startswith("/zip-bumps/"):
            t = D.ticket(os.path.basename(urllib.parse.unquote(p[11:])))
            if not t: return self._404(u"construção não encontrada")
            import tempfile
            with tempfile.TemporaryFile() as tmp:   # em disco, não na memória: com as páginas passa de 700 MB
                if not zip_bumps(t, tmp, paginas=f1("paginas") == "1"): return self._404(u"nenhum order bump produzido nesta oferta")
                nome = "bumps-%s%s.zip" % (re.sub(r"[^A-Za-z0-9._-]+", "-", os.path.basename(t["oferta"]))[:60], "-com-paginas" if f1("paginas") == "1" else "")
                return self._arquivo_aberto(tmp, "application/zip", nome)
        if p.startswith("/zip/"):
            t = D.ticket(os.path.basename(urllib.parse.unquote(p[5:])))
            if not t: return self._404(u"construção não encontrada")
            return self._bin(zip_construcao(t), "application/zip", t["id"] + ".zip")
        self._404()

    def do_POST(self):
        if urllib.parse.urlparse(self.path).path.startswith("/upload-app/"):
            if not self._auth(): return
            return self._upload_app()
        if urllib.parse.urlparse(self.path).path.startswith("/upload/"):
            if not self._auth(): return
            return self._upload()
        if urllib.parse.urlparse(self.path).path == "/login":
            n = int(self.headers.get("Content-Length", "0")); form = urllib.parse.parse_qs(self.rfile.read(n).decode("utf-8"))
            nome, senha = form.get("usuario", [""])[0].strip(), form.get("senha", [""])[0]
            if nome in USUARIOS and hmac.compare_digest(USUARIOS[nome], senha):
                _ator.nome = nome; registrar("login", "", self.client_address[0])
                self.send_response(303); self.send_header("Set-Cookie", "sessao=%s|%s; Path=/; Max-Age=2592000; HttpOnly; SameSite=Lax" % (nome, _assinar(nome)))
                self.send_header("Location", form.get("volta", ["/"])[0] or "/"); self.end_headers(); return
            time.sleep(1); return self._html(tela_login(u"usuário ou senha errados", form.get("volta", ["/"])[0]), 401)
        if not self._auth(): return
        n = int(self.headers.get("Content-Length", "0")); form = urllib.parse.parse_qs(self.rfile.read(n).decode("utf-8"))
        registrar(form.get("acao", [""])[0], form.get("id", [""])[0], (form.get("n", [""])[0] or form.get("destino", [""])[0] or form.get("url", [""])[0])[:80])
        erro = acao(form)
        if quer_json(form):
            import json as _j
            # `_dados` e a resposta rica que a acao quis dar (as palavras que um corte vai tirar,
            # o histórico depois de um desfazer): JSON já serializado pela ação, para o editor
            # não precisar de uma rota GET por pergunta
            return self._bin(_j.dumps({"ok": not erro, "erro": erro or u"",
                                       "aviso": form.get("_aviso", [u""])[0],
                                       "dados": _j.loads(form.get("_dados", [u"null"])[0] or u"null"),
                                       "ticket": form.get("_ticket", [u""])[0]}).encode("utf-8"),
                             "application/json; charset=utf-8")
        if erro: return self._html(pagina(u"Não deu", u'<div class="empty">%s</div>' % e(erro), "", D.contadores()), 400)
        ac = form.get("acao", [""])[0]; id_ = form.get("id", [""])[0]
        if ac in ("excluir_estilo", "mover_mockup") or ac.startswith("notif_"): destino = form.get("volta", ["/"])[0] or "/"
        elif ac in ("atualizar_acervos", "recomendar"): destino = "/estilos/" + id_ + "?aviso=" + urllib.parse.quote(form.get("_aviso", [""])[0])
        elif ac == "apagar_construcao": destino = "/construcoes"
        # volta para o plano, que agora mostra zero: e a prova, na tela, de que o que saiu saiu
        elif ac == "arquivar": destino = "/construcao/" + id_ + "?arquivar=1#arquivar"
        elif ac.startswith("fila_"): destino = "/fila"
        elif ac.startswith("conta_"): destino = "/contas?aviso=" + urllib.parse.quote(form.get("_aviso", [""])[0])
        elif ac.startswith("lab_"): destino = "/laboratorio/" + id_ + "?aviso=" + urllib.parse.quote(form.get("_aviso", [""])[0])
        elif ac in ("pasta_criar", "pasta_renomear", "pasta_excluir"): destino = "/pastas?aviso=" + urllib.parse.quote(form.get("_aviso", [""])[0])
        elif ac == "adicionar": destino = "/adicionar?aviso=" + urllib.parse.quote(form.get("_aviso", [""])[0])
        elif ac in ("aprovar", "aprovar_lote"): destino = destino_do_aprovar(ac, id_, form.get("_aviso", [""])[0])
        elif ac == "escolher_estilos": destino = destino_depois_dos_estilos(id_, form.get("_aviso", [""])[0])
        elif ac == "refazer_mockups": destino = "/construcao/" + id_
        elif ac in ("salvar_pagina", "aplicar_paleta", "paleta_ia", "salvar_textos", "restaurar_pagina", "salvar_espaco"): destino = (form.get("volta", [""])[0] or "/pagina/" + id_) + "?aviso=" + urllib.parse.quote(form.get("_aviso", [""])[0])
        elif ac in ("salvar_carrossel", "remover_carrossel", "add_carrossel"): destino = "/carrossel/" + id_ + "?aviso=" + urllib.parse.quote(form.get("_aviso", [""])[0])
        elif ac == "salvar_ticket": destino = "/editar/" + id_ + "?aviso=" + urllib.parse.quote(form.get("_aviso", [""])[0])
        elif ac in ACOES_EDICAO: destino = "/edicao/" + id_ + "?criativo=" + urllib.parse.quote("Criativos/" + os.path.basename(form.get("pasta", [""])[0])) + "&aviso=" + urllib.parse.quote(form.get("_aviso", [""])[0])
        elif ac in ACOES_CRIATIVOS: destino = "/criativos/" + id_ + "?aviso=" + urllib.parse.quote(form.get("_aviso", [""])[0])
        elif ac == "retomar" and id_.startswith("criat-"): destino = "/criativos/" + ((D.ticket(id_) or {}).get("origem") or id_)
        elif ac == "montar_captacao": destino = "/construcao/" + id_ + "#imagens"
        elif ac.startswith("app_"): destino = "/upsell/" + id_ + "?aviso=" + urllib.parse.quote(form.get("_aviso", [""])[0])
        else: destino = ("/construcao/" + id_) if ac in VOLTA_PARA_A_CONSTRUCAO else ("/concepcao/" + id_)
        self.send_response(303); self.send_header("Location", destino); self.end_headers()

    def log_message(self, f, *a): pass


if __name__ == "__main__":
    print(u"painel em %s:%d (usuário %s, senha %s)" % (BIND, PORTA, USUARIO, "definida" if SENHA else "não definida"))
    ThreadingHTTPServer((BIND, PORTA), H).serve_forever()
