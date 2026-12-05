#!/usr/bin/env bash
# O kit PRISTINO (como vai no pacote, sem instalar nada) continua passando no conferente depois dos
# scripts que a conferência acrescentou? É a pergunta que fecha o portão: não vale provar a
# instalação e deixar o pacote reprovando.
#
#   bash pristino.sh <kit-no-/mnt/c>
set -uo pipefail
KIT_WIN="${1:?caminho do kit}"
P=/root/pristino
rm -rf "$P"
cp -r "$KIT_WIN" "$P"
rm -rf "$P/.git"
find "$P" -name node_modules -type d -prune -exec rm -rf {} + 2>/dev/null
cd "$P"
echo "== check_kit.py no kit pristino =="
python3 check_kit.py
echo "check_kit exit=$?"
echo
echo "== sintaxe de todo .sh =="
erro=0
while IFS= read -r f; do
  bash -n "$f" || { echo "FALHA $f"; erro=1; }
done < <(find . -name "*.sh" | sort)
echo "sintaxe: $([ $erro -eq 0 ] && echo ok || echo FALHA)"
