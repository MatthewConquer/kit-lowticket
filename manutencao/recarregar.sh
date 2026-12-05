#!/bin/bash
# Recarrega o código novo nos três processos de vida longa.
#
#     sudo /home/agentes/agentes/manutencao/recarregar.sh
#
# Por que existe: painel, despachante e telegram importam os mesmos módulos e ficam meses no ar com a
# versão que estava em disco quando subiram. Reiniciar só o painel não basta e é pior que não
# reiniciar nada: o despachante velho continua escrevendo os mesmos caches e arquivos com o formato
# antigo, então a tela mostra o resultado do código velho e parece que o conserto não funcionou.
# Aconteceu em 29/09/2026 com o campo de redefinição da conta do Codex.
#
# Não mata agente nenhum: os agentes são processos separados, filhos do despachante mas sem vínculo
# de sinal. Ainda assim o script avisa quando há agente rodando, porque um ticket no meio de um passo
# longo é melhor terminar antes.
set -euo pipefail

SERVICOS="painel despachante telegram"

rodando=$(pgrep -fa 'agente.py' | grep -v pgrep | wc -l || true)
if [ "$rodando" -gt 0 ]; then
    echo "ATENÇÃO: $rodando agente(s) rodando agora:"
    pgrep -fa 'agente.py' | grep -v pgrep | sed 's/^/   /'
    echo
    echo "Eles não morrem com o restart, mas o despachante perde a conta deles até o próximo ciclo."
    read -r -p "Reiniciar mesmo assim? [s/N] " r < /dev/tty || r=""
    case "$r" in s|S|sim|SIM) ;; *) echo "cancelado"; exit 1 ;; esac
fi

systemctl restart $SERVICOS
sleep 4

echo "estado depois do restart:"
for s in $SERVICOS; do
    printf '   %-13s %-9s desde %s\n' "$s" "$(systemctl is-active "$s".service)" \
        "$(systemctl show "$s".service -p ActiveEnterTimestamp --value)"
done

# o cache da barra guarda o formato antigo: some para a próxima leitura já vir com o código novo
rm -f /home/agentes/agentes/logs/contas/uso-*.json
echo "   cache da barra das contas limpo"
