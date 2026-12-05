#!/bin/bash
# Roda o recomendador de estilos para todas as concepções de um lote que já têm modelagens e ainda não têm
# recomendação, e republica cada uma no painel. Uso: bash garimpo/recomendar_lote.sh 2026-09-17 [--refazer]
cd "$(dirname "$0")/.."
export PATH=/home/agentes/.npm-global/bin:$PATH
LOTE="$1"; REFAZER="$2"
for d in "${OFERTAS_DIR:-/home/agentes/ofertas}/GARIMPO/$LOTE"/*/; do
  [ -f "$d/modelagens.json" ] || continue
  [ -f "$d/estilos_recomendados.json" ] && [ "$REFAZER" != "--refazer" ] && continue
  echo "== $d"
  python3 garimpo/recomendar_estilos.py "$d"
  python3 painel/publicar.py "$LOTE-$(basename "$d")" >/dev/null 2>&1
done
echo FIM
