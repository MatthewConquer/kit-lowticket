#!/usr/bin/env bash
# Prova o `instalar.sh` de verdade: roda o instalador numa máquina que nunca o viu, roda de novo
# para medir a idempotência, e confere item por item o que ele promete entregar.
#
# Rodar DENTRO de uma distro WSL virgem (ubuntu-prova), como root:
#   bash provar_instalacao.sh <kit-no-/mnt/c>
#
# A cópia do kit vai para /opt/kit-prova: descartável, e legível pelo usuário `agentes`, que é quem
# o instalador usa para quase tudo (`sudo -u agentes`). Em /root o `agentes` não atravessaria.
# A base de comparação NÃO entra aqui: este portão é só do kit.
set -uo pipefail
KIT_WIN="${1:?caminho do kit no /mnt/c}"

COPIA=/opt/kit-prova
OUT=/root/instalacao
mkdir -p "$OUT"

echo "########## 0. a máquina antes do instalador ##########"
echo "distro:  $(. /etc/os-release && echo "$PRETTY_NAME")"
echo "pid 1:   $(ps -p 1 -o comm=)"
echo "systemd: $(systemctl is-system-running 2>&1)"
echo "usuário de serviço 'agentes' existe? $(id agentes >/dev/null 2>&1 && echo SIM || echo NAO)"
echo "o que já está instalado (tem de estar quase tudo ausente):"
for t in python3 node npm ffmpeg rclone git curl chromium pdftotext; do
  printf '   %-10s %s\n' "$t" "$(command -v "$t" || echo AUSENTE)"
done
printf '   %-10s %s\n' PIL "$(python3 -c 'import PIL; print(PIL.__version__)' 2>/dev/null || echo AUSENTE)"
echo "unidades do kit já em /etc/systemd/system? $(ls /etc/systemd/system/{despachante,painel,telegram,garimpo,limpeza}* 2>/dev/null | wc -l)"
echo

echo "########## 1. cópia descartável do kit em $COPIA ##########"
rm -rf "$COPIA"
cp -r "$KIT_WIN" "$COPIA" || exit 1
rm -rf "$COPIA/.git"
# node_modules do Windows traria binário .exe: o instalador tem de fazer o npm install de verdade.
find "$COPIA" -name node_modules -type d -prune -exec rm -rf {} + 2>/dev/null
echo "copiado: $(find "$COPIA" -type f | wc -l) arquivos"
echo "coletor/node_modules presente? $([ -d "$COPIA/coletor/node_modules" ] && echo SIM || echo NAO)"
echo

echo "########## 2. PRIMEIRA rodada: sudo bash instalar.sh ##########"
cd "$COPIA"
sudo bash instalar.sh > "$OUT/rodada-1.txt" 2>&1
echo "instalar.sh (1a rodada) saiu com: $?" | tee "$OUT/rodada-1-exit.txt"
cat "$OUT/rodada-1.txt"
echo
