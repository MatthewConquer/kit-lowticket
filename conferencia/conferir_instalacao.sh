#!/usr/bin/env bash
# Confere item por item o que o `instalar.sh` promete entregar, e o que o INSTALAR.md manda que ele
# NÃO faça (ligar serviço antes do ambiente e do login).
#
#   bash conferir_instalacao.sh
set -uo pipefail
COPIA=/opt/kit-prova
H=/home/agentes
OUT=/root/instalacao
mkdir -p "$OUT"
FALTOU=0
ok()   { printf '   ok      %s\n' "$*"; }
nao()  { printf '   FALTOU  %s\n' "$*"; FALTOU=$((FALTOU+1)); }
naomedido() { printf '   -       NAO MEDIDO: %s\n' "$*"; }

echo "########## 3a. usuário de serviço ##########"
if id agentes >/dev/null 2>&1; then
  ok "usuário agentes existe: $(id agentes)"
  ok "home: $(getent passwd agentes | cut -d: -f6)"
  # Sem senha e sem login direto, como o script promete.
  estado=$(passwd -S agentes 2>/dev/null | awk '{print $2}')
  [ "$estado" = "L" ] && ok "senha travada (L): sem login direto" || nao "senha deveria estar travada, está '$estado'"
else
  nao "usuário agentes NAO existe"
fi
echo

echo "########## 3b. pastas de estado (têm de existir E estar vazias) ##########"
for d in logs logs/contas fila painel/dados garimpo/estado; do
  p="$COPIA/$d"
  if [ -d "$p" ]; then
    n=$(ls -A "$p" 2>/dev/null | wc -l)
    dono=$(stat -c '%U:%G' "$p")
    if [ "$n" -eq 0 ]; then ok "$d  (vazia, dono $dono)"
    else printf '   ATENCAO %s  (NAO vazia: %s item(ns) -> %s, dono %s)\n' "$d" "$n" "$(ls -A "$p" | tr '\n' ' ')" "$dono"; fi
  else
    nao "$d  nao existe"
  fi
done
for d in ofertas fonte/02-dados .claude/skills; do
  [ -d "$H/$d" ] && ok "~/$d" || nao "~/$d nao existe"
done
echo

echo "########## 3c. moldes de configuração ##########"
if [ -f "$H/agentes.env" ]; then
  ok "~/agentes.env existe  (modo $(stat -c '%a' "$H/agentes.env"), dono $(stat -c '%U' "$H/agentes.env"))"
  # "Vazio" aqui NAO quer dizer arquivo sem nenhum '=': o molde traz valor NAO-SECRETO de fábrica
  # (portas, caminhos, PAINEL_USUARIO) e deixa em branco justamente o que é segredo. Contar toda
  # linha 'VAR=algo' como "preenchida" dá um alarme falso — foi o que esta conferência fez na
  # primeira versão. Quem decide isto de verdade é o check_kit ("env completo e sem valor
  # preenchido"); aqui só separamos as duas populações e exigimos que os segredos estejam vazios.
  vazias=$(grep -cE '^[A-Z_]+=$'   "$H/agentes.env" 2>/dev/null || echo 0)
  padrao=$(grep -cE '^[A-Z_]+=.+'  "$H/agentes.env" 2>/dev/null || echo 0)
  ok "$vazias variável(is) em branco (os segredos) e $padrao com valor de fábrica não-secreto"
  for s in PAINEL_SENHA GARIMPO_KEYWORDS TELEGRAM_BOT_TOKEN TELEGRAM_CHAT_ID; do
    if grep -qE "^$s=$" "$H/agentes.env" 2>/dev/null; then ok "$s em branco, como prometido"
    elif grep -qE "^$s=.+" "$H/agentes.env" 2>/dev/null; then nao "$s VEIO COM VALOR no molde"
    fi
  done
  diff -q "$H/agentes.env" "$COPIA/agentes.env.exemplo" >/dev/null 2>&1 \
    && ok "idêntico ao agentes.env.exemplo" || printf '   ATENCAO difere do molde\n'
else
  nao "~/agentes.env nao existe"
fi
if [ -f "$COPIA/painel/dados/_contas.json" ]; then
  ok "painel/dados/_contas.json posto do molde"
  python3 -c "
import json,sys
d=json.load(open('$COPIA/painel/dados/_contas.json'))
cs=d.get('contas',d) if isinstance(d,dict) else d
print('           contas:', json.dumps(cs)[:200])
" 2>/dev/null || true
else
  nao "painel/dados/_contas.json nao existe"
fi
echo

echo "########## 3d. o kit no lugar que as unidades esperam ##########"
if [ -L "$H/agentes" ]; then
  ok "$H/agentes -> $(readlink "$H/agentes")"
  sudo -u agentes test -r "$H/agentes/despachante.py" \
    && ok "o usuário agentes consegue ler o kit pelo link" \
    || nao "o usuário agentes NAO consegue ler o kit pelo link"
elif [ -d "$H/agentes" ]; then ok "$H/agentes é o próprio kit (sem link)"
else nao "$H/agentes nao existe"; fi
echo

echo "########## 3e. unidades do systemd: INSTALADAS e NAO LIGADAS ##########"
for u in despachante.service painel.service telegram.service garimpo.service garimpo.timer limpeza.service limpeza.timer; do
  if [ -f "/etc/systemd/system/$u" ]; then
    if command -v systemctl >/dev/null 2>&1 && systemctl is-system-running >/dev/null 2>&1; then
      en=$(systemctl is-enabled "$u" 2>&1)
      ac=$(systemctl is-active  "$u" 2>&1)
      if [ "$en" = "disabled" ] || [ "$en" = "static" ]; then
        if [ "$ac" = "active" ]; then nao "$u instalada mas ATIVA (o INSTALAR.md manda nao ligar)"
        else ok "$u  instalada, is-enabled=$en, is-active=$ac"; fi
      else
        nao "$u  is-enabled=$en (deveria ser disabled: o script nao pode ligar nada)"
      fi
    else
      naomedido "$u instalada, mas sem systemd para conferir enabled/active"
    fi
  else
    nao "$u nao foi copiada para /etc/systemd/system"
  fi
done
echo "   (o que o script diz de si: 'nenhuma ligada por este script')"
echo

echo "########## 3f. CLIs, PATH e coletor ##########"
for b in claude codex; do
  [ -x "$H/.npm-global/bin/$b" ] && ok "CLI $b instalada em ~/.npm-global/bin" || nao "CLI $b nao instalada"
done
sudo -u agentes grep -qF '.npm-global/bin' "$H/.bashrc" 2>/dev/null \
  && ok "PATH no ~/.bashrc" || nao "PATH ausente do ~/.bashrc"
[ -n "$(sudo -u agentes git config --global --get user.email 2>/dev/null)" ] \
  && ok "git identidade: $(sudo -u agentes git config --global --get user.name) <$(sudo -u agentes git config --global --get user.email)>" \
  || nao "git sem identidade (~/.gitconfig)"
[ -d "$COPIA/coletor/node_modules" ] \
  && ok "coletor/node_modules ($(ls "$COPIA/coletor/node_modules" | wc -l) pacotes)" \
  || nao "coletor/node_modules ausente"
echo

echo "########## veredito da conferência ##########"
if [ "$FALTOU" -eq 0 ]; then echo "   nada faltou nos itens conferidos"
else echo "   $FALTOU item(ns) faltaram"; fi
exit 0
