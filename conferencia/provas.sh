#!/usr/bin/env bash
# As provas que vão no relatório, com o comando que gerou cada uma.
set -uo pipefail
OUT="${1:-${PROVA_DIR:-/root/prova}/saida}"

echo "########## (a) resumo do provar.sh ##########"
sed -n '/=== resumo ===/,$p' "$OUT/kit-provar.txt"
echo
echo "########## (a) ultimas 25 linhas da suite do kit ##########"
tail -25 "$OUT/kit-suite.txt"
echo
echo "########## (b) linha final da base ##########"
grep -E "^(Ran |OK|FAILED)" "$OUT/base-suite.txt" | tail -2
echo
echo "########## (c) conferencia da extracao ##########"
echo "a conta tem de fechar com o resumo do unittest (failures+errors = linhas de vermelho):"
for lado in kit base; do
  printf '%-5s resumo: %s\n' "$lado" "$(grep -E '^FAILED' "$OUT/$lado-suite.txt" | tail -1)"
  printf '%-5s FAIL: %s  ERROR: %s  total: %s  linhas em %s-vermelhos.txt: %s\n' "$lado" \
    "$(grep -cE '^FAIL:'  "$OUT/$lado-suite.txt")" \
    "$(grep -cE '^ERROR:' "$OUT/$lado-suite.txt")" \
    "$(grep -cE '^(FAIL|ERROR):' "$OUT/$lado-suite.txt")" \
    "$lado" "$(wc -l < "$OUT/$lado-vermelhos.txt")"
done
echo
echo "########## (c) o comando da comparacao e a saida dele ##########"
echo '$ comm -23 kit-vermelhos.txt base-vermelhos.txt   # o que e vermelho no kit e NAO na base'
comm -23 "$OUT/kit-vermelhos.txt" "$OUT/base-vermelhos.txt" | tee /tmp/sonokit.out
printf '(%s linha(s))\n' "$(wc -l < /tmp/sonokit.out)"
echo
echo '$ comm -13 kit-vermelhos.txt base-vermelhos.txt   # o inverso: vermelho na base e nao no kit'
comm -13 "$OUT/kit-vermelhos.txt" "$OUT/base-vermelhos.txt"
echo
echo "########## de onde vem o vermelho que os DOIS tem ##########"
grep -hoE "falta [^']*|No such file or directory: '[^']+'|No module named '[^']+'|Cannot find module '[^']+'" \
  "$OUT/kit-suite.txt" | sed -E "s|/root/skills/([^/']+).*|skill \1 (ausente)|" | sort | uniq -c | sort -rn | head -12
