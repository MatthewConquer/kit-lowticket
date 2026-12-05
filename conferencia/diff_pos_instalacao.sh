#!/usr/bin/env bash
# Quais testes ficam vermelhos na máquina INSTALADA e não ficavam na máquina só com as ferramentas.
#
# Por que importa: o `provar.sh` depois da instalação deu 24 falhas, e sem a instalação dava 21.
# Três testes mudaram de cor por causa do que o instalador põe no disco (coletor/node_modules,
# chromium, openpyxl). Este script nomeia esses três em vez de deixar a diferença como número.
#
#   bash diff_pos_instalacao.sh
set -uo pipefail
COPIA=/opt/kit-prova
OUT=/root/instalacao

echo "== suíte completa na máquina instalada =="
sudo -u agentes -H bash -c "cd '$COPIA' && python3 rodar_testes.py" > "$OUT/suite-instalada.txt" 2>&1
grep -E "^(Ran |OK|FAILED)" "$OUT/suite-instalada.txt" | tail -3
grep -E "^(FAIL|ERROR):" "$OUT/suite-instalada.txt" | sed 's/ (.*//' | sort -u > "$OUT/vermelhos-instalada.txt"
printf 'vermelhos: %s\n' "$(wc -l < "$OUT/vermelhos-instalada.txt")"
echo
echo "== ferramentas desta máquina (a instalada) =="
for t in python3 node npm ffmpeg rclone yt-dlp chromium pdftotext; do
  printf '   %-10s %s\n' "$t" "$(command -v "$t" || echo AUSENTE)"
done
python3 -c "
for m in ('PIL','openpyxl'):
    try:
        __import__(m); print('   %-10s ok' % m)
    except Exception: print('   %-10s AUSENTE' % m)
"
