#!/usr/bin/env bash
# Por que test_app_upsell e test_motor_json ficam vermelhos no kit e não na base.
set -uo pipefail
OUT="${1:-${PROVA_DIR:-/root/prova}/saida}"

for lado in kit base; do
  echo "================= $lado ================="
  S="$OUT/$lado-suite.txt"
  echo "-- linha final --"
  grep -E "^(Ran |OK|FAILED)" "$S" | tail -3
  echo "-- quantos vermelhos citam app_upsell / motor_json --"
  printf 'app_upsell: %s\n' "$(grep -cE '^(FAIL|ERROR):.*app_upsell' "$S")"
  printf 'motor_json: %s\n' "$(grep -cE '^(FAIL|ERROR):.*motor_json' "$S")"
  echo "-- modulos que nem importaram --"
  grep -E "Failed to import test module" "$S" | sed 's/^/   /' | head
  echo "-- esses dois modulos rodaram? (conta de testes coletados por nome) --"
  printf 'ocorrencias de app_upsell na saida: %s\n' "$(grep -c 'app_upsell' "$S")"
  printf 'ocorrencias de motor_json na saida: %s\n' "$(grep -c 'motor_json' "$S")"
  echo
done

echo "================= os guardas de skip ================="
for lado in kit base; do
  echo "-- $lado: tests/test_app_upsell.py (inicio) --"
  sed -n '40,70p' "${PROVA_DIR:-/root/prova}/$lado/tests/test_app_upsell.py"
  echo
done
