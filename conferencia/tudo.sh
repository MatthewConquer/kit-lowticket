#!/usr/bin/env bash
# A rodada inteira: copia os dois repositórios, mede as duas suítes e compara.
#
# O kit está sendo editado por outras frentes enquanto isto roda, então a rodada registra a hora do
# instantâneo e a soma de verificação dos dois `tests/`: número medido sem instantâneo não se repete.
#
#   bash conferencia/tudo.sh <kit-no-/mnt/c> <base-no-/mnt/c>
set -uo pipefail
KIT_WIN="${1:?caminho do kit}"
BASE_WIN="${2:?caminho da base}"
AQUI="$(cd "$(dirname "$0")" && pwd)"

# UMA rodada, UM diretorio de trabalho. Antes era `/root/prova` chumbado em seis scripts, e
# duas rodadas simultaneas na mesma distro se sobrescreviam -- uma morria e a outra seguia
# imprimindo numeros que pareciam normais. Quem quiser o diretorio antigo passa PROVA_DIR.
export PROVA_DIR="${PROVA_DIR:-/root/prova-$$}"
echo "diretorio de trabalho: $PROVA_DIR"

echo "###################### instantâneo ######################"
date "+copiado em %Y-%m-%d %H:%M:%S %Z"
bash "$AQUI/rodar_no_linux.sh" "$KIT_WIN" "$BASE_WIN" --so-copiar > /tmp/copia.log 2>&1
echo "copia: saiu com $?"
grep -E "^(kit|base):" /tmp/copia.log
for lado in kit base; do
  printf '%s/tests: %s arquivos, soma %s\n' "$lado" \
    "$(find $PROVA_DIR/$lado/tests -name 'test_*.py' | wc -l)" \
    "$(find $PROVA_DIR/$lado/tests -name 'test_*.py' -exec cat {} + | md5sum | cut -c1-12)"
done
echo

bash "$AQUI/medir.sh"
echo
bash "$AQUI/comparar.sh" "$PROVA_DIR/saida"
