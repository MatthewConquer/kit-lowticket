#!/usr/bin/env bash
# Nomeia a diferença entre os vermelhos das duas máquinas Linux usadas na prova:
#   A) ubuntu-prova  = instalada pelo `instalar.sh`, nada a mais  (73 vermelhos)
#   B) Ubuntu-24.04  = só com as ferramentas que eu instalei à mão (70 vermelhos)
# Rodar na distro instalada (ubuntu-prova), passando o arquivo da outra já copiado para cá.
#
#   bash diff_duas_maquinas.sh <vermelhos-da-maquina-B>
set -uo pipefail
B="${1:?lista de vermelhos da outra máquina}"
OUT=/root/instalacao
A="$OUT/vermelhos-instalada.txt"

printf 'A) instalada pelo instalar.sh: %s vermelhos\n' "$(wc -l < "$A")"
printf 'B) só com ferramentas à mão:   %s vermelhos\n' "$(wc -l < "$B")"
echo
echo "== vermelho na INSTALADA e não na outra (o que o instalador deixa de cobrir) =="
comm -23 "$A" "$B" | tee "$OUT/so-na-instalada.txt"
printf '(%s)\n' "$(wc -l < "$OUT/so-na-instalada.txt")"
echo
echo "== vermelho na outra e não na instalada =="
comm -13 "$A" "$B"
echo
echo "== a causa de cada um dos que só a instalada tem =="
while IFS= read -r nome; do
  t="${nome#*: }"
  echo "--- $t"
  awk -v alvo="$t" '
    $0 ~ "^(FAIL|ERROR): "alvo"( |\\()" {p=1}
    p && /^[A-Za-z_.]*(Error|Exception):/ {print "      "$0; p=0}
  ' "$OUT/suite-instalada.txt" | head -2
done < "$OUT/so-na-instalada.txt"
