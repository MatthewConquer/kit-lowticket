#!/usr/bin/env bash
# O CRLF do agentes.env chega a sujar o valor que o kit usa, ou o carregar_env limpa?
# Mede em vez de deduzir: carrega a config de verdade na cópia instalada e olha os valores.
set -uo pipefail
COPIA=/opt/kit-prova
sudo -u agentes -H env AGENTES_ENV=/home/agentes/agentes.env python3 - <<PY
import sys
sys.path.insert(0, "$COPIA")
from motor import config
alvos = ["PAINEL_PORTA", "PAINEL_BIND", "OFERTAS_DIR", "SKILLS_DIR", "MAX_AGENTES", "DRIVE_PASTA"]
import os
print("== o que o processo ve no ambiente, depois do carregar_env ==")
sujo = 0
for k in alvos:
    v = os.environ.get(k)
    marca = ""
    if v is not None and (v.endswith("\r") or "\r" in v):
        marca = "   <-- AINDA TEM \\r"; sujo += 1
    print("   %-16s %r%s" % (k, v, marca))
print()
print("== valores derivados que o kit realmente usa ==")
for nome in ("OFERTAS_DIR", "SKILLS_DIR", "PAINEL_PORTA", "MAX_AGENTES"):
    v = getattr(config, nome, "(nao existe)")
    marca = "   <-- \\r" if isinstance(v, str) and "\r" in v else ""
    print("   config.%-14s %r%s" % (nome, v, marca))
print()
print("VEREDITO: %s" % ("o CRLF SUJA %d valor(es)" % sujo if sujo else
      "o carregar_env limpa o \\r: nenhum valor sai sujo"))
PY
