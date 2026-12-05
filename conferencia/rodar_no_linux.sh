#!/usr/bin/env bash
# Roda a suíte do kit e a da base de comparação dentro de um Ubuntu 24.04 do WSL, e compara.
#
# Por que existe: a via do Docker Desktop não sobe nesta máquina (motor sem pipe), mas o WSL sobe.
# Um Ubuntu 24.04 do WSL é o mesmo sistema do conferencia/Dockerfile, então a prova é a mesma:
# a suíte roda no Linux de verdade, com yt-dlp/ffmpeg/rclone e caminhos POSIX.
#
# Uso (da raiz do kit, dentro do WSL):
#   bash conferencia/rodar_no_linux.sh <dir-do-kit-no-windows> <dir-da-base-no-windows>
#   bash conferencia/rodar_no_linux.sh <kit> <base> --so-copiar     só a cópia, sem medir
#
# Copia os dois repositórios para o disco nativo do Linux (a base é SÓ LEITURA: nunca é tocada no
# lugar dela), roda as duas suítes e escreve tudo em $PROVA_DIR/saida/ (padrao /root/prova).
#
# `--so-copiar` existe porque o `tudo.sh` mede depois, pelo medir.sh: sem o sinalizador a rodada
# inteira media duas vezes e levava o dobro do tempo sem dizer nada a mais.
set -uo pipefail

KIT_WIN="${1:?caminho do kit no /mnt/c}"
BASE_WIN="${2:?caminho da base no /mnt/c}"
SO_COPIAR="${3:-}"

# O diretorio de trabalho vem do ambiente. Chumbado, duas rodadas simultaneas na mesma
# distro escrevem uma em cima da outra: uma morre e a outra SOBREVIVE imprimindo numeros
# com cara de normal, que e o pior dos dois resultados. O `tudo.sh` deriva um por rodada.
WORK="${PROVA_DIR:-/root/prova}"
OUT="$WORK/saida"
rm -rf "$WORK"
mkdir -p "$OUT"

echo "### copiando os dois repositórios para o disco nativo do Linux"
# --no-perms: vem de NTFS, onde todo arquivo é 777; o que importa é o conteúdo.
cp -r "$KIT_WIN"  "$WORK/kit"  || exit 1
cp -r "$BASE_WIN" "$WORK/base" || exit 1
# A suíte não deve ver os venvs/node_modules do Windows (binários de .exe não rodam aqui).
rm -rf "$WORK/kit/.git" "$WORK/base/.git"
find "$WORK" -maxdepth 3 -name node_modules -type d -prune -exec rm -rf {} + 2>/dev/null
find "$WORK" -maxdepth 3 -name ".venv" -type d -prune -exec rm -rf {} + 2>/dev/null
find "$WORK" -name "*.sh" -exec chmod +x {} + 2>/dev/null
echo "kit:  $(find "$WORK/kit/tests"  -name 'test_*.py' | wc -l) arquivos de teste"
echo "base: $(find "$WORK/base/tests" -name 'test_*.py' | wc -l) arquivos de teste"
echo

if [ "$SO_COPIAR" = "--so-copiar" ]; then
  echo "### --so-copiar: a medição fica para quem chamou (medir.sh / comparar.sh)"
  exit 0
fi

echo "### (a) kit: bash conferencia/provar.sh"
cd "$WORK/kit"
bash conferencia/provar.sh > "$OUT/kit-provar.txt" 2>&1
echo "saida de provar.sh: $?" | tee "$OUT/kit-provar-exit.txt"
echo

echo "### kit: suíte completa (para contar e extrair os vermelhos)"
python3 rodar_testes.py > "$OUT/kit-suite.txt" 2>&1
echo "saida da suíte do kit: $?"
echo

echo "### (b) base: python3 rodar_testes.py"
cd "$WORK/base"
python3 rodar_testes.py > "$OUT/base-suite.txt" 2>&1
echo "saida da suíte da base: $?"
echo

echo "### (c) extraindo os nomes vermelhos dos dois"
grep -E "^(FAIL|ERROR):" "$OUT/kit-suite.txt"  | sed 's/ (.*//' | sort -u > "$OUT/kit-vermelhos.txt"
grep -E "^(FAIL|ERROR):" "$OUT/base-suite.txt" | sed 's/ (.*//' | sort -u > "$OUT/base-vermelhos.txt"
# comm -23: o que está só no kit (vermelho no kit e NÃO vermelho na base).
comm -23 "$OUT/kit-vermelhos.txt" "$OUT/base-vermelhos.txt" > "$OUT/so-no-kit.txt"
echo "vermelhos no kit:  $(wc -l < "$OUT/kit-vermelhos.txt")"
echo "vermelhos na base: $(wc -l < "$OUT/base-vermelhos.txt")"
echo "só no kit:         $(wc -l < "$OUT/so-no-kit.txt")"
echo
echo "### linhas finais"
echo "-- kit  --"; grep -E "^(Ran |OK|FAILED)" "$OUT/kit-suite.txt"  | tail -3
echo "-- base --"; grep -E "^(Ran |OK|FAILED)" "$OUT/base-suite.txt" | tail -3
echo
echo "### arquivos em $OUT"
ls -la "$OUT"
