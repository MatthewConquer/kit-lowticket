# -*- coding: utf-8 -*-
"""Contas do Claude e do Codex (várias assinaturas, cada uma num diretório de configuração próprio).

Registro em painel/dados/_contas.json:
    {"claude": [{"id": "a", "nome": "Claude A", "dir": "/home/agentes/.claude", "ativa": true}, ...],
     "codex":  [{"id": "a", "nome": "Codex A",  "dir": "/home/agentes/.codex",  "ativa": true}, ...]}
Sem o arquivo, existe uma conta "a" de cada tipo nos diretórios padrão (~/.claude e ~/.codex).

- escolher(tipo): a conta que vai rodar o próximo processo: ativa, logada, fora de cooldown de limite, com menos
  processos rodando e, em empate, com a barra mais folgada. None quando nenhuma serve (o agente espera).
- Uso(tipo, conta): marca um processo rodando naquela conta (arquivo por pid em logs/contas/); some quando termina.
- marcar_limite / marcar_deslogada: estado em logs/contas/estado.json; escolher() respeita.
- uso(tipo, conta): a barra de verdade, pelos endpoints que as próprias CLIs consultam (Claude: /api/oauth/usage com o
  token do .credentials.json; Codex: chatgpt.com/backend-api/wham/usage com o token do auth.json), com cache de 90 s
  e atualização em segundo plano para o painel nunca esperar a rede.
- env_para(tipo, conta): o ambiente do subprocesso (CLAUDE_CONFIG_DIR, sem memória automática / CODEX_HOME).
"""
import io, json, os, shutil, subprocess, threading, time, urllib.error, urllib.request, uuid
from . import config

HOME = config.HOME
ARQ = os.path.join(config.RAIZ, "painel", "dados", "_contas.json")
DIR = os.path.join(config.LOGS_DIR, "contas")
ESTADO = os.path.join(DIR, "estado.json")
TIPOS = ("claude", "codex")
PADRAO = {"claude": os.path.join(HOME, ".claude"), "codex": os.path.join(HOME, ".codex")}
ARQ_LOGIN = {"claude": ".credentials.json", "codex": "auth.json"}
CACHE_SEG = 45
_lock = threading.Lock()


def _ler(p, padrao):
    try: return json.load(io.open(p, encoding="utf-8"))
    except Exception: return padrao


def _gravar(p, d):
    os.makedirs(os.path.dirname(p), exist_ok=True)
    tmp = p + ".tmp"; json.dump(d, io.open(tmp, "w", encoding="utf-8"), ensure_ascii=False, indent=1); os.replace(tmp, p)


def registro():
    d = _ler(ARQ, None)
    if not isinstance(d, dict):
        d = {t: [{"id": "a", "nome": t.capitalize() + " A", "dir": PADRAO[t], "ativa": True}] for t in TIPOS}
    for t in TIPOS: d.setdefault(t, [])
    return d


def contas(tipo): return [dict(c) for c in registro().get(tipo, [])]


def conta(tipo, id_): return next((c for c in contas(tipo) if c["id"] == id_), None)


def ativar(tipo, id_, ativa):
    d = registro(); ok = False
    for c in d.get(tipo, []):
        if c["id"] == id_: c["ativa"] = bool(ativa); ok = True
    if ok: _gravar(ARQ, d)
    return ok


def adicionar(tipo, nome):
    """Cria a conta (diretório de configuração próprio, com skills e config copiados) e devolve (conta, erro).
    O login continua sendo feito pelo operador (claude /login ou codex login), com o diretório desta conta."""
    if tipo not in TIPOS: return None, u"tipo inválido"
    d = registro(); usados = {c["id"] for c in d[tipo]}
    id_ = next(x for x in "abcdefghijklmnopqrstuvwxyz" if x not in usados)
    dir_ = PADRAO[tipo] if id_ == "a" and not os.path.exists(PADRAO[tipo] + "-a") else PADRAO[tipo] + "-" + id_
    os.makedirs(dir_, exist_ok=True)
    try: preparar_dir(tipo, dir_)
    except Exception as ex: return None, u"não consegui preparar %s: %s" % (dir_, ex)
    c = {"id": id_, "nome": (nome or "").strip() or (tipo.capitalize() + " " + id_.upper()), "dir": dir_, "ativa": True}
    d[tipo].append(c); _gravar(ARQ, d); return c, None


def preparar_dir(tipo, dir_):
    """O que uma conta nova precisa além do login: Claude usa skills e plugins (links para os da conta padrão) e o
    settings.json; Codex usa o config.toml (modelo, raciocínio, ferramentas)."""
    base = PADRAO[tipo]
    if tipo == "claude":
        for sub in ("skills", "plugins"):
            alvo, org = os.path.join(dir_, sub), os.path.join(base, sub)
            if not os.path.lexists(alvo) and os.path.exists(org): os.symlink(org, alvo)
        for f in ("settings.json",):
            if not os.path.exists(os.path.join(dir_, f)) and os.path.exists(os.path.join(base, f)): shutil.copy(os.path.join(base, f), dir_)
    else:
        for f in ("config.toml",):
            if not os.path.exists(os.path.join(dir_, f)) and os.path.exists(os.path.join(base, f)): shutil.copy(os.path.join(base, f), dir_)
        alvo, org = os.path.join(dir_, "skills"), os.path.join(base, "skills")
        if not os.path.lexists(alvo) and os.path.exists(org): os.symlink(org, alvo)


def remover(tipo, id_):
    d = registro(); antes = len(d.get(tipo, []))
    d[tipo] = [c for c in d.get(tipo, []) if c["id"] != id_]
    if len(d[tipo]) == antes: return u"conta não encontrada"
    _gravar(ARQ, d); return None


# Onde mora o token dentro do arquivo de login de cada tipo.
CHAVE_TOKEN = {"claude": ("claudeAiOauth", "accessToken"), "codex": ("tokens", "access_token")}


def logada(tipo, c):
    """Logada e ter TOKEN, nao ter arquivo.

    A CLI esvazia os campos quando perde a sessao e deixa o arquivo no lugar. Em 20/10/2026 as duas
    contas Claude ficaram com accessToken, refreshToken e expiresAt zerados, o painel mostrou as duas
    como logadas porque so olhava os.path.exists, o operador trocou a bandeira ativa achando que tinha
    resolvido, e as tres construcoes do fim da escala 6x1 morreram em "Failed to authenticate: OAuth
    session expired and could not be refreshed" sem ninguem entender por que."""
    fora, dentro = CHAVE_TOKEN[tipo]
    d = _ler(os.path.join(c["dir"], ARQ_LOGIN[tipo]), None)
    return bool(isinstance(d, dict) and (d.get(fora) or {}).get(dentro))


# ---------- processos rodando ----------
def _pasta_proc(tipo, id_): return os.path.join(DIR, "%s-%s" % (tipo, id_))


def _vivo(pid):
    try: os.kill(int(pid), 0); return True
    except Exception: return False


def rodando(tipo, id_):
    """Processos vivos marcados nesta conta (limpa os mortos)."""
    d = _pasta_proc(tipo, id_)
    if not os.path.isdir(d): return 0
    n = 0
    for f in os.listdir(d):
        if _vivo(f): n += 1
        else:
            try: os.remove(os.path.join(d, f))
            except OSError: pass
    return n


class Uso(object):
    """with contas.Uso("claude", c): ... marca o processo atual como rodando na conta (um processo pode marcar mais de
    uma vez, nos lotes paralelos do Codex: o arquivo leva um sufixo)."""
    def __init__(self, tipo, c, sufixo=""):
        self.p = os.path.join(_pasta_proc(tipo, c["id"]), str(os.getpid()) + (("-" + sufixo) if sufixo else ""))
    def __enter__(self):
        os.makedirs(os.path.dirname(self.p), exist_ok=True); io.open(self.p, "w").write(str(time.time())); return self
    def __exit__(self, *a):
        try: os.remove(self.p)
        except OSError: pass


# ---------- estado (limite, deslogada) ----------
# Planos que significam assinatura morta. Plano DESCONHECIDO (string vazia) nunca entra aqui: a
# consulta que falha devolve vazio, e barrar nisso tiraria todas as contas do ar por um soluço de
# rede. O Claude não reporta plano (`_consultar_claude` devolve ""), então a trava é do Codex na
# prática, sem precisar de if por tipo.
PLANOS_MORTOS = {"free"}


def plano_morto(tipo, c):
    """True só quando o cache de uso diz, com todas as letras, que a assinatura morreu.

    Lê o cache (arquivo local), nunca a rede: situacao() é chamada a cada escolha de processo e pelo
    painel de minuto em minuto."""
    return (_ler(_cache(tipo, c["id"]), {}).get("plano") or "").strip().lower() in PLANOS_MORTOS


def _estado(): return _ler(ESTADO, {})


def _chave(tipo, id_): return "%s-%s" % (tipo, id_)


def marcar_limite(tipo, c, segundos, texto=""):
    with _lock:
        e = _estado(); k = _chave(tipo, c["id"])
        e.setdefault(k, {})["limite_ate"] = time.time() + max(60, int(segundos)); e[k]["limite_texto"] = (texto or "")[-300:]
        e[k]["limites"] = int(e[k].get("limites") or 0) + 1; e[k]["ultimo_limite"] = time.strftime("%Y-%m-%d %H:%M:%S")
        _gravar(ESTADO, e)


def marcar_falha_instantanea(tipo, c):
    """Conta mais uma corrida que morreu em segundos sem gerar nada, e devolve quantas seguidas já são.

    Quem decide o que fazer com o número é o chamador: marcar de primeira deixa um soluço qualquer
    tirar uma conta do ar, e com duas contas Codex dois soluços param a fila inteira."""
    with _lock:
        e = _estado(); k = _chave(tipo, c["id"])
        n = int((e.get(k) or {}).get("instantaneas") or 0) + 1
        e.setdefault(k, {})["instantaneas"] = n; e[k]["ultima_instantanea"] = time.strftime("%Y-%m-%d %H:%M:%S")
        _gravar(ESTADO, e)
        return n


def limpar_falhas(tipo, c):
    """Zera a contagem: a conta deu sinal de vida (gerou peça, ou terminou bem)."""
    with _lock:
        e = _estado(); k = _chave(tipo, c["id"])
        if (e.get(k) or {}).pop("instantaneas", None) is not None: _gravar(ESTADO, e)


def marcar_deslogada(tipo, c):
    with _lock:
        e = _estado(); k = _chave(tipo, c["id"])
        e.setdefault(k, {})["deslogada_em"] = time.time(); _gravar(ESTADO, e)


def limpar_deslogada(tipo, c):
    """Tira a marca de deslogada, devolvendo a conta ao rodízio para a próxima rodada de verdade decidir.

    A marca só cai sozinha quando o arquivo de login fica MAIS NOVO que ela (situacao()), e o escolher()
    não sorteia conta marcada. Então uma marca que veio de uma rodada que falhou por outro motivo tranca
    a conta para sempre, sem ninguém perceber, porque a tela diz "refazer login" nos dois casos. Isto não
    afirma que o login está bom: se não estiver, a rodada seguinte marca de novo."""
    with _lock:
        e = _estado(); k = _chave(tipo, c["id"])
        if e.get(k, {}).pop("deslogada_em", None) is not None: _gravar(ESTADO, e)


def situacao(tipo, c):
    """'desativada' | 'sem login' | 'plano vencido' | 'deslogada' | 'limitada' | 'livre' e o instante
    em que a limitação acaba."""
    if not c.get("ativa", True): return "desativada", 0
    if not logada(tipo, c): return "sem login", 0
    # Assinatura morta vem antes da marca de deslogada e do limite: a conta tem token válido e
    # responde, o que engana as duas checagens de baixo. E ela tem uso ZERO, então sem isto o
    # escolher() a coloca na FRENTE da conta sadia, que é o que custou 210 corridas em 11/11/2026.
    if plano_morto(tipo, c): return "plano vencido", 0
    e = _estado().get(_chave(tipo, c["id"]), {})
    if e.get("deslogada_em"):
        # o login novo (arquivo mais novo que a marca) limpa a marca
        try: novo = os.path.getmtime(os.path.join(c["dir"], ARQ_LOGIN[tipo])) > float(e["deslogada_em"])
        except OSError: novo = False
        if not novo: return "deslogada", 0
    ate = float(e.get("limite_ate") or 0)
    if ate > time.time(): return "limitada", ate
    return "livre", 0


def escolher(tipo):
    """A conta para o próximo processo, ou None. Critério: livre; menos processos rodando; barra (5 h, depois semana)
    mais folgada pelo último uso conhecido."""
    livres = [c for c in contas(tipo) if situacao(tipo, c)[0] == "livre"]
    if not livres: return None
    def chave(c):
        u = uso(tipo, c) or {}
        return (rodando(tipo, c["id"]), u.get("cinco_h") if u.get("cinco_h") is not None else 0, u.get("semana") or 0)
    return sorted(livres, key=chave)[0]


def proxima_liberacao(tipo):
    """Quando a próxima conta limitada volta (segundos), ou None se não há conta que possa voltar sozinha."""
    ates = [ate for c in contas(tipo) for s, ate in [situacao(tipo, c)] if s == "limitada"]
    return max(60, int(min(ates) - time.time())) if ates else None


def env_para(tipo, c, base=None):
    env = dict(base if base is not None else os.environ)
    if tipo == "claude":
        env["CLAUDE_CONFIG_DIR"] = c["dir"]
        # sem memória automática: cada passo segue só o prompt dele. Ligada, o `claude -p` grava e relê
        # <conta>/projects/<pasta>/memory/MEMORY.md, e uma rodada dizia às seguintes "página pronta, não refazer" e
        # "o prompt do operador está errado" (02-...-latam-fr). Nome conferido no pacote instalado (2.1.273).
        env["CLAUDE_CODE_DISABLE_AUTO_MEMORY"] = "1"
    else: env["CODEX_HOME"] = c["dir"]
    return env


# ---------- a barra de verdade ----------
def _cache(tipo, id_): return os.path.join(DIR, "uso-%s-%s.json" % (tipo, id_))


def _consultar_claude(c):
    cred = _ler(os.path.join(c["dir"], ".credentials.json"), {}).get("claudeAiOauth") or {}
    tok = cred.get("accessToken")
    if not tok: return {"erro": u"sem login"}
    req = urllib.request.Request("https://api.anthropic.com/api/oauth/usage",
                                 headers={"Authorization": "Bearer " + tok, "anthropic-beta": "oauth-2025-04-20", "User-Agent": "claude-code"})
    try:
        j = json.loads(urllib.request.urlopen(req, timeout=8).read().decode("utf-8"))
    except urllib.error.HTTPError as ex:
        if ex.code == 401: _renovar_token_claude(c); return {"erro": u"token expirado; renovando"}
        return {"erro": u"HTTP %d" % ex.code}
    except Exception as ex:
        return {"erro": str(ex)[:80]}
    h, s = j.get("five_hour") or {}, j.get("seven_day") or {}
    return {"cinco_h": h.get("utilization"), "reset_5h": h.get("resets_at"), "semana": s.get("utilization"), "reset_semana": s.get("resets_at"),
            "plano": "", "janela_semana_seg": 7 * 86400}


_renovando = {}


def _renovar_token_claude(c):
    """O token OAuth do Claude dura horas; a CLI renova quando roda. Conta parada (desativada) fica com token vencido:
    uma chamada mínima renova, no máximo uma vez por hora."""
    k = c["dir"]
    if time.time() - _renovando.get(k, 0) < 3600: return
    _renovando[k] = time.time()
    claude = shutil.which("claude") or "claude"
    def run():
        try: subprocess.run([claude, "-p", "responda só: ok", "--model", "haiku", "--max-turns", "1"], input=b"", capture_output=True, timeout=120, env=env_para("claude", c), cwd="/tmp")
        except Exception: pass
    threading.Thread(target=run, daemon=True).start()


def _consultar_codex(c):
    a = _ler(os.path.join(c["dir"], "auth.json"), {}); t = a.get("tokens") or {}
    tok, acc = t.get("access_token"), t.get("account_id")
    if not tok: return {"erro": u"sem login"}
    h = {"Authorization": "Bearer " + tok, "User-Agent": "codex-cli", "Accept": "application/json"}
    if acc: h["ChatGPT-Account-Id"] = acc
    try:
        j = json.loads(urllib.request.urlopen(urllib.request.Request("https://chatgpt.com/backend-api/wham/usage", headers=h), timeout=8).read().decode("utf-8"))
    except urllib.error.HTTPError as ex:
        return {"erro": u"HTTP %d (token vencido? a CLI renova ao rodar)" % ex.code if ex.code in (401, 403) else u"HTTP %d" % ex.code}
    except Exception as ex:
        return {"erro": str(ex)[:80]}
    rl = j.get("rate_limit") or {}; p, s = rl.get("primary_window") or {}, rl.get("secondary_window") or {}
    def iso(ts): return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(ts)) if ts else None
    out = {"plano": j.get("plan_type") or "", "email": j.get("email") or "", "limite_batido": bool(rl.get("limit_reached"))}
    # a janela curta (5 h) e a longa (semana): o Codex chama de primária e secundária conforme o plano
    janelas = sorted([w for w in (p, s) if w], key=lambda w: w.get("limit_window_seconds") or 0)
    if janelas and (janelas[0].get("limit_window_seconds") or 0) <= 6 * 3600:
        out["cinco_h"], out["reset_5h"] = janelas[0].get("used_percent"), iso(janelas[0].get("reset_at")); janelas = janelas[1:]
    if janelas:
        out["semana"], out["reset_semana"], out["janela_semana_seg"] = janelas[0].get("used_percent"), iso(janelas[0].get("reset_at")), janelas[0].get("limit_window_seconds")
    # `rate_limit_reset_credits`: quantas vezes esta conta pode zerar a barra antes da hora. O campo
    # `applicable_available_count` NÃO quer dizer "dá para usar agora": em 29/09/2026 a conta A
    # consumiu a dela com esse campo em zero e sem estar travada. O que ele significa continua
    # desconhecido, então quem manda é `available_count`. Não vem em todo plano, e ausência é
    # ausência, não zero.
    rc = j.get("rate_limit_reset_credits")
    if isinstance(rc, dict):
        out["redefinicoes"] = {"disponiveis": rc.get("available_count"), "aplicaveis": rc.get("applicable_available_count")}
    return out


BASE_CODEX = "https://chatgpt.com/backend-api/wham"


def _codex_http(c, caminho, corpo=None):
    """Chamada autenticada no backend do Codex com o token DESTA conta. Devolve (status, json ou texto).

    Sem corpo é GET; com corpo é POST. O texto cru volta no erro de propósito: a mensagem do Codex é
    que diz o que fazer em seguida, e traduzir para "deu erro" joga isso fora."""
    a = _ler(os.path.join(c["dir"], "auth.json"), {}); t = a.get("tokens") or {}
    tok = t.get("access_token")
    if not tok: return 0, u"sem login"
    h = {"Authorization": "Bearer " + tok, "User-Agent": "codex-cli", "Accept": "application/json"}
    if t.get("account_id"): h["ChatGPT-Account-Id"] = t["account_id"]
    dados = None
    if corpo is not None:
        h["Content-Type"] = "application/json"
        dados = json.dumps(corpo).encode("utf-8")
    try:
        r = urllib.request.urlopen(urllib.request.Request(BASE_CODEX + caminho, data=dados, headers=h), timeout=20)
        return 200, json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as ex:
        return ex.code, ex.read().decode("utf-8", "replace")[:400]
    except Exception as ex:
        return 0, str(ex)[:200]


def redefinicoes(c):
    """As redefinições de barra desta conta do Codex, cada uma com id, status e validade."""
    st, d = _codex_http(c, "/rate-limit-reset-credits")
    return (d.get("credits") or []) if st == 200 and isinstance(d, dict) else []


def usar_redefinicao(c):
    """Consome UMA redefinição de barra desta conta do Codex. Devolve (ok, texto).

    Relê a lista antes de postar e consome o id que está `available` NAQUELE instante. O crédito é um
    por conta, expira em 30 dias e não volta, então postar às cegas podia gastar um que o app do
    celular já tinha usado, ou gastar dois num clique duplo. Sem crédito disponível não sai POST."""
    st, d = _codex_http(c, "/rate-limit-reset-credits")
    if st != 200 or not isinstance(d, dict):
        return False, u"não consegui ler as redefinições (HTTP %s): %s" % (st, d)
    livre = next((x for x in (d.get("credits") or []) if x.get("status") == "available"), None)
    if not livre:
        return False, u"nenhuma redefinição disponível nesta conta agora"
    st, r = _codex_http(c, "/rate-limit-reset-credits/consume",
                        {"credit_id": livre["id"], "redeem_request_id": str(uuid.uuid4())})
    if st != 200:
        return False, u"o Codex recusou (HTTP %s): %s" % (st, r)
    try: os.remove(_cache("codex", c["id"]))   # a barra velha não vale mais: a próxima leitura é de verdade
    except OSError: pass
    return True, u"redefinição aplicada: %s" % (livre.get("title") or livre["id"])


_atualizando = set()


def uso(tipo, c, esperar=False):
    """Último uso conhecido (cache); se estiver velho, atualiza em segundo plano (ou agora, com esperar=True)."""
    p = _cache(tipo, c["id"]); d = _ler(p, {})
    velho = time.time() - float(d.get("quando") or 0) > CACHE_SEG
    if velho and logada(tipo, c):
        if esperar: return _atualizar(tipo, c)
        k = _chave(tipo, c["id"])
        if k not in _atualizando:
            _atualizando.add(k)
            threading.Thread(target=_atualizar, args=(tipo, c), daemon=True).start()
    return d


def _atualizar(tipo, c):
    try:
        d = _consultar_claude(c) if tipo == "claude" else _consultar_codex(c)
        d["quando"] = time.time(); d["quando_txt"] = time.strftime("%H:%M:%S")
        _gravar(_cache(tipo, c["id"]), d); return d
    finally:
        _atualizando.discard(_chave(tipo, c["id"]))


def resumo(esperar=False):
    """Para o painel: uma linha por conta com situação, barra, processos. esperar=True consulta na hora se o cache
    estiver velho (a tela de contas); False usa o cache e atualiza em segundo plano (o Início)."""
    out = []
    for tipo in TIPOS:
        for c in contas(tipo):
            s, ate = situacao(tipo, c); u = uso(tipo, c, esperar=esperar) if s != "sem login" else {}
            out.append(dict(c, tipo=tipo, situacao=s, limite_ate=ate, rodando=rodando(tipo, c["id"]), uso=u,
                            estado=_estado().get(_chave(tipo, c["id"]), {})))
    return out
