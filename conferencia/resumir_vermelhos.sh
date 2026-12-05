#!/usr/bin/env bash
# Resume por que os testes ficaram vermelhos num arquivo de saída da suíte.
#   bash conferencia/resumir_vermelhos.sh /root/prova/saida/kit-suite.txt
set -uo pipefail
ARQ="${1:?arquivo de saida da suite}"

echo "=== linha final ==="
grep -E "^(Ran |OK|FAILED)" "$ARQ" | tail -3
echo
echo "=== contagem FAIL/ERROR por tipo ==="
grep -cE "^FAIL:"  "$ARQ" | sed 's/^/FAIL:  /'
grep -cE "^ERROR:" "$ARQ" | sed 's/^/ERROR: /'
echo
echo "=== causas (última linha da traceback de cada bloco) ==="
awk '/^(FAIL|ERROR): /{bloco=1} /^(Error|.*Error:|.*Exception:|AssertionError)/{if(bloco){print; bloco=0}}' "$ARQ" \
  | sed -E 's/0x[0-9a-f]+/0xHEX/g; s/\/tmp\/[A-Za-z0-9_.-]+/\/tmp\/X/g; s/[0-9]+/N/g' \
  | sort | uniq -c | sort -rn | head -40
echo
echo "=== ferramentas citadas como ausentes ==="
grep -ohE "falta a ferramenta [a-z0-9_-]+|No such file or directory: '[^']+'|command not found: [a-z0-9_-]+" "$ARQ" \
  | sort | uniq -c | sort -rn | head -30
echo
echo "=== módulos python ausentes ==="
grep -ohE "No module named '[^']+'" "$ARQ" | sort | uniq -c | sort -rn | head -30
