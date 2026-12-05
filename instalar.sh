#!/bin/bash
# Instalador do kit: poe o ambiente de pe numa VPS Ubuntu limpa.
#
#     sudo bash instalar.sh
#
# E UM repositorio so: este kit. O instalador nao clona nada -- os arquivos ja estao aqui, voce
# acabou de baixa-los. Ele cuida do que nao vem no pacote: o usuario de servico, os pacotes do
# sistema, as duas CLIs, o PATH, as pastas de estado, o molde do agentes.env e as unidades do
# systemd.
#
# Roda quantas vezes voce quiser: tudo que ja existe e deixado como esta, nada e sobrescrito.
#
# O QUE ELE NAO FAZ, de proposito:
#   - nao pede, nao le e nao escreve segredo nenhum (o agentes.env sai do molde, vazio);
#   - nao loga as contas Claude e Codex (credencial e individual: manutencao/logar-conta.sh);
#   - NAO LIGA SERVICO. Ligar antes de ter ambiente e login so enche o log de erro. Ele instala as
#     unidades e termina dizendo o que falta, na ordem.
set -uo pipefail

U=agentes                       # as unidades de docs/systemd/ sao User=agentes e usam /home/agentes
H="/home/$U"
ALVO="$H/agentes"               # onde as unidades esperam encontrar o kit
RAIZ="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
FALHAS=0
PENDENTE=()

aviso()  { echo "   $*"; }
falhou() { echo "   FALHOU: $*"; FALHAS=$((FALHAS+1)); }

if [ "$(id -u)" != "0" ]; then
    echo "rode com sudo: sudo bash $0"; exit 1
fi
if [ ! -f "$RAIZ/despachante.py" ] || [ ! -d "$RAIZ/docs/systemd" ]; then
    echo "nao parece a raiz do kit ($RAIZ): nao achei despachante.py nem docs/systemd/."; exit 1
fi

como_servico() { sudo -u "$U" -H bash -c "$1"; }

# --- 1. o usuario de servico ---------------------------------------------------------------------
# Nada roda como root: as unidades sao User=agentes e todo caminho mora sob /home/agentes.
echo "== 1. usuario de servico =="
if id "$U" >/dev/null 2>&1; then
    aviso "ja existe, pulei:  $U"
else
    if adduser --disabled-password --gecos "" "$U" >/dev/null; then
        aviso "criado:            $U (sem senha, sem login direto)"
    else
        falhou "nao consegui criar o usuario $U"
    fi
fi

# --- 2. pacotes do sistema -----------------------------------------------------------------------
# O motor e biblioteca padrao do Python, mas a construcao nao e inteira:
#   python3-pil (Pillow)  imagem em 10 arquivos: PDF do entregavel, capa de bump, carrossel, foto
#                         de depoimento. O `from PIL import Image` mora DENTRO das funcoes, entao
#                         varredura de import de topo nao acha nenhum: foi assim que essa linha se
#                         perdeu uma vez. Um teste importa PIL no topo, logo sem Pillow a
#                         conferencia da secao 8 do INSTALAR.md nem roda.
#   python3-openpyxl      os bonus e bumps em planilha, que os fluxos mandam o agente gerar
#   ffmpeg                o motor de criativos (corte, formato, laboratorio, render)
#   rclone                sincronizar a saida dos passos e puxar takes do Google Drive
#   nodejs                as duas CLIs e o coletor da Biblioteca de Anuncios
#   yt-dlp                o fluxo projetar-upsell: transcricao e comentarios dos videos-aula
#   poppler-utils         o mesmo fluxo: o pdftotext, que le PDF de fonte da pesquisa.
#                         Os dois estao em construcao/upsell.py:110 (FERRAMENTAS) e, sem eles,
#                         tres testes de tests/test_upsell_ticket.py reprovam numa maquina nova.
echo
echo "== 2. pacotes do sistema =="
export DEBIAN_FRONTEND=noninteractive
apt-get update -qq || falhou "apt-get update"
if apt-get install -y -qq python3 python3-pip python3-venv python3-pil python3-openpyxl \
                          git curl ca-certificates ffmpeg rclone yt-dlp poppler-utils >/dev/null; then
    aviso "ok:                python3 pillow openpyxl git curl ffmpeg rclone yt-dlp poppler-utils"
else
    falhou "apt-get install dos pacotes base"
fi

if command -v node >/dev/null 2>&1 && [ "$(node -p 'process.versions.node.split(".")[0]' 2>/dev/null || echo 0)" -ge 18 ]; then
    aviso "ja existe, pulei:  node $(node -v)"
else
    aviso "instalando:        Node 22 (nodesource)"
    if curl -fsSL https://deb.nodesource.com/setup_22.x | bash - >/dev/null 2>&1 \
       && apt-get install -y -qq nodejs >/dev/null; then
        aviso "ok:                node $(node -v)"
    else
        falhou "Node 22 (sem node o coletor da Biblioteca e as duas CLIs nao rodam)"
    fi
fi

# O coletor abre a Biblioteca num Chromium de verdade (playwright-core nao traz navegador).
echo
echo "== 2b. navegador para o coletor =="
if [ -n "$(command -v chromium || command -v chromium-browser || command -v google-chrome || true)" ]; then
    aviso "ja existe, pulei:  $(command -v chromium || command -v chromium-browser || command -v google-chrome)"
elif apt-get install -y -qq chromium-browser >/dev/null 2>&1 || apt-get install -y -qq chromium >/dev/null 2>&1; then
    aviso "ok:                chromium"
else
    aviso "SEM navegador do sistema: a coleta nao abre a Biblioteca."
    PENDENTE+=("instalar um Chromium (snap install chromium, ou npx playwright install chromium dentro de coletor/) e, se preciso, apontar CHROME_PATH no agentes.env")
fi

# --- 3. o kit no lugar que as unidades esperam ---------------------------------------------------
# As unidades de docs/systemd/ tem caminho absoluto /home/agentes/agentes. Se voce baixou o kit em
# outro lugar, um link simbolico resolve sem mover nada e sem reescrever as unidades.
echo
echo "== 3. o kit em $ALVO =="
if [ "$RAIZ" = "$ALVO" ]; then
    aviso "ja esta no lugar:  $ALVO"
elif [ -e "$ALVO" ] && [ "$(readlink -f "$ALVO")" = "$(readlink -f "$RAIZ")" ]; then
    aviso "ja apontado, pulei: $ALVO -> $RAIZ"
elif [ -e "$ALVO" ]; then
    falhou "$ALVO ja existe e nao e este kit. Mova ou apague antes de rodar de novo."
else
    mkdir -p "$H" && ln -s "$RAIZ" "$ALVO" && chown -h "$U:$U" "$ALVO" \
        && aviso "link criado:       $ALVO -> $RAIZ" \
        || falhou "nao consegui criar o link $ALVO"
fi
chown -R "$U:$U" "$RAIZ" 2>/dev/null && aviso "dono dos arquivos: $U"

# --- 4. as duas CLIs e o PATH --------------------------------------------------------------------
# npm global sob o home do usuario de servico (nada de root), e o PATH no ~/.bashrc para o login
# interativo. As unidades do systemd ja carregam esse mesmo diretorio na linha Environment=PATH.
#
# NAO existe venv aqui: as unidades rodam /usr/bin/python3 com caminho absoluto, e um venv seria
# simplesmente ignorado por elas. As dependencias Python vem do apt na secao 2.
echo
echo "== 4. CLIs (Claude Code e Codex) e PATH =="
como_servico "npm config set prefix '$H/.npm-global'" >/dev/null 2>&1
LINHA="export PATH=$H/.npm-global/bin:\$PATH"
if como_servico "grep -qF '.npm-global/bin' ~/.bashrc" 2>/dev/null; then
    aviso "PATH ja no .bashrc, pulei"
else
    como_servico "printf '%s\n' '$LINHA' >> ~/.bashrc" && aviso "PATH no ~/.bashrc:  $H/.npm-global/bin"
fi
for pkg in "@anthropic-ai/claude-code:claude" "@openai/codex:codex"; do
    nome="${pkg%%:*}"; bin="${pkg##*:}"
    if [ -x "$H/.npm-global/bin/$bin" ]; then
        aviso "ja existe, pulei:  $bin"
    else
        aviso "instalando:        $nome"
        como_servico "export PATH=$H/.npm-global/bin:\$PATH; npm install -g --no-audit --no-fund --silent '$nome'" >/dev/null 2>&1 \
            && aviso "ok:                $bin" || falhou "npm install -g $nome"
    fi
done

# --- 5. a identidade do git ----------------------------------------------------------------------
# Mora no ~/.gitconfig, fora do repositorio, entao um pacote novo nao a traz. O usuario e criado
# com --gecos "", logo o git nao tem nem o nome do sistema para inventar um autor e RECUSA todo
# commit. O motor commita sozinho em algumas construcoes (publicar skill, sincronizar o cofre de
# entregaveis), e a falha aparece longe da causa, como "git commit falhou".
echo
echo "== 5. identidade do git =="
if [ -n "$(como_servico 'git config --global --get user.email' 2>/dev/null)" ]; then
    aviso "ja configurada, pulei: $(como_servico 'git config --global --get user.name') <$(como_servico 'git config --global --get user.email')>"
else
    como_servico "git config --global user.name 'agentes'; git config --global user.email 'agentes@servidor'; git config --global pull.ff only" \
        && aviso "configurada:       agentes <agentes@servidor>"
fi

# --- 6. as pastas que o git nao carrega ----------------------------------------------------------
# logs/, fila/, painel/dados/ e garimpo/estado/ estao no .gitignore porque sao estado de execucao.
# Num pacote novo elas nao existem, e o systemd NAO sobe um servico cujo StandardOutput aponta
# para dentro de uma pasta que nao existe: ele reinicia em loop sem dizer o motivo. E o erro mais
# chato de diagnosticar na primeira instalacao.
echo
echo "== 6. pastas de estado =="
for d in logs logs/contas fila painel/dados garimpo/estado; do
    if [ -d "$RAIZ/$d" ]; then aviso "ja existe, pulei:  $d"
    else como_servico "mkdir -p '$RAIZ/$d'" && aviso "criada:            $d"; fi
done
for d in ofertas fonte/02-dados; do
    if [ -d "$H/$d" ]; then aviso "ja existe, pulei:  ~/$d"
    else como_servico "mkdir -p '$H/$d'" && aviso "criada:            ~/$d"; fi
done
if [ -d "$H/.claude/skills" ]; then aviso "ja existe, pulei:  ~/.claude/skills"
else como_servico "mkdir -p '$H/.claude/skills'" && aviso "criada:            ~/.claude/skills  (onde a CLI procura skill)"; fi

# --- 7. os moldes de configuracao ----------------------------------------------------------------
echo
echo "== 7. configuracao =="
if [ -e "$H/agentes.env" ]; then
    aviso "ja existe, pulei:  ~/agentes.env  (nao toco: tem os seus valores)"
else
    como_servico "cp '$RAIZ/agentes.env.exemplo' '$H/agentes.env' && chmod 600 '$H/agentes.env'" \
        && aviso "criado do molde:   ~/agentes.env  (vazio, PRECISA dos seus valores)"
fi
if [ -e "$RAIZ/painel/dados/_contas.json" ]; then
    aviso "ja existe, pulei:  painel/dados/_contas.json"
else
    como_servico "cp '$RAIZ/manutencao/_contas.exemplo.json' '$RAIZ/painel/dados/_contas.json'" \
        && aviso "criado do molde:   painel/dados/_contas.json  (Claude A/B e Codex A/B; B entra inativa)"
fi

# --- 7b. as skills de metodo do kit, ligadas por LINK SIMBOLICO em TODA conta ---------------------
# A CLI do Claude le skill de `$CLAUDE_CONFIG_DIR/skills`, e nada mais: nao existe variavel que a
# mande procurar noutro lugar. As skills de metodo vem DENTRO do kit (skills/), entao o link e o que
# as faz existir para o agente.
#
# POR QUE EM TODA CONTA, e nao so em ~/.claude: cada assinatura mora num diretorio proprio, e
# `motor/contas.py` poe esse diretorio em CLAUDE_CONFIG_DIR ao chamar o agente. Ligar so na primeira
# faria a conta B rodar sem skill nenhuma -- e `validar` e `bonus` entregariam generico SEM DAR
# ERRO, que e o pior modo de falha deste sistema. Por isso esta secao vem DEPOIS da 7: e la que o
# `_contas.json` nasce, e e dele que sai a lista de contas.
#
# Por que LINK e nao copia: `git pull` do kit atualiza skills/ e o link acompanha na hora; copia
# desatualiza em silencio, e passo de texto com skill velha nao da erro, da saida errada.
# `ln -sfn` e idempotente e refaz link que aponta para lugar errado. Link existente que aponta para
# FORA do kit nao e tocado, e pasta que nao e link tambem nao: pode ser skill propria de quem
# instalou, e sobrescrever seria apagar o trabalho dele.
echo
echo "== 7b. skills de metodo =="
if [ ! -d "$RAIZ/skills" ]; then
    aviso "sem skills/ no kit: nada a ligar"
else
    _contas=$(python3 - "$RAIZ/painel/dados/_contas.json" "$H" <<'PY'
import io, json, os, sys
arq, casa = sys.argv[1], sys.argv[2]
dirs = []
try:
    with io.open(arq, encoding="utf-8") as f:
        for c in (json.load(f) or {}).get("claude") or []:
            d = (c or {}).get("dir")
            if d and d not in dirs:
                dirs.append(d)
except Exception:
    pass
if not dirs:                       # sem registro legivel, a conta de sempre
    dirs = [os.path.join(casa, ".claude")]
print("\n".join(dirs))
PY
)
    _ligadas=0; _pulei=0; _contadas=0; _PULADAS=""
    for _cd in $_contas; do
        [ -n "$_cd" ] || continue
        _contadas=$((_contadas+1))
        como_servico "mkdir -p '$_cd/skills'" >/dev/null 2>&1 || true
        for d in "$RAIZ"/skills/*/; do
            [ -d "$d" ] || continue
            _n=$(basename "$d")
            _alvo="$_cd/skills/$_n"
            if [ -e "$_alvo" ] && [ ! -L "$_alvo" ]; then
                aviso "nao toquei (nao e link): $_alvo"; _pulei=$((_pulei+1))
                _PULADAS="$_PULADAS $_n"; continue
            fi
            if [ -L "$_alvo" ] && [ "$(readlink "$_alvo")" != "${d%/}" ]; then
                aviso "nao toquei (aponta para fora do kit): $_alvo"; _pulei=$((_pulei+1))
                _PULADAS="$_PULADAS $_n"; continue
            fi
            como_servico "ln -sfn '${d%/}' '$_alvo'" && _ligadas=$((_ligadas+1))
        done
    done
    aviso "ligadas:           $_ligadas skill(s) em $_contadas conta(s) do Claude"
    if [ "$_pulei" -gt 0 ]; then
        aviso "puladas:           $_pulei (ja havia coisa sua ali)"
        # NAO e detalhe: a CLI vai usar a SUA versao da skill, e o passo que a invoca entrega
        # generico SEM DAR ERRO -- o pior modo de falha deste sistema. Por isso cada nome sai
        # escrito, e nominalmente de novo no fim da instalacao.
        for _p in $_PULADAS; do
            aviso "  ATENCAO: a skill '$_p' do kit NAO esta ligada; o passo que a usa vai rodar"
            aviso "           com a SUA versao. Para usar a do kit, renomeie ou remova a sua em"
            aviso "           <conta>/skills/$_p e rode este instalador de novo."
        done
    fi
fi

# --- 8. as unidades do systemd -------------------------------------------------------------------
# Instaladas, NAO ligadas. Ligar vem depois do env e do login (veja o fim desta saida).
echo
echo "== 8. systemd (instalado, nao ligado) =="
n=0
for f in "$RAIZ"/docs/systemd/*.service "$RAIZ"/docs/systemd/*.timer; do
    [ -e "$f" ] || continue
    nome=$(basename "$f")
    if [ -e "/etc/systemd/system/$nome" ]; then aviso "ja instalada, pulei: $nome"
    else cp "$f" "/etc/systemd/system/$nome" && { aviso "instalada:         $nome"; n=$((n+1)); }; fi
done
systemctl daemon-reload
aviso "$n unidade(s) nova(s); nenhuma ligada por este script"

# --- 9. o coletor da Biblioteca ------------------------------------------------------------------
# O node_modules nao vem no git. Sem ele a coleta morre no require do playwright-core e o garimpo
# termina "sem concepcao nova", sem erro gritado.
echo
echo "== 9. coletor da Biblioteca de Anuncios =="
if [ ! -d "$RAIZ/coletor" ]; then
    aviso "sem a pasta coletor/ neste pacote: nada a instalar"
elif [ -d "$RAIZ/coletor/node_modules" ]; then
    aviso "ja instalado, pulei: coletor/node_modules"
else
    aviso "instalando:        coletor/ (npm install)"
    como_servico "export PATH=$H/.npm-global/bin:\$PATH; cd '$RAIZ/coletor' && npm install --no-audit --no-fund --silent" \
        && aviso "ok:                coletor/node_modules" \
        || { aviso "nao consegui agora"; PENDENTE+=("rodar o npm install do coletor: sudo -u $U -H bash -lc 'cd $ALVO/coletor && npm install'"); }
fi

# --- o veredito ----------------------------------------------------------------------------------
if [ "$FALHAS" -gt 0 ]; then
    cat <<FIM

== $FALHAS PASSO(S) FALHARAM: NAO LIGUE OS SERVICOS AINDA ==

Resolva o que esta marcado como FALHOU acima e rode este script de novo: ele retoma do ponto que
faltou, sem desfazer nada. Ligar servico em cima de uma instalacao incompleta transforma um erro
claro de instalacao num erro obscuro de passo de agente, dias depois.
FIM
    exit 1
fi

echo
echo "== instalacao do ambiente: OK. FALTA FAZER A MAO, NESTA ORDEM =="
cat <<FIM

 1. os valores do ambiente (nenhum deles passa por este script, porque sao seus):
      sudo -u $U -H nano $H/agentes.env
    vem vazios e sao os que mais doem: PAINEL_SENHA (sem ela o painel nao pede login),
    GARIMPO_KEYWORDS (sem ela a coleta nao tem o que buscar), TELEGRAM_BOT_TOKEN e
    TELEGRAM_CHAT_ID (sem eles voce fica sem aviso e sem o passo "humano" dos fluxos).
    Cada variavel do molde diz, no comentario dela, o que para de funcionar sem ela.

 2. o login de cada conta, que e credencial individual da SUA assinatura:
      sudo $ALVO/manutencao/logar-conta.sh              # lista as contas e o estado de cada uma
      sudo $ALVO/manutencao/logar-conta.sh claude a
      sudo $ALVO/manutencao/logar-conta.sh codex a
    "tem arquivo" nao e "esta logada": o script confere pelo TOKEN, igual ao painel.

 3. so entao ligar:
      sudo systemctl enable --now despachante painel telegram
      sudo systemctl enable --now garimpo.timer limpeza.timer

 4. conferir:
      systemctl is-active despachante painel telegram
      sudo $ALVO/manutencao/logar-conta.sh
      sudo -u $U -H bash -c 'cd $ALVO && python3 rodar_testes.py 2>&1 | tail -3'
      curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8080     # 200 ou 303

 O painel escuta so em 127.0.0.1 (PAINEL_BIND). Nao abra a porta na internet: o acesso e pela
 tailnet ou por tunel SSH -- secao 3 do INSTALAR.md.

 Opcional: o remoto do rclone, para sincronizar a saida e puxar takes do Drive:
      sudo -u $U -H rclone config        # um remoto chamado "drive" (Google Drive)
FIM

if [ "${#PENDENTE[@]}" -gt 0 ]; then
    echo
    echo "== pendencias que este script nao conseguiu resolver =="
    for p in "${PENDENTE[@]}"; do echo " - $p"; done
fi
exit 0
