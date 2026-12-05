#!/usr/bin/env bash
# O molde do agentes.env tem fim de linha CRLF misturado com LF. Num Linux isso NAO e cosmetico:
# o instalador copia este arquivo para ~/agentes.env, e toda linha CRLF entrega o valor com um \r
# colado no fim (PAINEL_PORTA=8080\r, OFERTAS_DIR=/home/agentes/ofertas\r). Este script mede quanto
# do molde esta assim e quais variaveis COM VALOR saem sujas.
#
# Rodar no Linux (o leitor do Windows pode traduzir CRLF e esconder o problema):
#   bash crlf.sh <arquivo>
set -uo pipefail
F="${1:?arquivo}"
echo "arquivo: $F"
file "$F"
total=$(wc -l < "$F")
crlf=$(grep -c $'\r$' "$F" || true)
echo "linhas:        $total"
echo "linhas CRLF:   $crlf"
echo "linhas LF:     $((total - crlf))"
echo
echo "== variaveis COM VALOR cujo valor termina em \\r (valor sujo) =="
grep -nE '^[A-Z_]+=.+' "$F" | grep $'\r$' | sed -E 's/\r$/   <-- \\r/' | head -40
echo
echo "== quantas =="
printf 'com valor e CRLF: %s\n' "$(grep -cE '^[A-Z_]+=.+' <(grep $'\r$' "$F") || true)"
printf 'em branco e CRLF: %s\n' "$(grep -cE '^[A-Z_]+=\r?$' <(grep $'\r$' "$F") || true)"
echo
echo "== o que o Python leria (amostra), se alguem fizer split('=') sem strip =="
python3 - "$F" <<'PY'
import sys, re
for ln in open(sys.argv[1], 'rb').read().split(b'\n'):
    m = re.match(rb'^([A-Z_]+)=(.*)$', ln)
    if m and m.group(2).endswith(b'\r'):
        print("   %s -> %r" % (m.group(1).decode(), m.group(2).decode()))
PY
