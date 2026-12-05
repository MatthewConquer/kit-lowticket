#!/bin/bash
# Login de uma conta do Codex ou do Claude, na pasta certa, sem o operador ter que montar o comando.
#
#     sudo /home/agentes/agentes/manutencao/logar-conta.sh                      # lista as contas e o estado
#     sudo /home/agentes/agentes/manutencao/logar-conta.sh codex a              # código de dispositivo
#     sudo /home/agentes/agentes/manutencao/logar-conta.sh codex a navegador    # pelo túnel da 1455
#
# Os ids das contas são os do painel/dados/_contas.json (molde: manutencao/_contas.exemplo.json):
# "a" e "b", em claude e em codex. A "b" entra inativa e vira ativa quando houver a 2ª assinatura.
#
# Por que existe: cada assinatura mora num diretório próprio (CODEX_HOME / CLAUDE_CONFIG_DIR) e o
# login tem que acontecer dentro dele, como o usuário agentes, com o PATH do npm global. Errar
# qualquer um dos três grava a credencial no lugar errado e a conta continua "sem login" no painel.
#
# OS DOIS MODOS DO CODEX, e por que existem os dois:
#   padrão      `codex login --device-auth`. Mostra um código, você abre o link no seu computador e
#               digita. Não precisa de túnel. SÓ FUNCIONA se aquela conta do ChatGPT tiver o login por
#               código de dispositivo ligado (Configurações, Segurança). Vem desligado em algumas.
#   navegador   `codex login`. Sobe um servidor local na porta 1455 do SERVIDOR e imprime um link.
#               Como o servidor é headless, o retorno do login precisa chegar na 1455 dele: por isso
#               este modo só funciona se você abriu a sessão com o túnel, ou seja, com
#               `ssh -L 1455:localhost:1455 ...`. O script avisa se a 1455 não estiver encaminhada.
set -euo pipefail

TIPO="${1:-}"
ID="${2:-}"
MODO="${3:-}"
REG=/home/agentes/agentes/painel/dados/_contas.json

# Confere o login do jeito que o painel confere: pelo TOKEN dentro do arquivo, nao pela existencia
# dele. A CLI esvazia os campos quando perde a sessao e deixa o arquivo no lugar, e o `ls -l` que
# ficava aqui dizia que tinha dado certo mesmo com o login sem fechar.
conferir() {
    python3 - "$1" "$2" <<'PY'
import sys
sys.path.insert(0, '/home/agentes/agentes')
from motor import contas
tipo, d = sys.argv[1], sys.argv[2]
if contas.logada(tipo, {'dir': d}):
    print('   LOGADA')
else:
    print('   NAO LOGOU: o arquivo nao existe ou esta sem token, o login nao fechou')
PY
}

if [ -z "$TIPO" ] || [ -z "$ID" ]; then
    echo "uso: $0 <claude|codex> <id da conta> [navegador]"
    echo
    echo "contas registradas:"
    python3 -c "
import io, json, os, sys
sys.path.insert(0, '/home/agentes/agentes')
from motor import contas
if not os.path.exists('$REG'):
    sys.exit('nao existe $REG: rode instalar.sh, ou copie manutencao/_contas.exemplo.json para la')
d = json.load(io.open('$REG', encoding='utf-8'))
for t in ('claude', 'codex'):
    for c in d.get(t, []):
        est = 'logada' if contas.logada(t, c) else 'SEM LOGIN'
        print('   %-7s %s  %-10s %-28s %s' % (t, c['id'], c['nome'], c['dir'], est))
"
    exit 1
fi

DIR=$(python3 -c "
import io, json, os, sys
if not os.path.exists('$REG'):
    sys.exit('nao existe $REG: rode instalar.sh primeiro')
d = json.load(io.open('$REG', encoding='utf-8'))
c = next((x for x in d.get('$TIPO', []) if x['id'] == '$ID'), None)
if not c:
    sys.exit('conta $TIPO/$ID não existe no registro')
print(c['dir'])
")

echo "conta $TIPO/$ID  ->  $DIR"
echo

if [ "$TIPO" = "codex" ]; then
    if [ "$MODO" = "navegador" ]; then
        echo "modo navegador: o link vai voltar pela porta 1455 DESTE servidor."
        echo "se você não abriu esta sessão com  ssh -L 1455:localhost:1455 agentes  ..., cancele agora (ctrl+C)."
        echo
        sudo -u agentes -H bash -lc "export PATH=/home/agentes/.npm-global/bin:\$PATH; CODEX_HOME='$DIR' codex login"
    else
        sudo -u agentes -H bash -lc "export PATH=/home/agentes/.npm-global/bin:\$PATH; CODEX_HOME='$DIR' codex login --device-auth"
    fi
    echo
    echo "confira:"
    conferir codex "$DIR"
else
    # o Claude loga de dentro da sessão interativa, com /login
    echo "vai abrir o Claude nesta pasta. Digite /login, faça o login e saia com /exit."
    sudo -u agentes -H bash -lc "export PATH=/home/agentes/.npm-global/bin:\$PATH; CLAUDE_CONFIG_DIR='$DIR' claude"
    echo
    echo "confira:"
    conferir claude "$DIR"
fi
