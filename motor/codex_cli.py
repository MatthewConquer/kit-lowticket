# -*- coding: utf-8 -*-
"""Roda pacotes de imagens no Codex (login ChatGPT, barra única) via rodar_codex.py da skill pacote-codex.

- gerar: um pacote, sem conferência peça a peça (rápido); `so` restringe aos prefixos.
- conferir: conferência em lote das peças geradas + regeração das reprovadas.
- Vários pacotes ao mesmo tempo (como o operador faz com chats separados): `rodar_varios`.
Devolve dict: ok, limite, texto, faltam, minutos.
"""
import glob, io, os, re, shutil, subprocess, sys, threading, time
from . import limites, config, contas, semaforo

# Ofertas no Codex ao mesmo tempo, na ordem da fila. MEXER NESTE NUMERO NAO DESAFOGA O QUE JA ESTA NO
# AR, e isso custou uma hora para descobrir em 30/09/2026: cada agente le o valor quando nasce, entao
# os que ja estao rodando seguem com o teto velho e nunca tentam as vagas novas. E a fila e FIFO: so o
# primeiro tenta pegar vaga, entao um agente antigo na frente segura as vagas novas para todo mundo
# atras, inclusive para os agentes novos que ja nasceram com o teto maior. O efeito aparece quando a
# geracao atual de agentes termina. O melhor momento de ajustar e com a fila vazia.
POSTOS_CODEX = int(os.environ.get("POSTOS_CODEX", "5"))
DIAS_IMAGENS = int(os.environ.get("CODEX_DIAS_IMAGENS", "2"))   # generated_images/ mais velho que isso é apagado

# O que o Codex escreve em saida/. Serve para reconhecer a peça órfã sem confundi-la com registro.
GERADAS = frozenset((".png", ".jpg", ".jpeg", ".webp", ".pdf", ".svg"))


# Peça que a moderação de imagem barra sempre e que o operador mandou seguir sem: o prompt vai para <pacote>/_fora-moderacao/
# e, enquanto estiver lá, não conta como peça a gerar, mesmo que o build o regere em prompts/ (compl-en-02-30-cortes,
# 31/10/2026: o traduzir-restante regerou a 007 que tinha sido tirada e o imagens-entregavel falhou nela de novo).
FORA = "_fora-moderacao"


def _alvos(pasta, so=None):
    """(prompt relativo à pasta, caminho absoluto do que ele escreve) para cada prompt do pacote.

    Procura prompts/ na pasta e em subpastas (pacote com um pacote por bônus); `so` restringe aos
    prefixos de nome pedidos. Prompt sem linha SALVE COMO fica de fora: não há peça para apontar, e também o
    que o operador tirou do pacote (FORA)."""
    out = []
    for raiz, dirs, _ in os.walk(pasta):
        if "saida" in dirs: dirs.remove("saida")
        if os.path.basename(raiz) != "prompts": continue
        base = os.path.dirname(raiz)
        for f in sorted(os.listdir(raiz)):
            if not f.endswith(".txt") or (so and not any(f.startswith(x) for x in so)): continue
            if os.path.exists(os.path.join(base, FORA, f)): continue
            alvo = None
            with io.open(os.path.join(raiz, f), encoding="utf-8", errors="replace") as fp:
                for l in fp:
                    if l.strip().upper().startswith("SALVE COMO"):
                        alvo = l.split(":", 1)[1].strip(); break
                    if l.startswith("===="): break
            if alvo:
                out.append((os.path.relpath(os.path.join(raiz, f), pasta), os.path.join(base, alvo)))
    return out


def faltando(pasta, so=None):
    """Prompts .txt cujo SALVE COMO ainda não existe (o pacote é retomável)."""
    return [p for p, alvo in _alvos(pasta, so) if not os.path.exists(alvo)]


def bloqueadas(pasta, so=None):
    """Prompts cuja peça falta porque a moderação de imagem barrou (linha "moderation_blocked" com o nome da peça no
    _falhas.txt da saida dela). Repetir o mesmo prompt dá o mesmo bloqueio: trad-en-02-30-cortes, 28/10/2026, onze
    "safety_violations=[violence]" seguidos na 007 (afiar a faca) e o passo falhando três vezes."""
    linhas, out = {}, []
    for p, alvo in _alvos(pasta, so):
        if os.path.exists(alvo): continue
        d = os.path.dirname(alvo)
        if d not in linhas:
            try:
                with io.open(os.path.join(d, "_falhas.txt"), encoding="utf-8", errors="replace") as f:
                    linhas[d] = [l for l in f if "moderation_blocked" in l]
            except OSError: linhas[d] = []
        if any(os.path.basename(alvo) in l for l in linhas[d]): out.append(p)
    return out


def arquivar_saidas(pasta, so=None):
    """Move para saida/_substituidas-NNN/ a peça que cada prompt do pacote escreveria, se ela existe.

    Serve ao ticket de CORREÇÃO: os prompts foram consertados e as peças em disco são as erradas. Sem
    isto, faltando() não acha nada a fazer e o passo fecha como "todas as peças já existiam" sem
    gerar nada, que foi o que aconteceu com as 27 imagens de m01-atlas-de-poda-de-fruteiras em 07/10/2026.

    Nada é apagado e os prompts não são tocados: o que sai de cena continua inteiro na pasta de
    guarda, e cada rodada ganha a sua, para a anterior não ser sobrescrita. Devolve os caminhos
    arquivados, relativos à pasta do pacote."""
    todos = _alvos(pasta, so)
    pares = [(p, alvo) for p, alvo in todos if os.path.exists(alvo)]
    # Peça órfã: arquivo gerado em saida/ que nenhum prompt reivindica. É o que um build corrigido
    # deixa para trás quando para de gerar uma página (RDS: 3 cards sem dose escrita em fonte nenhuma
    # saíram do build e os PNG antigos com "SEE FORMULARY" continuaram em saida/, que é de onde o
    # montador do livro lê). O que começa com "_" é registro da rodada e fica.
    reivindicados = {alvo for _, alvo in _alvos(pasta)}
    saida = os.path.join(pasta, "saida")
    if os.path.isdir(saida):
        for f in sorted(os.listdir(saida)):
            caminho = os.path.join(saida, f)
            if f.startswith("_") or not os.path.isfile(caminho): continue
            if os.path.splitext(f)[1].lower() not in GERADAS: continue
            if caminho in reivindicados: continue
            if so and not any(f.startswith(x) for x in so): continue
            pares.append((None, caminho))
    if not pares: return []
    guardas = [d for d in os.listdir(os.path.join(pasta, "saida"))] if os.path.isdir(os.path.join(pasta, "saida")) else []
    usados = [int(d.rsplit("-", 1)[-1]) for d in guardas
              if d.startswith("_substituidas-") and d.rsplit("-", 1)[-1].isdigit()]
    guarda = os.path.join(pasta, "saida", "_substituidas-%03d" % ((max(usados) + 1) if usados else 1))
    arquivadas = []
    for _, alvo in pares:
        destino = os.path.join(guarda, os.path.relpath(alvo, os.path.join(pasta, "saida"))) \
            if alvo.startswith(os.path.join(pasta, "saida") + os.sep) \
            else os.path.join(guarda, os.path.basename(alvo))
        if not os.path.isdir(os.path.dirname(destino)): os.makedirs(os.path.dirname(destino))
        shutil.move(alvo, destino)
        arquivadas.append(os.path.relpath(alvo, pasta).replace(os.sep, "/"))
    return sorted(arquivadas)


MAX_CODEX = int(os.environ.get("MAX_CODEX", "4"))
_SLOTS = os.path.join(config.LOGS_DIR, "codex_slots")


def _vivo(pid):
    try: os.kill(int(pid), 0); return True
    except Exception: return False


def _pegar_vaga():
    """Semáforo entre processos: no máximo MAX_CODEX `codex exec` ao mesmo tempo no servidor (memória e barra)."""
    os.makedirs(_SLOTS, exist_ok=True)
    while True:
        for i in range(MAX_CODEX):
            lock = os.path.join(_SLOTS, "slot-%d.lock" % i)
            if os.path.exists(lock):
                try:
                    if _vivo(io.open(lock).read().strip()): continue
                    os.remove(lock)
                except Exception: continue
            try:
                fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY); os.write(fd, str(os.getpid()).encode()); os.close(fd)
                return lock
            except FileExistsError:
                continue
        time.sleep(15)


def _soltar_vaga(lock):
    try: os.remove(lock)
    except Exception: pass


def _ambiente(conta):
    env = contas.env_para("codex", conta)
    env["CODEX_MODELO"] = config.MODELO_CODEX
    env["CODEX_RACIOCINIO"] = config.RACIOCINIO_CODEX
    return env


def limpar_imagens(conta):
    """generated_images/ do CODEX_HOME cresce 1 a 2 GB por oferta; as peças já foram copiadas para saida/."""
    d = os.path.join(conta["dir"], "generated_images")
    if not os.path.isdir(d): return
    corte = time.time() - DIAS_IMAGENS * 86400
    for sub in os.listdir(d):
        p = os.path.join(d, sub)
        try:
            if os.path.isdir(p) and os.path.getmtime(p) < corte: shutil.rmtree(p, ignore_errors=True)
        except OSError: pass


def rodar(pasta, so=None, timeout=4 * 3600, log=None, conferir=False):
    cmd = [sys.executable, config.RODAR_CODEX, pasta]
    if conferir: cmd.append("--conferir")
    elif so: cmd += ["--so"] + list(so)
    conta = contas.escolher("codex")
    if not conta:
        seg = contas.proxima_liberacao("codex")
        return {"ok": False, "limite": True, "sem_conta": True, "deslogado": False, "faltam": faltando(pasta, so), "minutos": 0, "bruto": "", "pasta": pasta,
                "texto": u"nenhuma conta do Codex disponível (%s)" % (u"a próxima volta em %d min" % (seg // 60) if seg else u"todas desativadas ou sem login")}
    ultima = os.path.join(pasta, "saida", "_ultima_mensagem.txt")
    lg = os.path.join(pasta, "saida", "_codex.log")
    # Só conta o que ESTA execução escreveu. O _codex.log acumula todas as rodadas do pacote e o
    # _ultima_mensagem.txt fica da anterior quando o Codex nem abre ("nada gerado para conferir"). Em
    # 21-22/10/2026 o 429 de uma rodada antiga, lido na cauda do log, virou "limite" a cada conferência
    # de pacote com peça faltando: a conta era marcada, o passo trocava de conta e repetia, e três
    # tickets ficaram 17 h nisso queimando as contas C e D até 100% sem gerar peça nenhuma.
    try: log_antes = os.path.getsize(lg)
    except OSError: log_antes = 0
    try: ultima_antes = os.path.getmtime(ultima)
    except OSError: ultima_antes = None
    vaga = _pegar_vaga()
    t0 = time.time()
    try:
        with contas.Uso("codex", conta, sufixo=str(threading.get_ident())):
            p = subprocess.run(cmd, capture_output=True, cwd=pasta, timeout=timeout, env=_ambiente(conta))
        out, rc = (p.stdout + p.stderr).decode("utf-8", "replace"), p.returncode
    except subprocess.TimeoutExpired:
        out, rc = u"tempo esgotado (%d s)" % timeout, 124
    finally:
        _soltar_vaga(vaga)
        try: limpar_imagens(conta)
        except Exception: pass
    try: nova = os.path.getmtime(ultima) != ultima_antes
    except OSError: nova = False
    texto = io.open(ultima, encoding="utf-8", errors="replace").read() if nova else out
    cauda = ""
    if os.path.exists(lg):
        with io.open(lg, "rb") as f:
            f.seek(log_antes if os.path.getsize(lg) >= log_antes else 0)
            cauda = f.read().decode("utf-8", "replace")[-6000:]
    faltam = faltando(pasta, so)
    # só é limite se ficou peça faltando: pacote completo com "rate limit" citado no relatório não é limite
    limite = bool(faltam) and (limites.eh_limite(texto[-1500:]) or limites.eh_limite(out[-1500:]) or limites.eh_limite(cauda[-1500:]))
    # sessão do ChatGPT revogada no servidor (refresh token rotacionado por outro login da mesma conta): não é falha do
    # pacote; o agente espera e tenta de novo, e o Telegram avisa o que fazer
    deslogado = bool(faltam) and bool(re.search(r"refresh_token_invalidated|token_revoked|log in again|401 Unauthorized", out[-4000:] + cauda[-4000:], re.I))
    r = {"limite": limite or deslogado, "deslogado": deslogado, "texto": texto, "faltam": faltam, "minutos": round((time.time() - t0) / 60, 1), "bruto": out[-3000:], "pasta": pasta, "conta": conta["id"]}
    if deslogado:
        contas.marcar_deslogada("codex", conta)
        r["texto"] = u"CODEX DESLOGADO na conta %s (sessão do ChatGPT revogada). Refaça o login dessa conta no servidor; enquanto isso as outras contas seguem." % conta["nome"]
    elif limite:
        contas.marcar_limite("codex", conta, limites.segundos_ate_reabrir(texto[-1500:] + out[-1500:]), texto[-300:])
    elif falha_instantanea(rc, r["minutos"], faltam, so):
        n = contas.marcar_falha_instantanea("codex", conta)
        if n >= FALHAS_PARA_PARAR:
            aviso = (u"%d corridas seguidas na conta %s morreram em segundos sem gerar peça. A conta sai do rodízio por "
                     u"%d min; as outras seguem. Confira a assinatura e o login dessa conta." % (n, conta["nome"], ESPERA_FALHA_SEG // 60))
            contas.marcar_limite("codex", conta, ESPERA_FALHA_SEG, aviso)
            contas.limpar_falhas("codex", conta)
            r["limite"] = True; r["texto"] = aviso
    else:
        contas.limpar_falhas("codex", conta)
    r["ok"] = rc == 0 and not limite and not faltam
    if log:
        with io.open(log, "a", encoding="utf-8") as f:
            f.write(u"\n===== codex %s %s  conta=%s  rc=%s  ok=%s  limite=%s  faltam=%d  %.1f min\n%s\n"
                    % ("conferencia" if conferir else "geracao", os.path.basename(pasta), conta["nome"], rc, r["ok"], r["limite"], len(r["faltam"]), r["minutos"], texto[-3000:]))
    return r


FALHAS_PARA_PARAR = 3
ESPERA_FALHA_SEG = 30 * 60


def falha_instantanea(rc, minutos, faltam, so):
    """A corrida morreu em segundos, com erro, sem ter gerado uma peça sequer?

    Não pergunta o motivo. Plano vencido é uma causa; config corrompido, escopo revogado, geração de
    imagem desligada e texto de limite novo dão o mesmo laço, e em 11/11/2026 esse laço rodou 210
    vezes na mesma conta morta porque nada reconhecia o estado.

    Corrida que gerou PARTE das peças não entra: ali a conta está viva, e marcar nela é o erro que já
    custou 17 h em três tickets (o comentário no topo de `rodar`)."""
    if rc == 0 or minutos >= 1 or not faltam: return False
    return len(faltam) >= len(so) if so is not None else True


def expandir(oferta_dir, pastas):
    """Lista de pastas (com curinga) -> pacotes reais: pastas com PROMPT-CODEX.txt. 'Bonus/*' vira um pacote por bônus."""
    out = []
    for p in pastas:
        for d in sorted(glob.glob(os.path.join(oferta_dir, p))):
            if os.path.isdir(d) and os.path.exists(os.path.join(d, "PROMPT-CODEX.txt")): out.append(d)
    return out


LOTE_CODEX = int(os.environ.get("LOTE_CODEX", "40"))   # peças por chat na geração: um pacote grande vira N chats paralelos


def _tem_fora(pasta):
    for raiz, dirs, _ in os.walk(pasta):
        if "saida" in dirs: dirs.remove("saida")
        if os.path.basename(raiz) == FORA and os.listdir(raiz): return True
    return False


def lotes(pasta, so=None, tamanho=None):
    """Divide o que falta gerar num pacote em lotes de `tamanho` prompts (na ordem dos nomes). Devolve a lista de
    `so` de cada lote (nomes dos .txt sem extensão, que são prefixos únicos). [None] = pacote inteiro num chat só."""
    tamanho = tamanho or LOTE_CODEX
    faltam = [os.path.basename(f)[:-4] for f in faltando(pasta, so)]
    if len(faltam) <= tamanho:
        # com peça tirada do pacote, o chat leva a lista: [None] mandaria o Codex gerar tudo o que está em prompts/
        return [so] if so else ([faltam] if _tem_fora(pasta) else [None])
    n = (len(faltam) + tamanho - 1) // tamanho; por = (len(faltam) + n - 1) // n
    return [faltam[i:i + por] for i in range(0, len(faltam), por)]


def rodar_varios(pastas, so=None, timeout=4 * 3600, log=None, conferir=False, posto=""):
    """Roda vários pacotes AO MESMO TEMPO (um codex exec por pacote), como chats separados. Na geração, cada pacote
    com mais de LOTE_CODEX peças pendentes é dividido em lotes paralelos (mesma pasta, prompts diferentes); a
    conferência continua uma por pacote. O semáforo MAX_CODEX limita quantos chats rodam de fato ao mesmo tempo.
    `posto` (id do ticket): a oferta ocupa um dos POSTOS_CODEX postos, na ordem de chegada (a ordem da fila), e os
    lotes dela correm dentro do posto; a próxima oferta espera um posto vagar."""
    if posto:
        with semaforo.Vaga("postos-codex", POSTOS_CODEX, fifo=True, dono=posto):
            return _rodar_varios(pastas, so, timeout, log, conferir)
    return _rodar_varios(pastas, so, timeout, log, conferir)


def _rodar_varios(pastas, so, timeout, log, conferir):
    trabalhos = []   # (pasta, so do lote)
    for p in pastas:
        for lote in ([so] if conferir else lotes(p, so)):
            trabalhos.append((p, lote))
    res = {}
    def um(i, p, lote):
        res[i] = rodar(p, so=lote, timeout=timeout, log=log, conferir=conferir)
    ts = [threading.Thread(target=um, args=(i, p, lote)) for i, (p, lote) in enumerate(trabalhos)]
    for t in ts: t.start()
    for t in ts: t.join()
    if log and not conferir and len(trabalhos) > len(pastas):
        with io.open(log, "a", encoding="utf-8") as f: f.write(u"\n===== codex: %d pacote(s) em %d lote(s) paralelos (LOTE_CODEX=%d)\n" % (len(pastas), len(trabalhos), LOTE_CODEX))
    rs = [res[i] for i in range(len(trabalhos))]
    return {"ok": all(r["ok"] for r in rs), "limite": any(r["limite"] for r in rs), "deslogado": any(r.get("deslogado") for r in rs), "sem_conta": any(r.get("sem_conta") for r in rs),
            "faltam": sorted(set(os.path.basename(p) + "/" + f for p in pastas for f in faltando(p, so))),
            "texto": u"\n".join(u"[%s] %s" % (os.path.basename(r["pasta"]), r["texto"][-400:]) for r in rs),
            "minutos": max(r["minutos"] for r in rs) if rs else 0}
