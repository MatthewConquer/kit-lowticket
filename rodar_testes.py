# -*- coding: utf-8 -*-
u"""Roda a suíte com um /tmp próprio, e apaga esse /tmp no fim.

    python3 rodar_testes.py                      a suíte inteira
    python3 rodar_testes.py tests.test_garimpo_cota      um módulo só

Por que existe: uma suíte rodada todo dia enche o /tmp do servidor de diretórios `tmp*`, milhões
deles, e a soma passa da casa das dezenas de GB. Todos de `tempfile.mkdtemp()` dos testes sem
remoção: cada arquivo de teste que cria o diretório no nível do módulo (onde não existe tearDown
que o apague) deixa um por rodada, e os picos batem com os dias de onda de agentes.

O preço disso não é o disco por si: é que o cache de clipes do render se DESLIGA abaixo de
CACHE_MIN_LIVRE_GB para não entupir o disco. Quando o /tmp come o espaço e cruza esse piso, todo
render passa a recodificar todos os blocos de novo, e os testes de `test_render_cache` e
`test_transicoes` ficam vermelhos medindo o cache desligado, não um defeito do cache.

Consertar os arquivos de teste um a um conserta o que cada um esqueceu. Trocar o TMPDIR da rodada
conserta todos de uma vez, inclusive os que ainda vão ser escritos: o `tempfile` do Python obedece
ao TMPDIR, então tudo que a suíte criar nasce dentro de um diretório só, que vai embora no fim mesmo
quando a suíte falha ou é interrompida.
"""
from __future__ import print_function, unicode_literals
import os
import shutil
import subprocess
import sys
import tempfile

RAIZ = os.path.dirname(os.path.abspath(__file__))
COMANDO = [sys.executable or "python3", "-W", "error::ResourceWarning", "-m", "unittest"]
# As três primeiras: TMPDIR é a do POSIX e a que o tempfile do Python lê primeiro; TEMP e TMP
# entram porque ferramenta de terceiro (e o ffmpeg em alguns builds) olha para uma delas e não
# para as outras.
#
# PREVIEWS_LEG entrou depois: `construcao/criativos.py` gravava as prévias de legenda em
# `painel/dados/legendas/`, que é pasta de ESTADO, e com isso a suite sujava o próprio pacote --
# `check_kit.py --publicar` passava a reprovar numa árvore limpa, só porque alguém tinha rodado
# os testes. Apontada para o temporário da rodada, a prévia nasce e morre com ele.
VARIAVEIS = ("TMPDIR", "TEMP", "TMP", "PREVIEWS_LEG")

# SKILLS_DIR nao entra em VARIAVEIS porque nao aponta para o temporario: ele aponta para as
# skills DO KIT. Sem isto a suite media a skill INSTALADA na maquina de quem roda -- e numa
# maquina com skill de mesmo nome o resultado muda sem uma linha de codigo mudar (medido:
# 377 vermelhos com a do sistema contra 165 com a do kit). Teste do kit mede o que o kit traz.
_SKILLS_DO_KIT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "skills")


def ambiente(tmp, base=None):
    u"""O ambiente da rodada: o de agora com as variáveis de temporário apontando para `tmp`."""
    env = dict(base if base is not None else os.environ)
    for v in VARIAVEIS:
        env[v] = tmp
    if os.path.isdir(_SKILLS_DO_KIT):
        env["SKILLS_DIR"] = _SKILLS_DO_KIT
    return env


def rodar(argv=None, base_tmp=None, executar=None):
    u"""Cria o temporário, roda a suíte dentro dele, apaga, devolve o código de saída.

    `executar` existe para o teste: recebe (comando, env, cwd) e devolve o código. O padrão é o
    subprocess de verdade.
    """
    argv = list(argv or [])
    tmp = tempfile.mkdtemp(prefix="suite-", dir=base_tmp or None)
    try:
        cmd = COMANDO + (argv if argv else ["discover", "-s", "tests"])
        corre = executar or (lambda c, env, cwd: subprocess.call(c, env=env, cwd=cwd))
        return corre(cmd, ambiente(tmp), RAIZ)
    finally:
        # Nunca falha a rodada por causa da limpeza: o código de saída que importa é o dos testes.
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    sys.exit(rodar(sys.argv[1:]))
