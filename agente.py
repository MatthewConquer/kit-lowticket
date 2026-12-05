# -*- coding: utf-8 -*-
"""Agente autônomo de modelagem e construção de oferta: pega um ticket da fila, roda o fluxo passo a passo.

    python agente.py --nome agente-1            laço 24/7 (o systemd roda isto)
    python agente.py --nome agente-1 --uma-vez  processa um ticket e sai
    python agente.py --ticket <id>              força um ticket específico

Ticket (fila/<id>.json): oferta, fluxo, entrada, prioridade, estado, passo, historico, humano.
Fluxo (fluxos/<nome>.json): preambulo + lista de passos {nome, tipo: claude|codex|humano|script, ...}.
Estados: pendente -> em_andamento -> concluido | falhou | aguardando_humano (volta a em_andamento com a resposta).

Regras que o motor garante: um passo por vez e na ordem do fluxo (texto antes de imagem é ordem do fluxo);
limite de uso do Claude ou do Codex não falha o passo, dorme e retoma; cada passo concluído é salvo no
ticket (retomável depois de queda); N agentes dividem a mesma fila por trava de arquivo; fluxo da primeira fase
("primeira_fase_desde") não passa das 30 páginas do entregável sem o operador liberar o completo.
"""
import argparse, filecmp, io, json, os, re, subprocess, sys, time, traceback
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from motor import config, claude_cli, codex_cli, telegram, drive, limites, contas, notificacoes
from construcao import idiomas, bumps as bumps_mod

AGENTE = "agente-1"
ULTIMA_ATUALIZACAO = [0]
PRIMEIRA_FASE = 30   # páginas do entregável na primeira fase: "as 30 (ou todas, se o produto tiver menos)"


# ---------- ticket e fila ----------
def caminho(id_): return os.path.join(config.FILA_DIR, id_ + ".json")
def carregar(id_): return json.load(io.open(caminho(id_), encoding="utf-8"))
def salvar(t): io.open(caminho(t["id"]), "w", encoding="utf-8").write(json.dumps(t, ensure_ascii=False, indent=1))
def agora(): return time.strftime("%Y-%m-%d %H:%M:%S")
def log_ticket(t): return os.path.join(config.LOGS_DIR, t["id"] + ".log")


def _pid_vivo(pid):
    try: os.kill(pid, 0); return True
    except Exception: return False


def travar(id_):
    lock = caminho(id_) + ".lock"
    if os.path.exists(lock):
        try:
            dono, pid = io.open(lock).read().split()
            if dono == AGENTE or not _pid_vivo(int(pid)): os.remove(lock)
            else: return False
        except Exception: os.remove(lock)
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.write(fd, ("%s %d" % (AGENTE, os.getpid())).encode()); os.close(fd)
        return True
    except FileExistsError:
        return False


def destravar(id_):
    lock = caminho(id_) + ".lock"
    if os.path.exists(lock): os.remove(lock)


def pegar_ticket(forcar=None):
    ids = [forcar] if forcar else [f[:-5] for f in os.listdir(config.FILA_DIR) if f.endswith(".json") and not f.startswith("_")]
    cands = []
    for i in ids:
        try: t = carregar(i)
        except Exception: continue
        if t.get("estado", "pendente") in ("pendente", "em_andamento"): cands.append(t)
    cands.sort(key=lambda t: (t.get("prioridade", 5), t["id"]))
    for t in cands:
        if travar(t["id"]): return t
    return None


# ---------- fluxo ----------
def carregar_fluxo(nome):
    nome = config.ALIAS_FLUXO.get(nome, nome)   # ticket gravado antes do fluxo virar um só
    with io.open(os.path.join(config.FLUXOS_DIR, nome + ".json"), encoding="utf-8") as f:
        return json.load(f)


class _Seguro(dict):
    def __missing__(self, k): return "{" + k + "}"


def contexto(t):
    latam = (t.get("entrada") or {}).get("modo") == "latam"   # tickets criados antes do campo de ticket no painel
    for k, v in (("instrucoes", ""), ("moeda", "USD" if latam else "BRL"), ("preco_basico", "US$ 9.90" if latam else "R$ 27,90"), ("preco_completo", "US$ 14.90" if latam else "R$ 37,90")):
        t.setdefault("entrada", {}).setdefault(k, v)
    # o idioma do ticket alimenta os prompts do fluxo ({idioma_nome}, {pais}, {tag}...); o que o ticket já
    # tem (moeda e preços dos padrões acima, um país escolhido) continua mandando. Só no contexto, nunca
    # gravado no ticket: gravado, viajava na entrada que o levar_idioma copia e o idioma da origem vencia
    # o do ticket (trad-fr com {lang}=es esperando pagina/pt-es.json). sem_rastro tira o que já foi gravado assim.
    cod = idiomas.de_entrada(t["entrada"])
    en = dict(idiomas.variaveis(cod), codigo=cod); en.update(idiomas.sem_rastro(t["entrada"], cod))
    # {bumps_ptbr}: o passo bumps de uma oferta que não é em português grava também a versão em pt-BR para o operador
    en.setdefault("bumps_ptbr", bumps_mod.instrucao_ptbr(cod))
    c = _Seguro(id=t["id"], oferta=t["oferta"], oferta_dir=os.path.join(config.OFERTAS_DIR, t["oferta"]),
                ofertas_dir=config.OFERTAS_DIR, agente=AGENTE, raiz=config.RAIZ, entrada=_Seguro(en),
                respostas=_Seguro(t.get("respostas", {})), resposta=(t.get("humano") or {}).get("resposta", ""))
    return c


_RX_VAR = re.compile(r"\{([a-z_]+)(?:\[([^\]{}]+)\])?\}")


def preencher(texto, c):
    """Só {nome} e {nome[chave]} são substituídos; qualquer outra chave (JSON de exemplo no prompt) fica como está."""
    def sub(m):
        v = c.get(m.group(1))
        if v is None and isinstance(c.get("entrada"), dict): v = c["entrada"].get(m.group(1))   # {estilo_entregavel} etc. vivem na entrada
        if v is None: return m.group(0)
        if m.group(2) is not None:
            if not isinstance(v, dict) or m.group(2) not in v: return m.group(0)
            v = v[m.group(2)]
        return str(v)
    return _RX_VAR.sub(sub, texto or "")


def _epoca(s):
    try: return time.mktime(time.strptime(s, "%Y-%m-%d %H:%M:%S"))
    except Exception: return None


def inicio_do_passo(t):
    """Desde quando o passo atual pode ter gravado: o primeiro começo dele ou o fim do passo de antes, o que vier
    primeiro. Tentativa que falhou, retomada depois de queda e rodada anterior contam: trabalho já feito não reprova.
    A marca do começo é época, não texto: o histórico é hora local, e o fuso do servidor já mudou (UTC para -03)."""
    n, m, hs = t.get("passo", 0), t.get("inicio_passo") or {}, t.get("historico", [])
    txt = [h.get("inicio") for h in hs if h.get("passo") == n] + [h.get("fim") for h in hs if h.get("passo") == n - 1 and h.get("ok")]
    ts = [e for e in map(_epoca, txt) if e is not None]
    if m.get("passo") == n and isinstance(m.get("desde"), (int, float)): ts.append(m["desde"])
    return min(ts) if ts else None


def _gravou(p, orig, desde):
    """O passo gravou `p`: é de `desde` para cá e, havendo origem, difere do mesmo caminho nela. Numa pasta basta
    um arquivo dentro que cumpra as duas (as amostras traduzem só as 30 da primeira fase de Entregavel/prompts)."""
    if os.path.isdir(p):
        return any(_gravou(os.path.join(r, f), orig and os.path.join(orig, os.path.relpath(os.path.join(r, f), p)), desde)
                   for r, _, fs in os.walk(p) for f in fs)
    if desde is not None and os.path.getmtime(p) < desde: return False
    return not (orig and os.path.isfile(orig) and filecmp.cmp(p, orig, shallow=False))


def saidas_ok(passo, c, desde=None):
    """Cada saida_esperada existe e não está vazia. "saida_nova" (true para todas, ou a lista delas) cobra também que
    ESTE passo a tenha gravado: o passo 0 da tradução copia quase tudo da origem, e a fase de antes deixa pronto o
    que a seguinte refaz, então existir não prova trabalho. `desde` vem de inicio_do_passo."""
    nova, origem = passo.get("saida_nova") or [], (c.get("entrada") or {}).get("origem_dir")
    for rel in passo.get("saida_esperada", []):
        r = preencher(rel, c); p = os.path.join(c["oferta_dir"], r)
        if not os.path.exists(p) or (os.path.isfile(p) and os.path.getsize(p) == 0): return False, p
        if (nova is True or rel in nova) and not _gravou(p, origem and os.path.join(origem, r), desde):
            return False, p + u" (o que está lá é a cópia da origem ou é de antes deste passo)"
    return True, None


def condicao_ok(cond, c):
    """{"arquivo": "triagem.json", "campo": "aprovado"}: verdadeiro se o campo do JSON (na pasta da oferta) for verdadeiro.
    {"entrada": "status", "em": ["rodando", "escalando"]}: verdadeiro se o campo da entrada do ticket estiver na lista."""
    if "entrada" in cond:
        return str(c["entrada"].get(cond["entrada"], "")).lower() in [str(x).lower() for x in cond.get("em", [])]
    p = os.path.join(c["oferta_dir"], preencher(cond["arquivo"], c))
    try: return bool(json.load(io.open(p, encoding="utf-8")).get(cond["campo"]))
    except Exception: return False


def _fase_2_liberada(t):
    """O operador já liberou o entregável completo desta oferta: há um ticket compl-* dela na fila."""
    for f in os.listdir(config.FILA_DIR):
        if not (f.startswith("compl-") and f.endswith(".json")): continue
        try:
            if carregar(f[:-5]).get("oferta") == t["oferta"]: return True
        except Exception: continue
    return False


# o rótulo da lista: 'Primeira fase:', 'Primeira fase (30 páginas):', '(Primeira fase):', com ou sem negrito
_RX_PRIMEIRA = re.compile(r"primeira fase\)?(?:\s*\([^)\n]*\))?\s*:\s*[*_]*\s*", re.I)


def _so_numeros(s):
    """A linha é só lista de números de página ('001, 002, 024 e 029.'), sem frase no meio."""
    return not re.sub(r"\d{3}|\b(?:e|and|y|et)\b|[\s,;.*_]", u"", s)


def lista_primeira_fase(oferta_dir):
    """Os números da lista 'Primeira fase' do docs/08-entregavel.md ({1, 2, ..., 85}), ou None sem lista legível. A lista
    pode continuar nas linhas de baixo ('... 016, 017,' e na seguinte '018, 019, ...'); frase com número no meio
    ('Como a primeira fase foi montada: capa (001), ...') não conta."""
    try: linhas = io.open(os.path.join(oferta_dir, "docs", "08-entregavel.md"), encoding="utf-8").read().splitlines()
    except Exception: return None
    for i, linha in enumerate(linhas):
        m = _RX_PRIMEIRA.search(linha)
        if not m or not _so_numeros(linha[m.end():]): continue
        partes = [linha[m.end():]]
        for seguinte in linhas[i + 1:]:
            if not re.search(r"\d{3}", seguinte) or not _so_numeros(seguinte): break
            partes.append(seguinte)
        ns = set(int(x) for x in re.findall(r"\d{3}", u" ".join(partes)))
        if 5 <= len(ns) <= PRIMEIRA_FASE: return ns
    return None


def fora_da_primeira_fase(fluxo, t, c, rodou=True):
    """Nota de falha quando um fluxo da primeira fase ("primeira_fase_desde": o passo que monta as amostras) está com
    mais prompts em Entregavel/prompts do que a primeira fase: algum passo fez o trabalho do completar-entregavel, que
    só o operador libera. Nasceu do trad-en-02: o pacote-depoimentos traduziu e montou as 124 páginas e o
    conferir-imagens queimou o Codex três vezes com "faltam 94 peças". Vale do passo marcado em diante depois de rodar;
    antes de rodar, só depois dele, porque até ele a tradução tem as páginas todas copiadas da origem. None = dentro.
    O painel só libera o completo com a página pronta (montar-pagina), por isso a nota manda voltar o build antes."""
    nomes = [p["nome"] for p in fluxo.get("passos", [])]
    desde = fluxo.get("primeira_fase_desde")
    if desde not in nomes or t.get("passo", 0) < nomes.index(desde) + (0 if rodou else 1): return None
    pasta = os.path.join(c["oferta_dir"], "Entregavel", "prompts")
    arqs = [f for f in os.listdir(pasta) if f.endswith(".txt")] if os.path.isdir(pasta) else []
    lista = lista_primeira_fase(c["oferta_dir"])
    # com a lista do docs/08, página fora dela também estoura (a primeira fase de uma das ofertas é 001-024 + 029, 040...)
    fora = sorted(int(f[:3]) for f in arqs if f[:3].isdigit() and lista and int(f[:3]) not in lista)
    if (len(arqs) <= PRIMEIRA_FASE and not fora) or _fase_2_liberada(t): return None
    return (u"fora do escopo: Entregavel/prompts tem %d prompts%s e a primeira fase tem no máximo %d. O resto do entregável é "
            u"do completar-entregavel, que o operador só libera pelo painel com a página pronta, e o motor não gasta Claude nem "
            u"Codex com ele. O build tem de empacotar só a lista 'Primeira fase' do docs/08-entregavel.md (a PRIMEIRA_FASE "
            u"do conteudo.py, PRIMERA_FASE quando a origem escreveu o nome no idioma dela): restrinja o laço do build.py a ela, sem apagar página "
            u"nenhuma do conteudo.py e sem mudar o cabeçalho das páginas dela (o total 'de N' fica como era), reescreva o "
            u"título e as etapas do PROMPT-CODEX.txt para falarem só delas e rode o build até Entregavel/prompts ter só as dela"
            % (len(arqs), (u" (fora da lista 'Primeira fase': %s)" % u", ".join(u"%03d" % n for n in fora[:8]) + (u"..." if len(fora) > 8 else u"")) if fora else u"",
               PRIMEIRA_FASE))


def recusar(t, motivo):
    """Grava no ticket por que o motor recusou a tentativa deste passo: a próxima sessão recebe o motivo (sem ele, a
    sessão nova repete o erro: o trad-fr-02 esperou pt-es.json 12 vezes; os trad-*-01/11 empacotaram 94 e 127)."""
    t["recusa"] = {"passo": t["passo"], "motivo": motivo}
    return motivo


def _rodar_cmd(modelo, c, t, rotulo, timeout):
    """Roda um comando do fluxo ({raiz}, {oferta_dir}... preenchidos; python vira o interpretador do motor) na
    pasta da oferta, com a saída no log do ticket. Devolve (código de saída, saída)."""
    cmd = [preencher(x, c) for x in modelo]
    if cmd and cmd[0] in ("python", "python3"): cmd[0] = sys.executable   # mesmo fluxo no Windows e no Linux
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace", cwd=c["oferta_dir"],
                       timeout=timeout)
    with io.open(log_ticket(t), "a", encoding="utf-8") as f:
        f.write(u"\n===== %s %s rc=%s\n%s\n%s\n" % (rotulo, agora(), p.returncode, " ".join(cmd), (p.stdout + p.stderr)[-4000:]))
    return p.returncode, p.stdout + p.stderr


def conferencia_reprovada(passo, t, saida, pode_repetir):
    """A conferência do passo claude reprovou (código de saída diferente de 0; `saida` é o fim do que ela imprimiu).
    Na primeira vez, e havendo tentativa sobrando, recusa com a saída (o motivo vai no prompt da tentativa seguinte)
    e o motor repete o passo UMA vez. Na segunda, ou sem tentativa sobrando, avisa no Telegram e SEGUE: o passo
    fica ok e a nota guarda as divergências. Decisão do operador (28/09/2026): a conferência dos order bumps nunca
    derruba a construção; o que ela aponta vai para ele decidir no painel. A marca fica em t["conferencia"] e é
    gravada na hora, para a queda no meio da nova tentativa não dar ao passo uma terceira rodada.

    `conferir_trava` no passo inverte só o fim disso: a segunda reprovação devolve "sem_repetir", que o laço do
    executar já trata derrubando o ticket, e o dono retoma à mão. A primeira continua repetindo, então a chave não
    tira a tentativa de conserto: tira o perdão da segunda. Sem a chave nada muda, que é o padrão e a decisão de
    28/09/2026. Existe para o passo em que seguir é pior que parar: a referência técnica do fluxo projetar-upsell,
    onde o que passaria é frase sem fonte dentro do motor de um app que emite documento profissional."""
    repetiu = (t.get("conferencia") or {}).get("passo") == t["passo"]
    if pode_repetir and not repetiu:
        t["conferencia"] = {"passo": t["passo"], "desde": agora()}
        motivo = recusar(t, u"conferência reprovou: " + saida)
        salvar(t)
        return "falhou", motivo
    quando = u"também na nova tentativa" if repetiu else u"e não sobrou tentativa para repetir"
    if passo.get("conferir_trava"):
        # a marca sai junto: ela fica gravada quando o passo repete, e sobrevivendo à trava faria a
        # retomada à mão cair direto no "sem_repetir" na PRIMEIRA reprovação. O dono consertaria uma
        # linha, retomaria, e o ticket morreria na linha seguinte sem a tentativa de conserto.
        t.pop("conferencia", None); salvar(t)
        telegram.avisar(u"%s, passo %s: a conferência reprovou %s, e este passo trava: o ticket parou e espera "
                        u"você retomar.\n%s" % (t["id"], passo["nome"], quando, saida[-600:]))
        return "sem_repetir", u"a conferência reprovou e o passo trava: " + saida
    telegram.avisar(u"%s, passo %s: a conferência reprovou %s; o fluxo segue e as divergências ficam na nota do "
                    u"passo:\n%s" % (t["id"], passo["nome"], quando, saida[-600:]))
    return "ok", u"seguiu com a conferência reprovada: " + saida


def passo_claude(passo, fluxo, t, c):
    """"conferir": [cmd] (lista; o true dos passos codex é outra coisa) roda o comando depois que o agente
    terminou e a saída esperada apareceu. Código de saída diferente de 0 devolve "reprovou" com a saída do comando,
    e o executar decide com conferencia_reprovada: repete ESTE passo claude uma vez, com o motivo no prompt, e na
    segunda reprovação avisa e segue. Um passo script separado não serviria, porque o retomar reroda só o passo que
    falhou, e quem precisa refazer é o agente. Nasceu da contagem dos order bumps: o construcao/bumps.py --conferir
    compara o docs/05-bumps.md com o fato do checkout dele e cobra os 3 bumps nossos."""
    prompt = preencher(fluxo.get("preambulo", ""), c) + "\n\n" + preencher(passo["prompt"], c)
    rec = t.get("recusa") or {}
    if rec.get("passo") == t["passo"] and rec.get("motivo"):   # fica no ticket até o passo dar certo (limite, queda, retomar)
        prompt += (u"\n\nO MOTOR RECUSOU A TENTATIVA ANTERIOR DESTE PASSO: %s. Resolva isso nesta tentativa, "
                   u"sem refazer o que já está certo." % rec["motivo"])
    r = claude_cli.rodar(prompt, c["oferta_dir"], max_turnos=passo.get("max_turnos", 60),
                         timeout=passo.get("timeout", 3 * 3600), log=log_ticket(t))
    if r["limite"]: return "limite", r["texto"][-300:]
    ok, falta = saidas_ok(passo, c, inicio_do_passo(t))
    if r["ok"] and not ok: return "falhou", recusar(t, u"saída esperada não apareceu: " + falta)
    conferir = passo.get("conferir")
    if r["ok"] and isinstance(conferir, list) and conferir:
        rc, saida = _rodar_cmd(conferir, c, t, "conferir", passo.get("timeout_conferir", 600))
        if rc != 0: return "reprovou", (saida.strip()[-700:] or u"rc=%s" % rc)
    return ("ok" if r["ok"] else "falhou"), r["texto"][-300:]


MODERACAO = (u"A moderação de imagem do Codex barrou os prompts abaixo (HTTP 400 moderation_blocked, em geral "
             u"safety_violations=[violence]) e a peça deles não sai, por mais que se repita:\n%s\n\n"
             u"Reescreva SÓ o que provoca o bloqueio em cada um: a descrição das cenas e das fotos. Tire contato de mão ou dedo "
             u"com lâmina ou gume, corte em pele, sangue, ferimento, gesto de ataque, arma apontada, corpo ferido ou nu; troque "
             u"por um enquadramento técnico neutro (a ferramenta pousada, a mão longe do gume, vista de cima, o resultado pronto). "
             u"O texto que aparece na peça (título, caixas, legendas) fica literal; só troque uma palavra dele se ela for o "
             u"gatilho, mantendo o sentido. Cabeçalho, SALVE COMO, estrutura, estilo e restrições ficam como estão; acrescente "
             u"nas RESTRIÇÕES uma linha proibindo o que você tirou.\n"
             u"Se o prompt é gerado por um build em src/ (procure o texto da cena em src/), corrija na fonte e rode o build de "
             u"novo, senão a próxima geração do pacote devolve a cena barrada; confira que o prompt regerado saiu corrigido. "
             u"Não mexa em nenhum outro prompt, peça ou arquivo.")


def _moderacao(pastas, so, passo, t, c):
    """Peças barradas pela moderação: o Claude reescreve a cena dos prompts delas (na fonte, se houver build) e UMA
    passada de geração tenta de novo. None quando nada foi barrado; senão o resultado da passada, ou ("limite", nota)."""
    bloq = [os.path.relpath(os.path.join(p, b), c["oferta_dir"]) for p in pastas for b in codex_cli.bloqueadas(p, so)]
    if not bloq: return None
    with io.open(log_ticket(t), "a", encoding="utf-8") as f:
        f.write(u"\n===== codex: %d peça(s) barrada(s) pela moderação, reescrevendo o prompt: %s\n" % (len(bloq), ", ".join(bloq)))
    rc = claude_cli.rodar(MODERACAO % u"\n".join(u"- " + b for b in bloq), c["oferta_dir"], max_turnos=40, timeout=3600, log=log_ticket(t))
    if rc["limite"]: return "limite", rc["texto"][-300:]
    pendentes = [p for p in pastas if codex_cli.faltando(p, so)]
    r = codex_cli.rodar_varios(pendentes, so=so, timeout=passo.get("timeout", 4 * 3600), log=log_ticket(t), conferir=False, posto=t["id"])
    if r.get("deslogado"): return "limite", u"CODEX DESLOGADO: " + r["texto"][-300:]
    if r["limite"]: return "limite", r["texto"][-300:]
    r["bloqueadas"], r["pacotes"] = bloq, pendentes
    return r


def _ainda_bloqueadas(r):
    return (u"faltam %d peças mesmo com o prompt reescrito depois do bloqueio da moderação (%s); reescreva a cena à mão: %s"
            % (len(r["faltam"]), ", ".join(r["bloqueadas"]), ", ".join(r["faltam"][:6])))


def passo_codex(passo, fluxo, t, c):
    """Um pacote ("pasta") ou vários ao mesmo tempo ("pastas", com curinga), como chats separados no app.
    "conferir": true faz a conferência em lote das peças geradas e regera as reprovadas."""
    conferir = bool(passo.get("conferir"))
    if passo.get("pastas"):
        pastas = codex_cli.expandir(c["oferta_dir"], [preencher(x, c) for x in passo["pastas"]])
    else:
        pastas = [os.path.join(c["oferta_dir"], preencher(passo["pasta"], c))]
    pastas = [p for p in pastas if os.path.exists(os.path.join(p, "PROMPT-CODEX.txt"))]
    if not pastas: return "falhou", u"nenhum pacote com PROMPT-CODEX.txt em " + str(passo.get("pastas") or passo.get("pasta"))
    so = passo.get("so")
    arquivadas = []
    if passo.get("refazer") and not conferir:
        # ticket de correção: os prompts foram consertados e a peça em disco é a errada. Sem tirá-la da
        # frente, faltando() não acha nada a fazer e o passo fecha sem gerar (rimg-m01-atlas-de-poda-de-fruteiras,
        # 07/10/2026: 27 imagens com "SEE FORMULARY" intactas, 25 reprovadas na conferência seguinte).
        for p in pastas: arquivadas += codex_cli.arquivar_saidas(p, so)
    if not conferir:
        pastas = [p for p in pastas if codex_cli.faltando(p, so)]
        if not pastas: return "ok", u"todas as peças já existiam"
    r = codex_cli.rodar_varios(pastas, so=so, timeout=passo.get("timeout", 4 * 3600), log=log_ticket(t), conferir=conferir, posto=t["id"])
    if r.get("deslogado"): return "limite", u"CODEX DESLOGADO: " + r["texto"][-300:]
    if r["limite"]: return "limite", r["texto"][-300:]
    tentativa = 0
    while r["faltam"] and not conferir and tentativa < 2:
        # o Codex às vezes pula 1 ou 2 peças no fim de um lote grande: completa na hora em vez de falhar o passo
        tentativa += 1
        faltavam = len(r["faltam"])
        with io.open(log_ticket(t), "a", encoding="utf-8") as f: f.write(u"\n===== codex: faltam %d peças, passada extra %d\n" % (faltavam, tentativa))
        pendentes = [p for p in pastas if codex_cli.faltando(p, so)]
        r = codex_cli.rodar_varios(pendentes, so=so, timeout=passo.get("timeout", 4 * 3600), log=log_ticket(t), conferir=False, posto=t["id"])
        if r["limite"]: return "limite", r["texto"][-300:]
        if len(r["faltam"]) >= faltavam: break
    if r["faltam"] and not conferir:
        m = _moderacao(pastas, so, passo, t, c)
        if isinstance(m, tuple): return m
        if m is not None:
            if m["faltam"]: return "sem_repetir", _ainda_bloqueadas(m)
            r = m
    if r["faltam"] and conferir:
        # a conferência não gera peça que falta (um bump real: "faltam 28 peças" no conferir-bumps): UMA passada de geração só
        # nos pacotes com buraco e a conferência de novo neles. O que passa da primeira fase já foi barrado antes do passo
        # (fora_da_primeira_fase); se ainda faltar, repetir só queima Codex (trad-en-02: três vezes "faltam 94 peças")
        minutos = r["minutos"]
        pendentes = [p for p in pastas if codex_cli.faltando(p, so)]
        with io.open(log_ticket(t), "a", encoding="utf-8") as f:
            f.write(u"\n===== codex: a conferência achou %d peças faltando, gerando em %d pacote(s) antes de conferir de novo\n"
                    % (len(r["faltam"]), len(pendentes)))
        for conf in ((False, True) if pendentes else ()):
            r = codex_cli.rodar_varios(pendentes, so=so, timeout=passo.get("timeout", 4 * 3600), log=log_ticket(t), conferir=conf, posto=t["id"])
            if r.get("deslogado"): return "limite", u"CODEX DESLOGADO: " + r["texto"][-300:]
            if r["limite"]: return "limite", r["texto"][-300:]
            minutos += r["minutos"]
            if r["faltam"]: break
        m = _moderacao(pastas, so, passo, t, c) if r["faltam"] else None
        if isinstance(m, tuple): return m
        if m is not None:
            minutos += m["minutos"]
            if m["faltam"]: return "sem_repetir", _ainda_bloqueadas(m)
            r = codex_cli.rodar_varios(m["pacotes"], so=so, timeout=passo.get("timeout", 4 * 3600), log=log_ticket(t), conferir=True, posto=t["id"])
            if r.get("deslogado"): return "limite", u"CODEX DESLOGADO: " + r["texto"][-300:]
            if r["limite"]: return "limite", r["texto"][-300:]
            minutos += r["minutos"]
        if r["faltam"]:
            return "sem_repetir", (u"faltam %d peças mesmo depois de uma passada de geração antes da conferência (Entregavel/prompts "
                                   u"com mais peças do que o passo de imagens gerou?): %s" % (len(r["faltam"]), ", ".join(r["faltam"][:6])))
        return "ok", u"%s pacote(s), %d min (%d gerado(s) de novo antes de conferir)" % (len(pastas), minutos, len(pendentes))
    if r["faltam"]: return "falhou", u"faltam %d peças: %s" % (len(r["faltam"]), ", ".join(r["faltam"][:6]))
    if arquivadas:
        return "ok", u"%s pacote(s), %d min, %d peça(s) antiga(s) arquivada(s) em saida/_substituidas" % (
            len(pastas), r["minutos"], len(arquivadas))
    return "ok", u"%s pacote(s), %d min" % (len(pastas), r["minutos"])


def passo_script(passo, fluxo, t, c):
    rc, saida = _rodar_cmd(passo["cmd"], c, t, "script", passo.get("timeout", 3600))
    saida = saida[-300:]
    # `rc_ok`: os códigos de saída com que ESTE script diz "não havia o que fazer", e que por isso não
    # matam o ticket. O motivo fica escrito na linha do tempo, porque passar batido em silêncio seria
    # pior que falhar. Qualquer outro código continua sendo falha: rc_ok não é licença para engolir
    # traceback. Nasceu do garimpo: página do concorrente que é SPA não tem tag <img> nenhuma, e as
    # onze avaliações que caíram nisso morriam antes da triagem, que nem usa imagem.
    if rc and rc in (passo.get("rc_ok") or []):
        return "ok", u"nada a fazer: " + saida.strip()
    return ("ok" if rc == 0 else "falhou"), saida


def passo_humano(passo, fluxo, t, c):
    h = t.get("humano") or {}
    if h.get("resposta") and h.get("passo") == t["passo"]:
        t.setdefault("respostas", {})[passo["nome"]] = h["resposta"]
        t["humano"] = {}
        return "ok", u"resposta: " + h["resposta"][:120]
    t["humano"] = {"passo": t["passo"], "pergunta": preencher(passo["pergunta"], c), "resposta": None, "desde": agora()}
    t["estado"] = "aguardando_humano"; salvar(t)
    telegram.avisar(u"%s precisa de você (passo %d, %s):\n%s\n\nResponda aqui com:  %s: <sua resposta>"
                    % (t["id"], t["passo"] + 1, passo["nome"], t["humano"]["pergunta"], t["id"]))
    return "aguardando", ""


EXECUTORES = {"claude": passo_claude, "codex": passo_codex, "script": passo_script, "humano": passo_humano}


# ---------- sino do painel ----------
# o que vira notificação quando termina: a oferta (página e mockups) e as fases liberadas depois dela
FIM = (("compl-", u"Conteúdo principal pronto"), ("bonus-", u"Bônus prontos"), ("bump-", u"Order bumps prontos"),
       ("constr-", u"Oferta pronta (página e mockups)"), ("trad-", u"Oferta pronta (página e mockups)"))
MERCADO = {"pt": "BR", "es": "LATAM", "fr": "FR", "en": "EN"}


def _ler(id_):
    try: return carregar(id_)
    except Exception: return None


def _link(t):
    u"""A página do painel que mostra este ticket: abri-la fecha a notificação dele."""
    if t.get("lote"): return u"/concepcao/" + t["id"]
    if t["id"].startswith("criat-"): return u"/criativos/" + (t.get("origem") or t["id"])
    return u"/construcao/" + t["id"]


def _rotulo(t):
    en = t.get("entrada") or {}
    return u"%s · %s" % (en.get("titulo") or t["id"], MERCADO.get(idiomas.de_entrada(en), u"BR"))


def notificar_fim(t):
    u"""Ticket concluído: notifica a fase; e, quando a oferta e todas as fases liberadas dela estão prontas, a oferta completa.
    O garimpo não notifica ticket a ticket: o resumo do lote (painel/publicar.py) é a notificação dele."""
    titulo = next((n for pref, n in FIM if t["id"].startswith(pref)), None)
    if not titulo or t.get("lote"): return
    notificacoes.notificar(titulo, _rotulo(t), _link(t), chave="fim:" + t["id"])
    base = _ler(t.get("origem") or t["id"]) or {}
    if not base.get("id", "").startswith(("constr-", "trad-")) or base.get("estado") != "concluido": return
    resto = base["id"].split("-", 1)[1]
    fases = {p: _ler(p + resto) for p in ("compl-", "bonus-", "bump-")}
    if not (fases["compl-"] and fases["bonus-"]): return          # conteúdo e bônus ainda nem liberados
    if any(f and f.get("estado") != "concluido" for f in fases.values()): return
    notificacoes.notificar(u"Oferta completa", u"%s: página, conteúdo, bônus%s prontos" % (_rotulo(base), u" e bumps" if fases["bump-"] else u""),
                           _link(base), chave="completa:" + base["id"])


def notificar_erro(t, nota):
    if t.get("lote"): return          # concepção do garimpo que falha entra no resumo do lote
    notificacoes.notificar(u"Erro: %s" % _rotulo(t), (nota or u"")[-300:], _link(t), tipo="erro")


def executar(t):
    fluxo = carregar_fluxo(t["fluxo"])
    passos = fluxo["passos"]
    c = contexto(t)
    os.makedirs(c["oferta_dir"], exist_ok=True)
    if t.get("estado") == "pendente" and fluxo.get("avisar_passos", True):
        telegram.avisar(u"%s começou: %s (%d passos) no %s" % (t["id"], t["fluxo"], len(passos), AGENTE))
    t["estado"] = "em_andamento"; t.setdefault("passo", 0); t.setdefault("historico", []); t["agente"] = AGENTE; salvar(t)
    while t["passo"] < len(passos):
        p = passos[t["passo"]]
        c = contexto(t)          # refeito a cada passo: respostas do humano entram no contexto
        if p.get("condicao") and not condicao_ok(p["condicao"], c):
            t["historico"].append({"passo": t["passo"], "nome": p["nome"], "inicio": agora(), "fim": agora(), "ok": True, "nota": "pulado (condição falsa)"})
            if p.get("aviso_pulado"): telegram.avisar(u"%s: %s" % (t["id"], preencher(p["aviso_pulado"], c)))
            t["passo"] += 1; salvar(t); continue
        if p.get("aviso"): telegram.avisar(u"%s: %s" % (t["id"], preencher(p["aviso"], c)))
        if p.get("saida_nova") and (t.get("inicio_passo") or {}).get("passo") != t["passo"]:
            t["inicio_passo"] = {"passo": t["passo"], "desde": int(time.time())}; salvar(t)   # o saida_nova mede daqui, mesmo depois de queda
        nomes = [x["nome"] for x in passos]; desde = fluxo.get("primeira_fase_desde")
        amostras = nomes.index(desde) if desde in nomes else None
        if amostras is not None and t["passo"] == amostras + 1 and t.get("voltas_amostras", 0) < 2:
            # quem empacotou além da primeira fase foi o passo das amostras (o build copiado de uma origem que já liberou o
            # completo monta o produto inteiro): o passo seguinte não roda, o fluxo volta para ele levando o motivo
            volta = fora_da_primeira_fase(fluxo, t, c, rodou=False)
            if volta:
                t["historico"].append({"passo": t["passo"], "nome": p["nome"], "inicio": agora(), "fim": agora(), "ok": False,
                                       "nota": u"voltou para %s: %s" % (desde, volta)})
                t["passo"] = amostras; recusar(t, volta); t["voltas_amostras"] = t.get("voltas_amostras", 0) + 1
                t["inicio_passo"] = {"passo": amostras, "desde": int(time.time())}; salvar(t)
                telegram.avisar(u"%s: pacote além da primeira fase; refazendo o passo %s" % (t["id"], desde))
                continue
        tentativas = 0
        while True:
            inicio, fora, recusado = agora(), None, False
            try:
                # primeira fase estourada: o passo nem roda (só queimaria conta). O passo das amostras é conferido depois de
                # rodar e repete sabendo o motivo; o último, que não tem seguinte, também se confere depois
                fora = fora_da_primeira_fase(fluxo, t, c, rodou=False)
                estado, nota = ("falhou", fora) if fora else EXECUTORES[p["tipo"]](p, fluxo, t, c)
                if estado == "reprovou":
                    estado, nota = conferencia_reprovada(p, t, nota, tentativas < p.get("tentativas", 2))
                if estado == "ok" and t["passo"] == len(passos) - 1: fora = fora_da_primeira_fase(fluxo, t, c)
                if fora: estado, nota = "falhou", fora
                elif estado == "ok" and t["passo"] == amostras:
                    rec = fora_da_primeira_fase(fluxo, t, c)
                    if rec: estado, nota, recusado = "falhou", recusar(t, rec), True
            except Exception:
                estado, nota = "falhou", traceback.format_exc()[-400:]
            if estado == "limite":
                tipo = "codex" if p["tipo"] == "codex" else "claude"
                if contas.escolher(tipo) and "nenhuma conta" not in (nota or ""):
                    # esta conta bateu no limite (ou deslogou), mas há outra livre: repete o passo nela, sem dormir
                    telegram.avisar(u"%s, passo %s: limite numa conta do %s; seguindo em outra conta" % (t["id"], p["nome"], tipo))
                    time.sleep(5); continue
                seg = contas.proxima_liberacao(tipo) or limites.segundos_ate_reabrir(nota)
                extra = (u" | " + nota[:300]) if ("DESLOGADO" in (nota or "") or "nenhuma conta" in (nota or "")) else u""
                limites.dormir(min(seg, limites.DORMIR_MAX), lambda m: telegram.avisar(u"%s, passo %s: %s%s" % (t["id"], p["nome"], m, extra)))
                continue
            if estado == "aguardando":
                destravar(t["id"]); return
            t["historico"].append({"passo": t["passo"], "nome": p["nome"], "inicio": inicio, "fim": agora(), "ok": estado == "ok", "nota": nota})
            if estado == "ok":
                for k in ("recusa", "conferencia"):
                    if (t.get(k) or {}).get("passo") == t["passo"]: t.pop(k, None)
                break
            tentativas += 1
            # nem o fora do escopo nem a peça que falta se desfazem repetindo; as amostras recusadas repetem uma vez
            if fora or estado == "sem_repetir" or (recusado and tentativas > 1) or tentativas > p.get("tentativas", 2):
                t["estado"] = "falhou"; salvar(t); destravar(t["id"])
                telegram.avisar(u"%s FALHOU no passo %d (%s): %s" % (t["id"], t["passo"] + 1, p["nome"], nota))
                notificar_erro(t, u"passo %d (%s): %s" % (t["passo"] + 1, p["nome"], nota))
                return
            time.sleep(60)
        t["passo"] += 1; salvar(t)
        if p.get("sincronizar", True): drive.sincronizar(c["oferta_dir"])
        if fluxo.get("avisar_passos", True):
            telegram.avisar(u"%s: passo %d/%d ok (%s)" % (t["id"], t["passo"], len(passos), p["nome"]))
    t["estado"] = "concluido"; t["fim"] = agora(); salvar(t); destravar(t["id"])
    drive.sincronizar(c["oferta_dir"])
    telegram.avisar(u"%s CONCLUÍDO: %s" % (t["id"], c["oferta_dir"]))
    try: notificar_fim(t)
    except Exception: traceback.print_exc()      # o sino nunca derruba a conclusão do ticket


# ---------- manutenção ----------
def atualizar_repos():
    """git pull das skills, do vault e deste repositório (se o motor mudou, reinicia o processo)."""
    if time.time() - ULTIMA_ATUALIZACAO[0] < 600: return
    ULTIMA_ATUALIZACAO[0] = time.time()
    for d in (config.SKILLS_DIR, os.path.join(config.OFERTAS_DIR, "ARSENAL - Mockups")):
        if os.path.isdir(os.path.join(d, ".git")):
            subprocess.run(["git", "-C", d, "pull", "--ff-only", "-q"], capture_output=True)
    sinc = os.path.join(config.VAULT_DIR, "motor", "sincronizar.py")
    if os.path.exists(sinc): subprocess.run([sys.executable, sinc, "puxar"], capture_output=True, cwd=config.VAULT_DIR)
    if os.path.isdir(os.path.join(config.RAIZ, ".git")):
        antes = subprocess.run(["git", "-C", config.RAIZ, "rev-parse", "HEAD"], capture_output=True, text=True).stdout
        subprocess.run(["git", "-C", config.RAIZ, "pull", "--ff-only", "-q"], capture_output=True)
        depois = subprocess.run(["git", "-C", config.RAIZ, "rev-parse", "HEAD"], capture_output=True, text=True).stdout
        if antes != depois:
            print(u"motor atualizado; reiniciando"); os.execv(sys.executable, [sys.executable] + sys.argv)


def main():
    global AGENTE
    ap = argparse.ArgumentParser()
    ap.add_argument("--nome", default=os.environ.get("AGENTE_NOME", "agente-1"))
    ap.add_argument("--ticket"); ap.add_argument("--uma-vez", action="store_true")
    a = ap.parse_args(); AGENTE = a.nome
    print(u"%s: fila=%s ofertas=%s env=%s" % (AGENTE, config.FILA_DIR, config.OFERTAS_DIR, config.ENV_USADO))
    while True:
        atualizar_repos()
        t = pegar_ticket(a.ticket)
        if t:
            try: executar(t)
            except Exception:
                destravar(t["id"]); telegram.avisar(u"%s: erro no motor\n%s" % (t["id"], traceback.format_exc()[-600:]))
                notificar_erro(t, u"erro no motor: " + traceback.format_exc()[-300:])
            if a.uma_vez or a.ticket: return
        else:
            if a.uma_vez or a.ticket: print(u"fila vazia"); return
            time.sleep(60)


if __name__ == "__main__":
    main()
