#!/usr/bin/env bash
# Segunda metade da prova do instalador: idempotência, conferência do que ele entrega, e o
# conferente do kit rodado DEPOIS da instalação (para ver se a instalação suja algo).
#
#   bash provar_instalacao2.sh <conferencia-no-/mnt/c>
set -uo pipefail
CONF="${1:?caminho do conferencia/ no /mnt/c}"
COPIA=/opt/kit-prova
H=/home/agentes
OUT=/root/instalacao

echo "########## retrato do estado DEPOIS da 1a rodada ##########"
# Serve de linha de base para provar que a 2a rodada não mexeu em nada.
retrato() {
  {
    echo "--- pastas de estado (conteúdo) ---"
    for d in logs logs/contas fila painel/dados garimpo/estado; do
      printf '%s: ' "$d"; ls -A "$COPIA/$d" 2>/dev/null | tr '\n' ' '; echo
    done
    echo "--- agentes.env (soma e modo) ---"
    md5sum "$H/agentes.env" 2>/dev/null; stat -c '%a %U:%G' "$H/agentes.env" 2>/dev/null
    echo "--- _contas.json (soma) ---"
    md5sum "$COPIA/painel/dados/_contas.json" 2>/dev/null
    echo "--- unidades em /etc/systemd/system (soma) ---"
    md5sum /etc/systemd/system/{despachante,painel,telegram,garimpo,limpeza}*.{service,timer} 2>/dev/null | sort
    echo "--- .bashrc do agentes (linhas de PATH) ---"
    grep -c 'npm-global/bin' "$H/.bashrc" 2>/dev/null
    echo "--- gitconfig ---"
    md5sum "$H/.gitconfig" 2>/dev/null
    echo "--- link do kit ---"
    readlink "$H/agentes" 2>/dev/null
    echo "--- contagem de pacotes do coletor ---"
    ls "$COPIA/coletor/node_modules" 2>/dev/null | wc -l
  } 2>&1
}
retrato > "$OUT/antes.txt"
cat "$OUT/antes.txt"
echo

echo "########## 2. SEGUNDA rodada, sem limpar nada ##########"
cd "$COPIA"
sudo bash instalar.sh > "$OUT/rodada-2.txt" 2>&1
echo "instalar.sh (2a rodada) saiu com: $?"
cat "$OUT/rodada-2.txt"
echo

retrato > "$OUT/depois.txt"

echo "########## o que mudou entre as duas rodadas ##########"
echo "--- diff do ESTADO do sistema (vazio = idempotente) ---"
if diff -u "$OUT/antes.txt" "$OUT/depois.txt" > "$OUT/diff-estado.txt"; then
  echo "   VAZIO: a 2a rodada não alterou nada do estado retratado"
else
  cat "$OUT/diff-estado.txt"
fi
echo
echo "--- diff da SAÍDA do script (deve trocar 'criado/instalado' por 'ja existe, pulei') ---"
diff -u "$OUT/rodada-1.txt" "$OUT/rodada-2.txt" > "$OUT/diff-saida.txt" || true
sed -n '1,80p' "$OUT/diff-saida.txt"
echo
echo "--- contagem: quantas linhas de cada tipo em cada rodada ---"
for r in 1 2; do
  printf 'rodada %s: criada/criado=%s  instalada/ok=%s  "ja existe, pulei"=%s  FALHOU=%s\n' "$r" \
    "$(grep -cE 'criada:|criado do molde:|link criado:' "$OUT/rodada-$r.txt")" \
    "$(grep -cE '^   ok:|instalada:' "$OUT/rodada-$r.txt")" \
    "$(grep -cE 'ja existe, pulei|ja esta no lugar|ja apontado|ja instalada, pulei|ja configurada|ja instalado, pulei|PATH ja no' "$OUT/rodada-$r.txt")" \
    "$(grep -cE 'FALHOU' "$OUT/rodada-$r.txt")"
done
echo

bash "$CONF/conferir_instalacao.sh"
echo

echo "########## 5. o conferente do kit DEPOIS da instalação ##########"
cd "$COPIA"
echo "--- python3 check_kit.py ---"
sudo -u agentes -H bash -c "cd '$COPIA' && python3 check_kit.py" > "$OUT/check_kit-pos.txt" 2>&1
echo "check_kit saiu com: $?"
cat "$OUT/check_kit-pos.txt"
echo
echo "--- bash conferencia/provar.sh ---"
sudo -u agentes -H bash -c "cd '$COPIA' && bash conferencia/provar.sh" > "$OUT/provar-pos.txt" 2>&1
echo "provar.sh saiu com: $?"
sed -n '/=== 2. conferente/,/=== 3./p' "$OUT/provar-pos.txt"
grep -E "^(Ran |OK|FAILED)" "$OUT/provar-pos.txt" | tail -3
sed -n '/=== resumo ===/,$p' "$OUT/provar-pos.txt"
