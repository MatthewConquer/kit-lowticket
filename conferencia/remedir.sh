#!/usr/bin/env bash
# Mede e compara de novo sobre a cópia que já está em /root/prova (sem copiar os repositórios outra
# vez), depois de sincronizar o conferencia/ do Windows para dentro da cópia.
#
#   bash conferencia/remedir.sh <conferencia-no-/mnt/c>
set -uo pipefail
CONF_WIN="${1:?caminho do conferencia/ no /mnt/c}"

# Qualquer suíte que tenha sobrado de uma rodada interrompida.
pkill -f "unittest" 2>/dev/null
pkill -f "rodar_testes.py" 2>/dev/null
sleep 2

cp -f "$CONF_WIN"/*.sh "$CONF_WIN"/Dockerfile /root/prova/kit/conferencia/
chmod +x /root/prova/kit/conferencia/*.sh
echo "conferencia/ sincronizado:"
ls -la --time-style=+%H:%M:%S /root/prova/kit/conferencia/
echo
echo "instantaneo dos repositorios (nao recopiado):"
for lado in kit base; do
  printf '%s/tests: %s arquivos, soma %s\n' "$lado" \
    "$(find /root/prova/$lado/tests -name 'test_*.py' | wc -l)" \
    "$(find /root/prova/$lado/tests -name 'test_*.py' -exec cat {} + | md5sum | cut -c1-12)"
done
stat -c 'kit/tests/test_app_upsell.py: %y (%s bytes)' /root/prova/kit/tests/test_app_upsell.py
echo

bash /root/prova/kit/conferencia/medir.sh
echo
bash /root/prova/kit/conferencia/comparar.sh /root/prova/saida
