# -*- coding: utf-8 -*-
"""Despachante: um agente por ticket, sem fila fixa. Sobe `agente.py --ticket <id>` para cada ticket pendente
(ou retomável) enquanto houver vaga, e derruba nada: cada agente termina sozinho e o processo morre.

    python3 despachante.py            laço (systemd: despachante.service)

Tetos (agentes.env): MAX_AGENTES (agentes ao mesmo tempo, de qualquer tipo, padrão 2), MAX_CONSTRUCOES (construções ao
mesmo tempo, padrão 2), MAX_GARIMPO (avaliações do garimpo ao mesmo tempo, padrão 2), MAX_REFAZER (tickets rbump-, que
refazem os order bumps de uma oferta pronta, ao mesmo tempo, padrão 1), MAX_TRADUZIR_BUMPS (tickets tbump-, que
traduzem para o pt-BR os bumps de uma oferta pronta em outro idioma, padrão 1), MAX_UGC (tickets do fluxo produzir-ugc ao
mesmo tempo, padrão 3, FORA do teto global e fora do teto das construções: o lip sync não chama Claude nenhum, é browser
e ffmpeg, então subir MAX_AGENTES para soltar o UGC custaria token nos outros tipos de agente), MAX_REVISAO (tickets do
fluxo revisar-criativo ao mesmo tempo, padrao 2, tambem FORA dos dois tetos: os quatro passos sao script e nao gastam token),
MEM_MINIMA_MB (só sobe agente novo com essa memória disponível, padrão 450), DISCO_MINIMO_GB (idem para o espaço livre em disco, padrão 12).
A ordem é a da fila do painel (ordem, depois prioridade, depois id): construções
(prioridade 2) e criativos (3) vão antes do garimpo (4); o garimpo só ocupa vaga que sobrou, e o rbump- (5) também.
O rbump- conta como construção, sobe um por vez (a manutenção enfileira dezenas de uma vez, e nenhum deles pode
ocupar as duas vagas das construções) e espera enquanto outro agente trabalha na mesma oferta (a mesma pasta); o tbump-
(prioridade 5, manutencao/bumps_ptbr.py) também, com o teto dele.
Um aviso no Telegram quando faltar memória por mais de 10 min ou quando um agente morrer sem concluir.
O laço roda um ciclo a cada CICLO_S (padrão 20 s), mas a espera vigia os nomes dos arquivos da fila e volta
na hora quando um ticket entra ou quando uma trava some (a vaga que abriu), em vez de dormir o ciclo inteiro.
"""
import io, json, os, subprocess, sys, time
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from motor import config, telegram

MAX_AGENTES = int(os.environ.get("MAX_AGENTES", "2"))
MAX_CONSTRUCOES = int(os.environ.get("MAX_CONSTRUCOES", "2"))
MAX_GARIMPO = int(os.environ.get("MAX_GARIMPO", "2"))
MAX_REFAZER = int(os.environ.get("MAX_REFAZER", "1"))
MAX_TRADUZIR_BUMPS = int(os.environ.get("MAX_TRADUZIR_BUMPS", "1"))
MAX_UGC = int(os.environ.get("MAX_UGC", "3"))
# Em 18/11/2026 o fluxo revisar-criativo (legendas, renderizar, validar, entrega) rodou ao vivo pela
# primeira vez: os dois primeiros tickets desse fluxo que existiram (nenhum dos 908 de fila/ tinha
# esse fluxo), 261 s e 268 s, dos quais 251 s e 258 s (96%) sao o render. Os quatro passos sao
# `tipo: "script"` e EXECUTORES["script"] nunca chama claude_cli.rodar: zero token. Mesmo assim o
# ticket caia em rodando_c, porque o ciclo classifica por exclusao (nao e garimpo, nem UGC, nem
# rbump-, nem tbump-), e disputava MAX_CONSTRUCOES e MAX_AGENTES com quem gasta token: uma revisao
# rodando seus 4 minutos de ffmpeg era uma construcao a menos subindo. Vaga propria, fora dos dois
# tetos, como o UGC ganhou no mesmo dia. O freio de CPU de verdade nao e este teto: e o semaforo
# `midia` (MAX_MIDIA, criativo_passo.py), por onde o render de cada revisao ainda passa.
MAX_REVISAO = int(os.environ.get("MAX_REVISAO", "2"))
MEM_MINIMA = int(os.environ.get("MEM_MINIMA_MB", "450"))
# Este piso nasceu de uma falta: NENHUMA linha do sistema olhava disco (`grep -rnE
# "statvfs|disk_usage|df -h"` no repo não devolvia nada), e dos avisos de telegram um era de
# memória e nenhum de disco. É o freio que o paralelismo do UGC exige: cada lip sync baixa um MP4
# (dezenas a centenas de MB) e deixa um bruto de tamanho parecido no caminho; some isso vezes
# MAX_AGENTES e compare com a folga do seu próprio disco antes de mexer no padrão.
DISCO_MINIMO_GB = int(os.environ.get("DISCO_MINIMO_GB", "12"))
CICLO = int(os.environ.get("CICLO_S", "20"))   # teto da espera entre dois ciclos
ESPIA = 0.5                                    # de quanto em quanto se olha a fila durante a espera
PREFIXO_REFAZER = "rbump-"   # o mesmo de painel/dados.REFAZER_BUMPS e de manutencao/refazer_bumps.py
PREFIXO_TRADUZIR = "tbump-"  # o mesmo de painel/dados.TRADUZIR_BUMPS e de manutencao/bumps_ptbr.py
FLUXO_UGC = "produzir-ugc"   # o mesmo que construcao/criativos.py escreve no ticket
FLUXO_REVISAO = "revisar-criativo"   # idem, em _nova_revisao
AGENTE = os.path.join(config.RAIZ, "agente.py")
vivos = {}            # id do ticket -> Popen
sem_memoria_desde = None
sem_disco_desde = None


def tickets():
    out = []
    for f in sorted(os.listdir(config.FILA_DIR)):
        if f.endswith(".json") and not f.startswith("_"):
            try: out.append(json.load(io.open(os.path.join(config.FILA_DIR, f), encoding="utf-8")))
            except Exception: pass
    return out


def eh_garimpo(t): return bool(t.get("lote"))


def eh_refazer(t): return t["id"].startswith(PREFIXO_REFAZER)


def eh_traduzir(t): return t["id"].startswith(PREFIXO_TRADUZIR)


# Pelo FLUXO, e não por prefixo de id como o rbump- e o tbump-: o ticket de UGC nasce com id de
# criativo (construcao/criativos.py escolhe entre produzir-ugc e produzir-criativos no mesmo tid),
# então um prefixo daria a vaga do UGC para todo criativo.
def eh_ugc(t): return t.get("fluxo") == FLUXO_UGC


# Pelo FLUXO tambem, e pelo mesmo motivo: o id da revisao e criat-<oferta>-NN-rK, com prefixo de
# criativo, igual ao de produzir-criativos, que chama Claude no passo da timeline e na copy.
def eh_revisao(t): return t.get("fluxo") == FLUXO_REVISAO


def travado_por_outro(t):
    lock = os.path.join(config.FILA_DIR, t["id"] + ".json.lock")
    if not os.path.exists(lock): return False
    try:
        dono, pid = io.open(lock).read().split()
        os.kill(int(pid), 0); return True        # processo vivo
    except Exception:
        return False                             # trava velha: o agente novo a reclama


def mem_disponivel_mb():
    try:
        for l in io.open("/proc/meminfo"):
            if l.startswith("MemAvailable:"): return int(l.split()[1]) // 1024
    except Exception:
        pass
    return 99999


def limpar_mortos():
    for id_, p in list(vivos.items()):
        if p.poll() is not None:
            del vivos[id_]
            try: t = json.load(io.open(os.path.join(config.FILA_DIR, id_ + ".json"), encoding="utf-8"))
            except Exception: t = {}
            if t.get("estado") in ("em_andamento",) and p.returncode not in (0,):
                telegram.avisar(u"%s: agente morreu sem concluir (código %s); vai ser retomado" % (id_, p.returncode))


def subir(t):
    log = io.open(os.path.join(config.LOGS_DIR, "ag-" + t["id"] + ".out"), "a", encoding="utf-8")
    p = subprocess.Popen([sys.executable, AGENTE, "--ticket", t["id"], "--nome", "ag-" + t["id"][:24]], stdout=log, stderr=subprocess.STDOUT, cwd=config.RAIZ)
    vivos[t["id"]] = p
    print(u"%s subiu agente para %s (pid %d)" % (time.strftime("%H:%M:%S"), t["id"], p.pid))


def ciclo():
    global sem_memoria_desde, sem_disco_desde
    limpar_mortos()
    ts = tickets()
    # conta o que está rodando de verdade (trava com pid vivo), inclusive agentes que sobreviveram a um reinício do despachante
    ativos = [t for t in ts if t["id"] in vivos or travado_por_outro(t)]
    rodando_g = sum(1 for t in ativos if eh_garimpo(t)); rodando_u = sum(1 for t in ativos if eh_ugc(t))
    rodando_v = sum(1 for t in ativos if eh_revisao(t))
    rodando_c = len(ativos) - rodando_g - rodando_u - rodando_v      # UGC e revisao nao ocupam vaga de construcao
    rodando_r = sum(1 for t in ativos if eh_refazer(t)); rodando_t = sum(1 for t in ativos if eh_traduzir(t))
    ocupadas = set(t.get("oferta") for t in ativos if t.get("oferta"))       # pastas com agente trabalhando
    candidatos = [t for t in ts if t.get("estado") in ("pendente", "em_andamento") and t["id"] not in vivos and not travado_por_outro(t)]
    candidatos.sort(key=lambda t: (t.get("ordem", 1e9), t.get("prioridade", 5), t["id"]))   # "ordem" vem do painel (Fila)
    cheio = False          # teto global batido: daí nenhum ticket NÃO-UGC pula a fila do painel
    for t in candidatos:
        u, v = eh_ugc(t), eh_revisao(t)
        if not (u or v):
            # era `break` seco. Virou `continue` com bandeira porque o UGC não conta no teto
            # global: com o `break`, um ticket de UGC atrás de duas construções esperava por uma
            # vaga que não é dele. Para o resto a regra é a mesma de antes, a fila anda na ordem
            # do painel e ninguém pula.
            if cheio or rodando_c + rodando_g >= MAX_AGENTES: cheio = True; continue
        g = eh_garimpo(t)
        if u and rodando_u >= MAX_UGC: continue
        if v and rodando_v >= MAX_REVISAO: continue
        if not (u or v) and ((g and rodando_g >= MAX_GARIMPO) or (not g and rodando_c >= MAX_CONSTRUCOES)): continue
        if eh_refazer(t) and (rodando_r >= MAX_REFAZER or t.get("oferta") in ocupadas): continue
        if eh_traduzir(t) and (rodando_t >= MAX_TRADUZIR_BUMPS or t.get("oferta") in ocupadas): continue
        if config.livre_gb() < DISCO_MINIMO_GB:
            # espelha o aviso de memória, inclusive a carência de 10 min (pico de meio minuto no
            # meio de um render não é assunto de telegram) e a repetição de hora em hora.
            if sem_disco_desde is None: sem_disco_desde = time.time()
            elif time.time() - sem_disco_desde > 600:
                telegram.avisar(u"Servidor sem espaço em disco para subir mais agentes (%.0f GB livres, mínimo %d GB). Hora de limpar ou crescer o disco." % (config.livre_gb(), DISCO_MINIMO_GB)); sem_disco_desde = time.time() + 3600
            break
        sem_disco_desde = None
        if mem_disponivel_mb() < MEM_MINIMA:
            if sem_memoria_desde is None: sem_memoria_desde = time.time()
            elif time.time() - sem_memoria_desde > 600:
                telegram.avisar(u"Servidor sem memória para subir mais agentes (%d MB livres). Hora de pensar no upgrade da VPS." % mem_disponivel_mb()); sem_memoria_desde = time.time() + 3600
            break
        sem_memoria_desde = None
        subir(t)
        if t.get("oferta"): ocupadas.add(t["oferta"])
        if eh_refazer(t): rodando_r += 1
        if eh_traduzir(t): rodando_t += 1
        if u: rodando_u += 1
        elif v: rodando_v += 1
        elif g: rodando_g += 1
        else: rodando_c += 1
        time.sleep(3)


def retrato_da_fila():
    """Os nomes dos arquivos da fila, em ordem. É o que a espera vigia.

    Os NOMES, e não a hora da pasta, porque as duas coisas que interessam são nomes que aparecem e
    somem: o <id>.json de um ticket novo (o clique do operador) e o <id>.json.lock de um agente que
    terminou (a vaga que abriu). Reescrever um ticket no lugar não mexe aqui, que é o certo: o
    despachante não tem o que fazer com um passo que avançou."""
    try: return tuple(sorted(os.listdir(config.FILA_DIR)))
    except OSError: return ()


def esperar(segundos, antes):
    """Dorme até `segundos`, e volta antes disso se a fila mudar.

    Era `time.sleep(20)` seco, e entre o clique no painel e o agente subir havia de 0 a 20 segundos
    de nada só por causa disto. Medido em 09/11/2026, com 804 arquivos na fila: o retrato custa
    1,0 ms, então olhar duas vezes por segundo é 0,2% de um núcleo. O ciclo que ele evita adiantar
    custa 217 ms, porque lê os 804 JSON."""
    fim = time.time() + segundos
    while True:
        falta = fim - time.time()
        if falta <= 0: return
        time.sleep(min(ESPIA, falta))
        if retrato_da_fila() != antes: return


def volta():
    """Uma volta do laço: um ciclo, e a espera até o próximo.

    O retrato é tirado DEPOIS do ciclo: as travas que os agentes recém-subidos criam já entram nele,
    e não acordam a espera à toa."""
    try: ciclo()
    except Exception as ex: print(u"erro no ciclo:", ex)
    esperar(CICLO, retrato_da_fila())


def main():
    print(u"despachante: teto %d agentes (construções até %d, garimpo até %d, refazer bumps até %d), UGC até %d e revisões até %d fora do teto; "
          u"memória mínima %d MB, disco mínimo %d GB; ciclo de %d s, e acorda na hora quando a fila muda"
          % (MAX_AGENTES, MAX_CONSTRUCOES, MAX_GARIMPO, MAX_REFAZER, MAX_UGC, MAX_REVISAO, MEM_MINIMA, DISCO_MINIMO_GB, CICLO))
    while True:
        volta()


if __name__ == "__main__":
    main()
