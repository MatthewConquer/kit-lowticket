# -*- coding: utf-8 -*-
"""Configuração do agente: lê agentes.env (nunca vai para o git) e define as pastas.

Variáveis (agentes.env, ou ambiente):
    TELEGRAM_BOT_TOKEN, TELEGRAM_CHAT_ID   avisos e respostas do humano
    DRIVE_PASTA                            pasta no Google Drive (remoto rclone "drive:")
    OFERTAS_DIR                            raiz das pastas de oferta (padrão /home/agentes/ofertas)
    SKILLS_DIR                             pasta das skills (padrão ~/.claude/skills, de onde a CLI le)
    VAULT_DIR                              clone do entregaveis-vault (padrão ~/.claude/skills/entregaveis-vault)
    FILA_DIR                               fila de tickets (padrão <repo>/fila)
    MODELO_CLAUDE                          modelo do claude -p (padrão: o da conta)
    MODELO_CODEX, RACIOCINIO_CODEX         modelo e raciocínio do codex exec (padrão gpt-6-astra, xhigh)
"""
import io, os, sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
HOME = os.path.expanduser("~")


def carregar_env():
    """Lê o agentes.env (AGENTES_ENV, ou ao lado do repositório, ou no home) sem sobrescrever o ambiente."""
    cands = [os.environ.get("AGENTES_ENV"), os.path.join(RAIZ, "agentes.env"), os.path.join(HOME, "agentes.env")]
    for p in cands:
        if p and os.path.exists(p):
            for l in io.open(p, encoding="utf-8"):
                l = l.strip()
                if not l or l.startswith("#") or "=" not in l: continue
                k, v = l.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))
            return p
    return None


ENV_USADO = carregar_env()
OFERTAS_DIR = os.environ.get("OFERTAS_DIR") or os.path.join(HOME, "ofertas")
# O PADRAO E `~/.claude/skills`, e nao `~/skills`, porque e la que a CLI do Claude procura
# skill e e para la que o `instalar.sh` (secao 7b) liga as skills do kit. Com os dois
# apontando para lugares diferentes o motor achava a skill pela CLI e NAO achava o script
# dela: `RODAR_CODEX`, abaixo, apontava para um arquivo que nao existia, e TODO passo de
# imagem morria com "can't open file", duas fases depois do passo que o operador estava
# olhando. `VAULT_DIR` ja usava esta mesma raiz, o que mostra qual dos dois estava errado.
SKILLS_DIR = os.environ.get("SKILLS_DIR") or os.path.join(HOME, ".claude", "skills")
VAULT_DIR = os.environ.get("VAULT_DIR") or os.path.join(HOME, ".claude", "skills", "entregaveis-vault")
FILA_DIR = os.environ.get("FILA_DIR") or os.path.join(RAIZ, "fila")
FLUXOS_DIR = os.path.join(RAIZ, "fluxos")
# Fluxo que mudou de nome: ticket gravado antes continua achando o arquivo (motor e painel).
ALIAS_FLUXO = {"construir-latam": "construir-idioma"}
LOGS_DIR = os.environ.get("LOGS_DIR") or os.path.join(RAIZ, "logs")
# Trava: a suíte roda na mesma máquina da produção e o carregar_env acima lê o agentes.env no
# import, então deixar o token fora do ambiente do shell não protege nada. Sem isto, qualquer
# teste que chegue em telegram.avisar, direto ou por uma ação do painel, manda a mensagem de
# verdade para o celular do dono: aconteceu em 10/11/2026, com "Oferta X" e "constr-x" caindo no
# chat e empurrando para cima a pergunta que um ticket esperava. O unittest só está carregado em
# processo de teste; nenhum serviço daqui o importa. Guardado por
# tests/test_sem_telegram_na_suite.py, que roda nas duas formas (discover e pacote).
SOB_TESTE = "unittest" in sys.modules
TELEGRAM_TOKEN = "" if SOB_TESTE else os.environ.get("TELEGRAM_BOT_TOKEN", "")
TELEGRAM_CHAT = "" if SOB_TESTE else os.environ.get("TELEGRAM_CHAT_ID", "")
DRIVE_PASTA = os.environ.get("DRIVE_PASTA", "")
MODELO_CLAUDE = os.environ.get("MODELO_CLAUDE", "")
# 06/11/2026: a OpenAI parou de aceitar gpt-5.6-sol no Codex com conta ChatGPT ("model_not_found",
# 400) entre 14h01 e 17h43, e todo passo de Codex quebrou de uma vez. O padrão do CLI virou gpt-6-astra
MODELO_CODEX = os.environ.get("MODELO_CODEX", "gpt-6-astra")
RACIOCINIO_CODEX = os.environ.get("RACIOCINIO_CODEX", "xhigh")   # Extra Alto; conferido no modelo novo em 06/11/2026
RODAR_CODEX = os.path.join(SKILLS_DIR, "pacote-codex", "scripts", "rodar_codex.py")
for d in (FILA_DIR, LOGS_DIR, OFERTAS_DIR):
    os.makedirs(d, exist_ok=True)

DESCONHECIDO_GB = 1e6     # "nao sei": grande de proposito, para nunca ser o motivo de o sistema parar


def livre_gb(caminho=None):
    u"""Espaco livre em GB no ponto de montagem de `caminho` (padrao: a raiz do repo).

    Nasceu de uma falta: `grep -rnE "statvfs|disk_usage|shutil.disk"` no repo inteiro nao
    devolvia NADA. Os avisos de telegram cobriam memoria e nao cobriam disco, e disco era o
    recurso mais apertado: a maior parte do que uma oferta no ar ocupa e PNG de pagina de
    entregavel, uns poucos MB por pagina e centenas de MB por oferta, enquanto a memoria por
    agente e sempre a mesma. Multiplique o peso da oferta pelo numero delas que voce vai manter
    no ar e e o disco, nao a memoria, que chega ao fim primeiro.

    Nunca levanta. Quem chama e o ciclo do despachante e a limpeza diaria: se esta funcao
    estourar, o ciclo morre e a fila inteira para, o que e muito pior do que nao saber o
    espaco. Caminho ilegivel devolve DESCONHECIDO_GB, que significa "nao sei" e deixa o
    sistema seguir. Caminho que ainda nao nasceu (pasta de oferta que vai ser criada agora)
    sobe para o primeiro pai que existe, porque o disco dele e o mesmo.
    """
    p = os.path.abspath(caminho or RAIZ)
    for _ in range(64):                      # teto: caminho simbolico doente nao vira laco infinito
        try:
            s = os.statvfs(p)
            return (s.f_bavail * s.f_frsize) / 1e9
        except OSError:
            pai = os.path.dirname(p)
            if not pai or pai == p:
                return DESCONHECIDO_GB
            p = pai
    return DESCONHECIDO_GB
