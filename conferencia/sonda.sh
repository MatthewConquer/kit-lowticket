#!/usr/bin/env bash
# Sonda de diagnóstico: o que está rodando agora na distro de prova.
echo "== hora =="; date
echo "== processos de pacote =="
ps -eo pid,etime,cmd | grep -E "apt-get|dpkg|snap|npm|node" | grep -v grep
echo "== o instalador ainda vive? =="
ps -eo pid,etime,cmd | grep -E "instalar\.sh" | grep -v grep
echo "== travas do apt =="
fuser -v /var/lib/dpkg/lock-frontend 2>&1 | head -5
echo "== snapd =="
systemctl is-active snapd 2>&1
echo "== chromium disponivel? =="
command -v chromium chromium-browser google-chrome 2>&1
