# Instalar o kit do zero

Passo a passo para pôr a esteira de pé numa máquina nova e ver o primeiro lote de garimpo cair no
painel. Escrito para ser executado por um Claude sem adivinhar nada: cada passo diz o comando, o
que ele muda e como você confere que deu certo.

É **um repositório só**: este kit. Nenhum outro repositório é clonado para a esteira rodar — os de
conteúdo (seção 6) são opcionais e saem de um site público, aberto, sem convite e sem token. Como pôr este aqui na máquina é a **seção 0**,
logo abaixo: comece por ela.

**O caminho curto**, quando a VPS já existe, você está logado nela como alguém com `sudo` e o kit já
está na máquina (seção 0):

```bash
sudo bash instalar.sh
```

O `instalar.sh` faz as seções 2 (parte de software), 5 e 8 deste documento, põe o kit no caminho que
as unidades esperam (seção 0), instala as unidades do systemd **sem ligar nada**, e termina listando
o que falta: os valores do `agentes.env`, os logins das contas e o `npm install` do coletor. As
seções abaixo estão escritas por extenso de qualquer jeito, porque é delas que você vai precisar
quando algo não subir.

**Ordem que importa:** kit na máquina (seção 0) → ambiente → login das contas → `agentes.env` →
ligar serviços. A seção 0 vem primeiro porque é ela que faz existir o caminho
`/home/agentes/agentes/` que as seções 1 em diante usam em todo comando. Ligar serviço antes do
login e do env não quebra nada permanente (o despachante espera conta disponível em vez de queimar
ticket), mas enche o log de erro e esconde a causa real.

---

## 0. Pôr o kit na máquina

Nada das seções seguintes existe antes disto: os comandos delas apontam para
`/home/agentes/agentes/...`, e esse caminho nasce aqui. **Não rode nada da seção 1 antes de fechar
esta.**

Onde o pacote está é a única coisa que este documento não pode dizer por você: o endereço é do dono
do kit, e vem junto com o link que te trouxe até aqui. Ao longo desta seção ele aparece como

```
<COLE-AQUI-A-URL-DO-REPOSITORIO>
```

Isso **não é uma URL**: é um buraco com o tamanho de uma. Enquanto você não trocar pelo endereço que
o dono te passou, o comando falha de propósito, em vez de clonar a coisa errada em silêncio.

### Forma 1 — clonar por git (a preferida: o motor se atualiza sozinho)

O motor, a cada ciclo, dá `git pull` no que for clone git — inclusive neste repositório — e reinicia
o processo quando o próprio motor mudou (está no `LEIA-ME.txt`, nas regras do motor). Clonado, o kit
recebe correção sem você fazer nada; baixado como pacote, não.

```bash
sudo apt update && sudo apt install -y git          # se o git ainda não estiver na máquina
cd ~
git clone <COLE-AQUI-A-URL-DO-REPOSITORIO> kit-lowticket
cd kit-lowticket
ls despachante.py docs/systemd                      # as duas coisas que provam que é a raiz do kit
```

Se o repositório for privado e o seu acesso for por convite, o `git clone` vai pedir usuário e
token. Clonar como **você**, no seu home, e deixar o `instalar.sh` resolver o dono dos arquivos é o
caminho curto: ele faz `chown` para o usuário `agentes` no fim.

### Forma 2 — baixar o pacote (sem git na máquina, ou sem acesso de clone)

```bash
cd ~
curl -fL -o kit-lowticket.zip <COLE-AQUI-A-URL-DO-REPOSITORIO>/archive/refs/heads/main.zip
sudo apt install -y unzip                           # se faltar
unzip -q kit-lowticket.zip
cd kit-lowticket-main                               # o unzip cria a pasta com o sufixo do branch
ls despachante.py docs/systemd
```

O `.../archive/refs/heads/main.zip` é a forma do GitHub; se o dono publicar o pacote de outro jeito
(uma *release*, um `.tar.gz`, um link direto), use a URL que ele te deu como está e só confira, no
fim, que `ls despachante.py docs/systemd` responde. **Baixado assim, o kit não é clone git**, então
o motor não o atualiza sozinho: atualizar passa a ser baixar o pacote novo e repetir esta seção.

### Onde o kit tem de ficar

As unidades de `docs/systemd/` têm o caminho absoluto `/home/agentes/agentes` escrito dentro delas.
Então o kit precisa estar lá — ou um link simbólico apontando para lá. Você não precisa fazer isso à
mão:

```bash
sudo bash instalar.sh
```

Na etapa `== 3. o kit em /home/agentes/agentes ==` ele cria o usuário `agentes` (se faltar) e o link
simbólico de onde você baixou para `/home/agentes/agentes`, sem mover nada. Rodar duas vezes não
estraga: se já está apontado, ele pula.

À mão, se preferir — o usuário de serviço primeiro, porque o home dele é o destino:

```bash
sudo adduser --disabled-password --gecos "" agentes      # se ainda não existe (seção 2)
sudo ln -sfn ~/kit-lowticket /home/agentes/agentes
sudo chown -h agentes:agentes /home/agentes/agentes
sudo chown -R agentes:agentes ~/kit-lowticket
ls -l /home/agentes/agentes/manutencao/logar-conta.sh    # é este caminho que a seção 1 usa
```

Esse último `ls` é o critério de saída desta seção: respondeu, a seção 1 pode rodar.

---

## 1. As contas do Claude e do Codex

O sistema **não usa API**. Ele dirige duas CLIs instaladas na máquina, cada uma autenticada com o
login de uma assinatura:

| CLI | Pacote npm | Faz o quê no sistema |
|---|---|---|
| Claude Code | `@anthropic-ai/claude-code` | todo passo de texto: triagem do garimpo, tabelas, copy, página, bônus, bumps, timeline do criativo |
| Codex CLI | `@openai/codex` | todo passo de imagem: páginas do entregável, capas, mockups, carrossel, depoimentos |

Três coisas para entender antes de logar, porque cada uma já custou um dia a alguém:

1. **O login é individual e por assinatura.** Não existe credencial compartilhada neste kit, e não
   há nada para pedir a ninguém: você precisa de uma assinatura do Claude e uma do ChatGPT e loga
   as suas.
2. **O limite é por conta.** O motor detecta "barra vazia" e, em vez de falhar, dorme até o reset e
   retoma o ticket do passo em que estava. Mais de uma conta ativa é o que impede uma barra
   estourada (ou uma expiração) de parar a operação inteira.
3. **O Codex tem UMA barra só.** Ela é da conta inteira, não do chat: `MAX_CODEX` (padrão 4) limita
   quantos chats do Codex rodam ao mesmo tempo, mas todos consomem a mesma barra. Não adianta subir
   esse número para "ir mais rápido".

### Onde cada conta mora

Cada assinatura tem um diretório próprio de credencial, declarado em
`painel/dados/_contas.json` (o molde é `manutencao/_contas.exemplo.json`, e o `instalar.sh` copia):

| Conta | Diretório | Começa |
|---|---|---|
| Claude A | `/home/agentes/.claude` | `ativa: true` |
| Claude B | `/home/agentes/.claude-b` | `ativa: false` |
| Codex A | `/home/agentes/.codex` | `ativa: true` |
| Codex B | `/home/agentes/.codex-b` | `ativa: false` |

A B entra inativa de propósito: vira `true` quando você tiver a segunda assinatura. Edite o JSON ou
use a tela `/contas` do painel.

### Logar

O login tem que acontecer **dentro do diretório da conta**, **como o usuário `agentes`**, **com o
PATH do npm global**. Errar qualquer um dos três grava a credencial no lugar errado e a conta
continua "sem login" no painel. Não monte o comando à mão; use o script:

**Pré-requisito:** a seção 0 fechada. O script abaixo mora dentro do kit, e o caminho
`/home/agentes/agentes/` só existe depois que o kit está lá (ou linkado para lá). Antes disso o
comando devolve `No such file or directory` — não é erro de login, é a seção 0 faltando.

```bash
sudo /home/agentes/agentes/manutencao/logar-conta.sh                 # lista as contas e o estado
sudo /home/agentes/agentes/manutencao/logar-conta.sh claude a        # loga a conta Claude A
sudo /home/agentes/agentes/manutencao/logar-conta.sh codex a         # loga a conta Codex A
```

**No Claude** o script abre a CLI na pasta certa. Digite `/login`, abra no seu navegador a URL que
aparecer, autorize e **cole o código de volta com clique direito** (Ctrl+V não funciona no terminal
do Windows). Termine com `/exit`. Nunca aperte Ctrl+Z no meio: isso suspende o processo e o código
vai parar no shell em vez de na CLI (para voltar, `fg`).

**No Codex** há dois modos:

- **padrão** (`logar-conta.sh codex a`): código de dispositivo. Não precisa de túnel, mas só
  funciona se aquela conta do ChatGPT tiver esse login ligado em Configurações → Segurança. Vem
  desligado em algumas contas.
- **navegador** (`logar-conta.sh codex a navegador`): sobe um servidor local na porta 1455 **do
  servidor**. Como o servidor é headless, o retorno do login tem que chegar nessa porta, então a
  sessão SSH precisa ter sido aberta com o túnel:

  ```bash
  ssh -L 1455:localhost:1455 agentes@<ip-da-vps>
  ```

### Conferir que logou

```bash
sudo /home/agentes/agentes/manutencao/logar-conta.sh
```

Cada linha termina em `logada` ou `SEM LOGIN`. **"Tem arquivo" não é "está logada":** quando a CLI
perde a sessão, ela esvazia os campos do arquivo de credencial e deixa o arquivo no lugar. O painel
(tela `/contas`) e este script perguntam pelo **token**, não pelo arquivo, exatamente por isso. Um
`ls -l` no diretório da conta diz "logada" com a sessão morta e três construções morrem depois em
`OAuth session expired` sem ninguém entender por quê.

### O erro típico: `claude: command not found`

É PATH, quase sempre. As CLIs ficam em `/home/agentes/.npm-global/bin`, e:

- a linha que o `instalar.sh` acrescenta ao `~/.bashrc` **não vale** em `bash -c` nem em `bash -lc`,
  porque o `~/.bashrc` do Ubuntu volta nas primeiras linhas quando o shell não é interativo. Se
  você montar o comando à mão, **o `export PATH` vem na frente**:

  ```bash
  sudo -u agentes -H bash -lc 'export PATH=/home/agentes/.npm-global/bin:$PATH; CLAUDE_CONFIG_DIR=/home/agentes/.claude claude'
  ```

- nos serviços, quem resolve é a linha `Environment=PATH=...` das unidades de `docs/systemd/`. Sem
  ela o ticket morre em `env: 'claude': No such file or directory`. Confira com:

  ```bash
  grep -n "Environment=" /etc/systemd/system/despachante.service
  ```

---

## 2. Comprar e preparar a VPS

### O que importa de verdade na hora de comprar

O motor é um laço em Python de biblioteca padrão: com os agentes trabalhando, o conjunto todo fica
abaixo de 1 GB de RAM. **O motor é leve. O que pesa é o Codex gerando imagem e o ffmpeg rendendo
vídeo.** Dimensione por esses dois, não pelo Python.

| Recurso | Mínimo que roda | Confortável | Por quê |
|---|---|---|---|
| vCPU | 2 | 4 | o render do criativo (ffmpeg) é o único passo que satura CPU; com 2 vCPU ele só fica mais lento |
| RAM | 2 GB + swap | 8 GB | o teto real é quantos agentes cabem ao mesmo tempo (`MAX_AGENTES`); o despachante segura ticket novo abaixo de `MEM_MINIMA_MB` |
| Swap | 2 GB | 4 GB | um pico do Codex ou do ffmpeg com RAM curta vira OOM kill no meio de um passo, sem swap |
| Disco | 40 GB | 80–160 GB | o que enche é PNG de página de entregável; com disco curto, suba `DISCO_MINIMO_GB` e confie na limpeza diária |
| Sistema | Ubuntu 24.04 LTS | — | é onde o kit foi medido: Python 3.12, Node 22 |

4 vCPU, 8 GB de RAM e 4 GB de swap dão conta com folga.
Qualquer provedor de VPS com Ubuntu 24.04 serve (DigitalOcean, Hetzner, Vultr, Contabo, Oracle, o
que você já usa) — isto é exemplo, não recomendação: o que decide é ter Ubuntu 24.04, swap e disco.

Na hora de criar a máquina: **suba sua chave SSH** e desligue login por senha. Não há nada aqui que
precise de IP fixo nem de porta aberta: o painel não vai ficar exposto (seção 3).

### Swap, se o provedor não deu

```bash
sudo fallocate -l 4G /swapfile && sudo chmod 600 /swapfile && sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
free -h            # confere: a linha Swap deve mostrar 4,0Gi
```

### O usuário de serviço

**Nada roda como root.** As unidades de `docs/systemd/` são `User=agentes` e todo caminho mora sob
`/home/agentes`. O `instalar.sh` cria o usuário se faltar; à mão:

```bash
sudo adduser --disabled-password --gecos "" agentes
```

O `--gecos ""` tem uma consequência que morde depois: sem nome nenhum no sistema, o git recusa todo
commit, e o motor commita sozinho em algumas construções. Por isso a identidade do git entra junto
(o `instalar.sh` faz; à mão é `git config --global user.name`/`user.email` como `agentes`).

### O software

```bash
sudo apt update
sudo apt install -y python3 python3-pip python3-venv python3-pil python3-openpyxl \
                    git curl ca-certificates ffmpeg rclone yt-dlp poppler-utils
curl -fsSL https://deb.nodesource.com/setup_22.x | sudo -E bash -
sudo apt install -y nodejs
```

O que cada um sustenta, para você saber o que quebra se faltar:

| Pacote | Quem usa |
|---|---|
| `python3-pil` (Pillow) | imagem em 10 arquivos: PDF do entregável, capa de bump, carrossel, foto de depoimento |
| `python3-openpyxl` | os bônus e bumps em planilha, que os fluxos mandam o agente gerar por script |
| `ffmpeg` | o motor de criativos: corte, formato, laboratório, render |
| `rclone` | sincronizar a saída dos passos e puxar takes do Google Drive no painel de criativos |
| `nodejs` (18+) | as duas CLIs e o coletor da Biblioteca de Anúncios |
| `yt-dlp` | o fluxo `projetar-upsell`: transcrição e comentários dos vídeos-aula da pesquisa de domínio |
| `poppler-utils` (traz o `pdftotext`) | o mesmo fluxo, para ler PDF de fonte da pesquisa |

**As duas últimas o `instalar.sh` instala junto com o resto** (estão na lista de pacotes dele), e o
`construcao/upsell.py` as confere no **passo 1** do `projetar-upsell` justamente para não descobrir
a falta no passo 6, depois da pesquisa inteira. Se faltarem — máquina em que o `apt` as recusou, ou
instalação feita à mão sem elas — o passo devolve
`falta a ferramenta yt-dlp no PATH` / `falta a ferramenta pdftotext no PATH` e **três testes da
suíte reprovam** (`tests/test_upsell_ticket.py`). Confira:

```bash
command -v yt-dlp pdftotext        # as duas linhas têm de aparecer
```

O `from PIL import Image` está **dentro das funções** nesses arquivos, não no topo: uma varredura
de imports de topo não acha nenhum. Um teste importa PIL no topo, então sem o Pillow a conferência
da seção 8 nem roda.

Não existe venv aqui, de propósito: as unidades do systemd rodam `/usr/bin/python3` com caminho
absoluto e um venv seria ignorado por elas. As dependências Python vêm do apt.

### O kit no lugar

Já está na **seção 0**, que é por onde a instalação começa: baixar o kit e pô-lo (ou linká-lo) em
`/home/agentes/agentes`, que é o caminho absoluto escrito nas unidades de `docs/systemd/`. Se você
chegou aqui sem ter feito aquilo, volte: o usuário `agentes` deste trecho é o mesmo que a seção 0
precisa, e o `instalar.sh` resolve os dois de uma vez.

---

## 3. Tailscale: o painel pela rede privada

**O painel nunca fica exposto na internet.** Ele aprova concepção, libera fase e dispara
construção: quem alcança a porta manda na operação. O código só conhece duas formas de acesso:
`PAINEL_BIND` (padrão `127.0.0.1`, o loopback) e o túnel SSH. O Tailscale é o jeito de ter o
conforto de abrir o painel no navegador sem abrir porta para o mundo — a VPS entra numa rede
privada só sua e ganha um IP `100.x.y.z` que só os seus dispositivos alcançam.

**A senha do painel não substitui isso.** `PAINEL_SENHA` protege contra quem chegou na porta; ela
não impede ninguém de chegar. Porta aberta na internet é varredura automática no mesmo dia.

### Instalar e entrar na tailnet

Na VPS:

```bash
curl -fsSL https://tailscale.com/install.sh | sh
sudo tailscale up
```

O comando imprime uma URL. Abra no seu navegador, entre na sua conta Tailscale e autorize a
máquina. Depois:

```bash
tailscale ip -4         # o IP 100.x.y.z da VPS na sua tailnet
tailscale status        # a VPS e os seus outros dispositivos
```

Instale o Tailscale também no seu computador e entre na **mesma** conta — é isso que faz os dois se
verem.

### Abrir o painel pela tailnet

Duas opções. A segunda é a melhor.

**(a) Túnel SSH, sem mudar nada.** Funciona com `PAINEL_BIND=127.0.0.1` do jeito que vem:

```bash
ssh -L 8080:localhost:8080 agentes@<ip-100.x.y.z>
# depois abra http://localhost:8080 no seu navegador
```

**(b) Escutar no IP da tailnet.** No `agentes.env`, troque o bind pelo IP que o
`tailscale ip -4` devolveu e mantenha a porta:

```
PAINEL_BIND=100.x.y.z
PAINEL_PORTA=8080
PAINEL_URL=http://100.x.y.z:8080
```

Reinicie o painel (`sudo systemctl restart painel`) e abra `http://100.x.y.z:8080` de qualquer
dispositivo seu na tailnet. Ajuste o `PAINEL_URL` junto: é o endereço que o sistema escreve nos
avisos para você clicar.

Não use `PAINEL_BIND=0.0.0.0`: isso escuta em **todas** as interfaces, a pública inclusive. Se por
algum motivo você usar, feche a porta no firewall antes:

```bash
sudo ufw default deny incoming && sudo ufw allow ssh && sudo ufw enable
sudo ufw status            # a 8080 NÃO deve aparecer como permitida
```

Confira de onde o painel está escutando:

```bash
sudo ss -ltnp | grep 8080     # tem de aparecer 127.0.0.1:8080 ou 100.x.y.z:8080, nunca 0.0.0.0:8080
```

---

## 4. Automatizar o garimpo (só a Biblioteca de Anúncios da Meta)

### A fonte

A **Biblioteca de Anúncios da Meta** é a única fonte de garimpo deste kit. A coleta é direta, feita
pelo `coletor/` (Node + `playwright-core`), que abre a Biblioteca num Chromium, busca as suas
palavras-chave, fica só com os anúncios cujo destino é site, landing ou checkout, e indexa a mídia
do criativo. Não há serviço de terceiro no caminho, nem chave de API.

A esteira monta assim:

```
coletor/ (Node)  →  $FONTE_DIR/02-dados/escala_payload.json  →  garimpo/selecionar.py  →  fila/  →  painel
```

### Preparar o coletor

```bash
sudo -u agentes -H bash -lc 'cd /home/agentes/agentes/coletor && npm install'
```

O `node_modules` não vem no git. Sem ele a coleta morre no `require` do `playwright-core` e o
garimpo termina "sem concepção nova" sem gritar erro. O `instalar.sh` já tenta rodar esse
`npm install`; este comando é para quando ele avisou que não conseguiu.

O `playwright-core` **não traz navegador**: é preciso um Chromium no sistema. Se o `instalar.sh`
avisou que não achou nenhum, resolva por um destes e, se o caminho não for o padrão, aponte
`CHROME_PATH` no `agentes.env`:

```bash
sudo snap install chromium
# ou, dentro do coletor:
sudo -u agentes -H bash -lc 'cd /home/agentes/agentes/coletor && npx playwright install chromium'
```

### Escolher as palavras-chave do nicho

As palavras-chave vão em `GARIMPO_KEYWORDS` no `agentes.env`, separadas por vírgula. **Sem ela a
coleta não tem o que buscar** e o lote sai vazio. Como escolher:

- **A palavra é a busca de quem compra, não o nome do seu produto.** "receita fit", "emagrecer sem
  academia", "crochê para iniciantes" — não "infoproduto de nutrição".
- **De 5 a 12 palavras.** Menos que isso e o estoque de ofertas novas acaba em poucos dias (a mesma
  concepção nunca entra duas vezes: `garimpo/estado/avaliadas.json` guarda a URL completa de tudo
  que já foi avaliado). Mais que isso e a coleta fica longa e a Biblioteca corta no meio.
- **Misture nível de consciência.** Uma parte com a dor ("dor no joelho"), uma com a solução
  ("exercício para joelho em casa"), uma com o formato ("ebook de receitas").
- **Varie formato, não sinônimo.** "emagrecimento" e "emagrecer" devolvem quase o mesmo lote;
  "emagrecimento" e "jejum intermitente" não.
- Escreva no idioma e no vocabulário do mercado que você vai rodar.

Quantos anúncios por palavra: `GARIMPO_POR_KEYWORD` (padrão 25). É um alvo por palavra, não um
total. Com 8 palavras e 25, a coleta vai buscar da ordem de 200 anúncios e o `selecionar.py` tira
daí até 30 concepções por dia. Subir muito esse número não traz mais oferta boa: traz mais anúncio
do mesmo anunciante e mais tempo de coleta.

A janela de idade do anúncio é `GARIMPO_MAX_DIAS` (padrão 30) e `GARIMPO_MIN_DIAS` (padrão 0).
Subir o mínimo é o jeito de só olhar o que já provou durar.

### Rodar o garimpo

```bash
# a rodada completa: coleta na Biblioteca e cria os tickets do dia
sudo -u agentes -H bash -lc 'cd /home/agentes/agentes && python3 garimpo/selecionar.py --fonte meta'
```

| Variação | O que faz |
|---|---|
| `--fonte meta` | a fonte; é o padrão, pode omitir |
| `--dry` | não coleta e não cria nada: só mostra a escolha a partir do payload já gravado |
| `--sem-coleta` | usa o payload já gravado e cria os tickets (para quando a coleta já rodou) |
| `--completar` | o lote de hoje já existe: completa até 30, numerando depois do último |

Rodar duas vezes no mesmo dia não estraga o lote: sem `--completar` ele não faz nada, e nunca
sobrescreve ticket.

Só coletar, sem criar ticket (útil para testar as palavras-chave):

```bash
sudo -u agentes -H bash -lc 'cd /home/agentes/agentes && python3 garimpo/fonte_meta.py --keywords "receita fit, marmita congelada" --por-keyword 10'
```

Ou o coletor direto, que é a camada mais crua:

```bash
sudo -u agentes -H bash -lc 'cd /home/agentes/agentes && node coletor/coletar.js --keywords "receita fit" --target 10'
```

Rodado assim, à mão, o coletor grava o consolidado dele em `coletor/saida/`
(`biblioteca.json` e `biblioteca.html`) — é **dado coletado**, não código. Essa pasta já está no
`.gitignore` do kit; se você mexer nesse arquivo, não a tire de lá. Quando quem chama é o
`fonte_meta.py`, a saída não passa nem perto do repositório: ele exporta
`BIBLIOTECA_OUTPUT_DIR=$FONTE_DIR/02-dados/coletor/` antes de chamar o coletor. Essa variável é o
jeito de mandar a saída da coleta à mão para outro lugar também — ela **não** vai no `agentes.env`,
justamente para a coleta à mão e a automática não disputarem a mesma pasta; passe-a na linha:

```bash
sudo -u agentes -H bash -lc 'cd /home/agentes/agentes && BIBLIOTECA_OUTPUT_DIR=/tmp/coleta-teste node coletor/coletar.js --keywords "receita fit" --target 5'
```

O coletor tem testes próprios, que rodam sem navegador nenhum instalado:

```bash
sudo -u agentes -H bash -lc 'cd /home/agentes/agentes/coletor && npm test'
```

### Uma vez por dia, pelo systemd

O timer já vem pronto em `docs/systemd/garimpo.timer` (`OnCalendar=*-*-* 03:30:00 UTC`, 00:30 em
Brasília) e dispara o `docs/systemd/garimpo.service`, que roda, como `agentes`:

```
ExecStart=/usr/bin/python3 /home/agentes/agentes/garimpo/selecionar.py --fonte meta
```

Ou seja, a mesma rodada completa de cima — coleta na Biblioteca e cria os tickets —, até 30
concepções por dia (10 escalando de reserva + 20 rodando, cada cota completando a sobra da outra).

```bash
sudo systemctl enable --now garimpo.timer
systemctl list-timers garimpo.timer --no-pager     # confere o próximo disparo
```

O `Persistent=true` é de propósito: se a VPS estava desligada na hora, ele roda quando voltar. O
horário é livre — a coleta é do próprio garimpo, não depende de ninguém publicar nada antes.

### Ler o lote no painel

O aviso do Telegram chega quando o lote entra na fila ("Garimpo 2026-12-04: 30 concepções na
fila..."), e de novo quando as avaliações terminam. No painel:

| Tela | O que mostra |
|---|---|
| `/garimpo` | os lotes, o mais recente primeiro |
| `/lote/<AAAA-MM-DD>` | as concepções daquele dia, com status, score e dias de anúncio |
| `/concepcao/<id>` | a concepção inteira: página do concorrente, extração, triagem, personas, e o botão de aprovar (é o que dispara a construção) |
| `/fila` | o que está pendente, rodando e segurado, na ordem em que vai subir |
| `/adicionar` | pôr uma oferta no garimpo à mão, por URL, fora do lote diário |

Uma oferta à mão, pela linha de comando:

```bash
sudo -u agentes -H bash -lc 'cd /home/agentes/agentes && python3 garimpo/adicionar.py "https://exemplo.com/pagina-do-concorrente"'
```

### Quando a Biblioteca mudar e a coleta vier vazia

Esta coleta depende da estrutura das páginas da Biblioteca de Anúncios. A Meta muda essa estrutura
sem avisar, e o sintoma é sempre o mesmo e enganoso: **o garimpo roda, termina com sucesso e traz
zero concepções**. Na ordem, do mais provável ao menos:

1. **Confirme que é a coleta, e não o estoque.** Garimpo vazio com a coleta sadia tem causa banal:
   todas as ofertas novas já foram avaliadas em lotes anteriores. Olhe o payload:

   ```bash
   ls -l /home/agentes/fonte/02-dados/escala_payload.json
   python3 -c "import json;d=json.load(open('/home/agentes/fonte/02-dados/escala_payload.json'));print(d['meta'],len(d['offers']))"
   ```

   Data de hoje e `offers` com conteúdo: a coleta está bem, o estoque é que acabou — acrescente
   palavras-chave. Arquivo velho ou `offers` vazio: siga.

2. **Rode o coletor na mão e leia o erro.** É aqui que a mudança aparece:

   ```bash
   sudo -u agentes -H bash -lc 'cd /home/agentes/agentes && node coletor/coletar.js --keywords "receita fit" --target 5'
   ```

   - erro de `require`/módulo → falta o `npm install` em `coletor/`;
   - erro de navegador não encontrado → falta Chromium ou `CHROME_PATH`;
   - abre a Biblioteca e volta sem nenhum anúncio, ou com campos vazios → **a estrutura mudou**;
   - pede verificação, login ou bloqueia → a Meta está barrando a VPS (veja o passo 5).

3. **Estrutura mudou: conserte o seletor, não o resto.** Abra a Biblioteca no seu navegador com a
   mesma busca, inspecione o cartão do anúncio e ajuste os seletores no `coletor/coletar.js`. O
   contrato com o resto do sistema é o arquivo, não o HTML: o adaptador tem de continuar escrevendo
   `$FONTE_DIR/02-dados/escala_payload.json` com `offers[]` (`d`, `slug`, `url`, `titulo`,
   `status` em `escalando`/`rodando`, `score`, `max_days`, `advertisers[]`, `ads[]`) e `meta.data`.
   Enquanto esse formato se mantém, nada mais no kit precisa mudar.

4. **Teste com uma palavra só e `--target 5`** até voltar a trazer anúncio; só então rode o lote
   inteiro.

5. **Se a Meta estiver barrando a VPS** (verificação, página vazia para toda busca): colete de
   outra rede. Rodar o coletor no seu computador e copiar o payload para
   `$FONTE_DIR/02-dados/` funciona, porque o `selecionar.py` só lê o arquivo — depois rode
   `selecionar.py --sem-coleta` no servidor.

6. **Enquanto a coleta não volta, a esteira não para:** `garimpo/adicionar.py <url>` põe concepção
   no lote à mão, no mesmo padrão, e todo o resto do fluxo segue igual.

---

## 5. O que o git não carrega, e sem o que nada roda

Antes de procurar bug no lugar errado:

| O que falta | Por quê | Como obter |
|---|---|---|
| `agentes.env` | tem a senha do painel e as chaves de serviço | o molde é `agentes.env.exemplo`; preencha **só no servidor**, nunca no git, nunca no chat |
| Login das contas Claude e Codex | é credencial de assinatura, individual | seção 1, com `manutencao/logar-conta.sh` |
| `~/.gitconfig` | mora no home, fora do repositório | o `instalar.sh` cria; sem ele todo commit que o sistema faz sozinho falha |
| `logs/`, `fila/`, `painel/dados/`, `garimpo/estado/` | estado de execução, estão no `.gitignore` | o `instalar.sh` cria. **Sem elas o systemd não sobe o serviço** e reinicia em loop sem dizer o motivo |
| `coletor/node_modules` | dependência Node, não vai para o git | `npm install` dentro de `coletor/` (seção 4) |

### Preencher o `agentes.env`

```bash
sudo -u agentes -H cp /home/agentes/agentes/agentes.env.exemplo /home/agentes/agentes.env
sudo -u agentes -H chmod 600 /home/agentes/agentes.env
sudo -u agentes -H nano /home/agentes/agentes.env
```

O `chmod 600` não é zelo: esse arquivo tem a senha do painel e as chaves de serviço. Ele **nunca**
vai para o git (já está no `.gitignore`) e **nunca** vai para o chat.

Vêm vazios e são os que doem:

| Variável | Sem ela |
|---|---|
| `PAINEL_SENHA` | o painel **não pede login**: quem chega na porta aprova e dispara construção |
| `GARIMPO_KEYWORDS` | a coleta não tem o que buscar: lote vazio todo dia |
| `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID` | nenhum aviso, e o passo "humano" dos fluxos não chega em lugar nenhum (resposta só por `python3 responder.py <id> "texto"`) |
| `ELEVENLABS_API_KEY` | só a narração do criativo para, nomeando a variável |
| `HOTMART_CLIENT_ID`, `HOTMART_CLIENT_SECRET`, `HOTMART_BASIC` | só a consulta à Hotmart para. Se você não vende lá, deixe vazias |

Vêm preenchidos e valem conhecer:

| Variável | O que é |
|---|---|
| `OFERTAS_DIR`, `FONTE_DIR` | raiz das pastas de oferta e pasta de dados do garimpo |
| `SKILLS_DIR` | a pasta das skills. Ela tem de ser **a mesma** que a seção 7b liga e a mesma em que você descompacta os zips do arsenal: `/home/agentes/.claude/skills`. Apontada para outro lugar, a CLI acha a skill e o motor **não acha o script dela** — e todo passo de imagem morre com um erro que não diz o motivo |
| `PAINEL_USUARIO`, `PAINEL_PORTA`, `PAINEL_BIND`, `PAINEL_URL` | o login, a porta, de onde escuta (seção 3) e o endereço que vai nos avisos |
| `MODELO_CODEX`, `RACIOCINIO_CODEX` | modelo e esforço do Codex. Modelo que a sua conta não tem derruba **todo** passo de imagem de uma vez |
| `MAX_AGENTES`, `MAX_CONSTRUCOES`, `MAX_GARIMPO` | quantos agentes ao mesmo tempo. Vêm com 2: conservador de propósito |
| `MAX_CODEX`, `LOTE_CODEX` | quantos chats do Codex em paralelo e quantas peças por chat. Lembre da barra única |
| `MEM_MINIMA_MB`, `DISCO_MINIMO_GB` | pisos de RAM e disco abaixo dos quais o despachante não sobe agente novo. Quanto **maiores**, mais cauteloso |
| `DRIVE_PASTA` | pasta no remoto rclone `drive`. Sem o remoto configurado, a sincronização e o botão de takes do Drive só respondem que o rclone não está configurado |

Vêm vazias de propósito, e vazias **funcionam**, porque o código resolve cada uma com o padrão
dela: `MODELO_CLAUDE`, `PAINEL_USUARIOS`, `PAINEL_SEGREDO`, `PAINEL_MARCA`, `TEMPLATE_PAGINA`,
`VAULT_DIR`, `FILA_DIR`, `LOGS_DIR`, `COLETOR_DIR`, `NODE_BIN`, `CHROME_PATH`, `AGENTES_ENV` e as
quatro do garimpo, que só valem mexer quando a coleta não estiver trazendo o que você quer (seção 4):

| Variável do garimpo | Padrão quando vazia | O que é |
|---|---|---|
| `GARIMPO_POR_KEYWORD` | 25 | quantos anúncios coletar por palavra-chave. É alvo por palavra, não total |
| `GARIMPO_MAX_DIAS` | 30 | anúncio mais velho que isso sai do lote |
| `GARIMPO_MIN_DIAS` | 0 | anúncio mais novo que isso sai; subir é o jeito de só ver o que já provou durar |
| `GARIMPO_TIMEOUT` | 3600 (segundos) | teto de tempo da coleta. Baixo demais corta a coleta no meio e o lote sai menor sem erro gritado |

Estas quatro são a exceção à regra do aviso abaixo: elas aceitam vazio porque o
`garimpo/fonte_meta.py` as lê por `_inteiro(valor, padrao)` e `or`, que engolem string vazia e caem
no padrão. A `GARIMPO_KEYWORDS`, que vem vazia na mesma seção do arquivo, é o caso oposto e está na
tabela de cima: sem ela o lote sai vazio todo dia.

> **Linha com número não pode ficar vazia.** Vazio **não** cai no padrão do código. O
> `motor/config.py` carrega o env com `os.environ.setdefault(chave, valor)` em **toda** linha
> `CHAVE=valor`, então `MAX_MIDIA=` injeta uma string vazia no ambiente, e quem lê a variável faz
> `int(os.environ.get("MAX_MIDIA", "3"))`, que estoura `ValueError: invalid literal for int()` —
> no topo do módulo, ou seja, **o serviço morre na subida e o systemd o reinicia em laço**, sem
> dizer por quê. Vale para `MAX_MIDIA`, `POSTOS_CODEX`, `CODEX_DIAS_IMAGENS`, `VAGAS_DREAMFACE`,
> `PROXY_FFMPEG`, e, por motivo parecido (nome, caminho ou argumento vazio falhando longe da
> causa), para `FFMPEG_THREADS`, `AGENTE_NOME`, `FLUXO_CONSTRUCAO` e `DREAMFACE_PERFIL`.
>
> **Para voltar qualquer uma dessas ao padrão, comente a linha inteira com `#`. Nunca a esvazie.**

Confira que o arquivo foi lido de onde você espera:

```bash
sudo -u agentes -H bash -c 'cd /home/agentes/agentes && AGENTES_ENV=/home/agentes/agentes.env python3 -c "from motor import config; print(config.ENV_USADO, config.OFERTAS_DIR)"'
```

---

## 6. O método, e o que NÃO vem no pacote

O kit traz o **motor** (a esteira, o painel, os fluxos, o garimpo) **e o método** (as 23 skills mais a pasta `apps/`, em
`skills/`). Ele **não** traz conteúdo, e isso é de propósito — conteúdo é o que diferencia a sua
operação da do vizinho, pesa megabytes e tem dono.

### As skills, e por que elas já estão ligadas

Os fluxos mandam o agente usar skills por nome, e a CLI do Claude as procura em `~/.claude/skills/`
— em nenhum outro lugar. O `instalar.sh`, na seção `7b`, liga cada pasta de `skills/` para lá por
**link simbólico**. Confira depois de instalar:

```bash
sudo -u agentes -H bash -c 'ls -la ~/.claude/skills | head -30; ls -1 ~/.claude/skills | wc -l'
```

Link e não cópia, por um motivo prático: `git pull` do kit atualiza a skill e o link acompanha na
hora, enquanto cópia desatualiza em silêncio — e passo de texto com skill velha não dá erro, dá
saída errada. Se você já tem skill sua com o mesmo nome ali, o instalador **avisa e pula**: não
sobrescreve o seu trabalho.

Com o método no disco, **a primeira oferta sai**. Os passos `validar` e `bonus` do
`construir-oferta`, que travavam por falta de `validador-mvt-10-caracteristicas`,
`validador-checklist-100k` e `gerador-bonus-mvt`, têm as três. A lista completa, com o que cada
skill faz e o fluxo que a invoca, está em
[`docs/SKILLS-NECESSARIAS.md`](docs/SKILLS-NECESSARIAS.md) — leia antes da primeira construção.

Duas coisas dessa lista que mudam onde você procura:

- **Quatro delas não aparecem em busca de texto nos fluxos**, porque chegam por variável
  (`{skill}`, `{skill_pagina}`, `{skill_entregavel}`): são as de idioma, resolvidas pela tabela de
  `construcao/idiomas.py` conforme o idioma do ticket. A segunda tabela do
  `docs/SKILLS-NECESSARIAS.md` tem o mapa idioma → skill.
- **O motor não verifica skill antes de rodar**: ele põe o nome no prompt e o agente vai ler o
  diretório. Skill que falta **não dá erro de import: dá passo que termina sem a saída esperada**, e
  o ticket para ali. Se uma construção empacou num passo, a primeira coisa a conferir é se o link
  da skill dele está em `~/.claude/skills/`.

### O que não vem: o conteúdo

| Não vem | O que é | Onde conseguir |
|---|---|---|
| `skills/paginas-de-vendas/templates/` | os HTML de página de vendas já validados que a construção customiza | o **site público do arsenal**, aberto, sem convite e sem token: https://site-arsenal-three.vercel.app |
| `skills/entregaveis-vault/estilos/` | o cofre: o estilo visual de cada tipo de entregável, destilado de referências | **o cofre nasce vazio e enche com o que você ingerir** — o site não serve estilos. Cada oferta construída ingere o estilo do concorrente, e da terceira ou quarta em diante já há estilo para reaproveitar |
| `$OFERTAS_DIR/ARSENAL - Mockups/` | os mockups 3D de produto, fundo magenta | o mesmo site (pacotes `motor-arsenal-mockups` e `acervo-mockups`) |
| `skills/apps/templates/` | os apps de upsell já feitos (o `esqueleto/`, que é o método, VEM) | você escreve o seu a partir do `esqueleto/`: o site não serve apps |
| Glossário de nicho de qualquer idioma | o vocabulário de UM nicho num idioma | você gera o do seu nicho na fase 1 do método de tradução (`references/pesquisa-vocabulario-*.md`). O glossário GERAL de cada idioma vem no pacote |
| Ofertas, dados de garimpo, segredos, logins | — | nada disso vem, e nunca deveria vir |

### Como baixar do site do arsenal

O site é **aberto**: sem convite, sem token, sem login. Ele publica um índice em
`https://site-arsenal-three.vercel.app/index.json`, e é dele que sai tudo — inclusive o endereço de
cada zip, que **não** está escrito neste kit de propósito: o kit não grava o endereço de armazenamento
de ninguém, resolve em tempo de execução. Então o passo a passo é:

1. `GET https://site-arsenal-three.vercel.app/index.json`.
2. **Se `contrato` não for `1` nem `2`, PARE** e não baixe nada: o formato mudou e este passo a
   passo não vale mais. Reclamar com quem te passou o kit é mais barato que descompactar algo
   com outra forma.
   - No **contrato 1**, `instala_em` é um caminho pronto (`~/.claude/skills`, `~`).
   - No **contrato 2**, `instala_em` pode ser o NOME de uma variável de ambiente (hoje:
     `"$OFERTAS_DIR"`). A resolução tem quatro degraus, e o quarto é **abortar** — ambiente,
     `agentes.env`, `instala_em_padrao`, e falhar se o resultado for vazio, `/`, `.`, relativo ou
     terminar em `/`. O bloco pronto está no aviso do acervo de mockups, logo abaixo do passo 6;
     não improvise com `"${OFERTAS_DIR:-$HOME/ofertas}"`, que ignora o `agentes.env`.
3. Para cada pacote que você quer, monte a URL a partir do **próprio `index.json`**, nunca de um
   endereço escrito à mão. A regra tem dois casos, e o segundo é o de hoje:
   - **`base_url` preenchido** (começa com `http`): a URL é `base_url + "/" + arquivo`.
   - **`base_url` vazio** (`""`): vazio **não é campo faltando**, é "resolva contra a raiz do site" —
     a URL é `<raiz do site> + "/pacotes/" + arquivo`, e a raiz você já tem, porque foi de lá que
     baixou o índice. É assim que o endereço de armazenamento pode mudar sem nada no kit mudar.

   ```bash
   raiz="https://site-arsenal-three.vercel.app"
   base=$(curl -sS "$raiz/index.json" | python3 -c 'import json,sys; print(json.load(sys.stdin).get("base_url") or "")')
   url="${base:-$raiz/pacotes}/paginas-de-vendas.zip"
   ```
4. Baixe e **confira `bytes` e `sha256`**. Não batendo, **apague o arquivo e falhe SEM descompactar**:
   zip que não bate com o hash é zip que você não sabe o que é.
5. Descompacte **num temporário**, nunca direto em `instala_em`, e copie de lá para dentro.
   O motivo está no aviso abaixo: `~/.claude/skills/<skill>` já é um **link** para dentro do
   kit, e `unzip` segue link. Depois confirme que `<instala_em>/<raiz_no_zip>` existe.
6. Um pacote com `requer` preenchido pede o outro primeiro.

> **O acervo de mockups acaba em `$OFERTAS_DIR/ARSENAL - Mockups/`, e o índice já leva ele para
> lá** — é onde os quatro fluxos de mockup e o `agente.py` procuram, e esse nome é **fixo**. Nada
> de mover depois: o pacote traz `instala_em: "$OFERTAS_DIR"` e `raiz_no_zip: "ARSENAL - Mockups"`,
> então descompactar no destino resolvido já põe a pasta com o nome certo.
>
> O que você tem de fazer é **resolver `$OFERTAS_DIR`**, porque ele **não está exportado no seu
> shell**: mora no `agentes.env`, que o motor LÊ. `"${OFERTAS_DIR:-$HOME/ofertas}"` sozinho não
> serve — se você trocou o `OFERTAS_DIR` no `agentes.env`, essa forma ignora a troca em silêncio e
> o acervo vai para `~/ofertas` enquanto o motor olha outro lugar. A ordem é a do item 4b do
> contrato, e é a mesma do `motor/config.py` (ambiente vence arquivo, porque ele usa `setdefault`):
>
> ```bash
> # 1) o ambiente, se por acaso estiver exportado
> destino="${OFERTAS_DIR:-}"
>
> # 2) senão, o `agentes.env` -- nos MESMOS tres lugares que o `carregar_env()` olha, na mesma ordem
> if [ -z "$destino" ]; then
>   for env in "${AGENTES_ENV:-}" "$HOME/kit-lowticket/agentes.env" "$HOME/agentes.env"; do
>     [ -n "$env" ] && [ -f "$env" ] || continue
>     destino=$(sed -n 's/^[[:space:]]*OFERTAS_DIR[[:space:]]*=[[:space:]]*//p' "$env" | tail -1 | tr -d '"'"'"'')
>     [ -n "$destino" ] && break
>   done
> fi
>
> # 3) senão, o `instala_em_padrao` do índice -- que é `~/ofertas`, o mesmo padrão do motor
> destino="${destino:-$HOME/ofertas}"
> destino="${destino/#\~/$HOME}"   # `~` nao expande entre aspas, nem vindo de arquivo
>
> # 4) ABORTAR, em vez de descompactar no lugar errado
> case "$destino" in
>   ""|"/"|"."|*/) echo "OFERTAS_DIR invalido: '$destino'" >&2; exit 1 ;;
>   /*)            : ;;
>   *)             echo "OFERTAS_DIR relativo: '$destino'" >&2; exit 1 ;;
> esac
>
> echo "acervo vai para: $destino/ARSENAL - Mockups"
> ```
>
> O aborto é o ponto todo deste bloco. Variável vazia com `unzip -d "$destino"` descompacta **na
> pasta corrente**; com `mv` ela levava o acervo para `/ARSENAL - Mockups`, na raiz do disco. Falhar
> em voz alta custa uma mensagem; acertar o lugar errado custa a instalação.

Os três pacotes de hoje, para você saber o que esperar (a conta vem do `index.json`, não daqui):
`paginas-de-vendas` (~24 MB, vai para `~/.claude/skills`), `motor-arsenal-mockups` (~27 KB, vai para
`~/.claude/skills` e vira `arsenal-de-mockups`) e `acervo-mockups` (~12 MB, vai para o
`$OFERTAS_DIR` que você resolveu acima e vira `ARSENAL - Mockups`, exigindo o motor antes).
Cofre de estilos e apps **não** estão no site.

> **Duas pegadinhas que custam uma instalação cada.**
>
> A primeira: `instala_em` vem com `~`, e `~` **não expande entre aspas** no bash.
> `unzip -d "~/.claude/skills"` cria uma pasta chamada `~` no diretório atual, e você fica
> com as skills num lugar que a CLI nunca vai olhar. Use `"$HOME/.claude/skills"`, ou
> `os.path.expanduser` se estiver em Python.
>
> A segunda: `~/.claude/skills/<skill>` **já é um link** para dentro do kit (seção 7b), e o
> `unzip` **segue o link**. Descompactar direto ali grava o conteúdo dentro da árvore do
> clone git, e o `git pull` que o motor faz a cada ciclo passa a dar conflito. Faça assim:
>
> ```bash
> tmp=$(mktemp -d) && unzip -q pacote.zip -d "$tmp"
> # copie só a pasta de conteúdo para dentro da skill, e não a skill inteira:
> cp -a "$tmp/paginas-de-vendas/templates/." "$HOME/.claude/skills/paginas-de-vendas/templates/"
> rm -rf "$tmp"
> ```
>
> **Cuidado com o que você sobrescreve.** O `.gitignore` do kit cobre `skills/*/templates/` e
> `skills/*/estilos/`, mas **não** cobre `SKILL.md` nem `references/` — e esses o kit traz
> rastreados. Descompactar um pacote por cima da pasta de uma skill pode **substituir o método
> que veio no kit por uma versão mais antiga**, sujar a árvore do git e fazer o `git pull` do
> motor parar de avançar. Copie do temporário **só o que a sua skill não tem** (tipicamente
> `templates/`, `estilos/` e o `references/catalogo.md`), nunca a pasta inteira.

Quem te passou o kit te passa essa URL; ela também está no `README.md`.

Na prática: das pastas de conteúdo vazias o kit **roda**. As primeiras ofertas saem mais magras no
visual; a partir da terceira ou quarta, o cofre já tem estilo para reaproveitar. Se você baixou o
acervo do site, ponha cada parte no caminho que a tabela acima indica; o motor simplesmente ignora o
que não existe, e a esteira roda sem.

Nenhum nome de template está chumbado em prompt ou em código: o template é escolha sua, e entra na
entrada `template_pagina` do ticket (ou no `TEMPLATE_PAGINA` do `agentes.env`, como padrão). Sem
nome, o fluxo manda o agente listar o `INDEX.md` da skill de páginas e escolher — então, se você
ainda não baixou os templates, é esse `INDEX.md` que você preenche com os seus.

---

## 7. A primeira rodada de verdade

Na ordem. Cada passo tem o que rodar e como conferir.

**1. O ambiente responde.** Antes de qualquer ticket:

```bash
sudo -u agentes -H bash -c 'cd /home/agentes/agentes && python3 rodar_testes.py 2>&1 | tail -3'
```

**O que essa saída precisa dizer, porque sem isto o número não quer dizer nada.** A suíte é grande e
depende de ferramenta externa, então o critério NÃO é "fechar com `OK`" — é que os pré-requisitos
estejam todos de pé. Confira os três, nesta ordem, e só então siga:

```bash
command -v yt-dlp pdftotext ffmpeg rclone        # as quatro têm de responder um caminho
sudo -u agentes -H bash -c 'cd /home/agentes/agentes && for s in skills/*/; do test -e ~/.claude/skills/$(basename $s) || echo "FALTA $(basename $s)"; done'   # nenhuma linha = todas ligadas
sudo -u agentes -H bash -c 'cd /home/agentes/agentes && python3 check_kit.py --instalado | tail -1'
```

Os três passando, o vermelho que sobrar na suíte é de ferramenta de mídia que a sua VPS não tem, e
não impede a esteira de rodar. Qualquer um dos três falhando, **pare aqui**: é instalação
incompleta, e seguir adiante liga serviço por cima dela.

Para ter um número de referência medido numa máquina limpa, sem comprar VPS, o pacote traz o
ambiente de prova pronto:

```bash
docker build -f conferencia/Dockerfile -t kit-lowticket-prova . && docker run --rm kit-lowticket-prova
```

Ele monta um Ubuntu 24.04 com as dependências, roda a suíte e o conferente, e imprime os números —
é com esses que você compara os seus.

**2. As contas estão logadas.**

```bash
sudo /home/agentes/agentes/manutencao/logar-conta.sh      # as ativas têm de dizer "logada"
```

**3. Os serviços estão no ar.**

```bash
sudo systemctl enable --now despachante painel telegram
systemctl is-active despachante painel telegram            # três vezes "active"
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8080    # 200 ou 303
```

Abra o painel (seção 3) e entre com `PAINEL_USUARIO` e `PAINEL_SENHA`. A tela `/contas` tem de
mostrar as contas logadas e a barra de uso de cada uma.

**4. O motor executa um ticket.** Antes de gastar barra com uma oferta de verdade, rode o fluxo de
teste, que são quatro passos curtos (um script, um Claude mínimo, uma pergunta a você, outro
script):

```bash
sudo -u agentes -H bash -lc 'cd /home/agentes/agentes && python3 - <<PY
import io, json, os
t = {"id": "teste-1", "oferta": "TESTE - primeira rodada", "fluxo": "_teste",
     "prioridade": 1, "entrada": {"nome": "teste"}, "estado": "pendente", "passo": 0}
io.open("fila/teste-1.json", "w", encoding="utf-8").write(json.dumps(t, ensure_ascii=False, indent=1))
PY'
sudo -u agentes -H bash -lc 'cd /home/agentes/agentes && python3 fila.py'
```

O despachante pega em até um minuto. Acompanhe:

```bash
tail -f /home/agentes/agentes/logs/teste-1.log        # prompt e resposta de cada passo
```

No passo `pergunta` o ticket para e espera você: responda no Telegram com `teste-1: 978-...` ou pela
linha de comando, e ele volta sozinho para a fila:

```bash
sudo -u agentes -H bash -lc 'cd /home/agentes/agentes && python3 responder.py teste-1 "978-0000000000"'
```

Confere no fim: `docs/a.txt`, `docs/ola.txt` e `docs/b.txt` dentro de
`$OFERTAS_DIR/TESTE - primeira rodada/`. Os três existindo, o motor está inteiro: fila, Claude,
passo humano e script.

**5. O primeiro lote de garimpo cai no painel.**

```bash
# primeiro só a coleta, para ver se as palavras-chave trazem anúncio
sudo -u agentes -H bash -lc 'cd /home/agentes/agentes && python3 garimpo/fonte_meta.py --por-keyword 10'
python3 -c "import json;d=json.load(open('/home/agentes/fonte/02-dados/escala_payload.json'));print(d['meta'],len(d['offers']))"

# depois a escolha, em seco, sem criar nada
sudo -u agentes -H bash -lc 'cd /home/agentes/agentes && python3 garimpo/selecionar.py --dry'

# e então a rodada de verdade
sudo -u agentes -H bash -lc 'cd /home/agentes/agentes && python3 garimpo/selecionar.py --fonte meta'
```

Confere: a lista impressa com status e score; o aviso no Telegram; os tickets em `fila/`
(`python3 fila.py`); e, no painel, o lote em `/garimpo` com as concepções em `/lote/<data>`. Cada
concepção vira um ticket `avaliar-concepcao` que baixa a página do concorrente, extrai a tabela da
concepção, faz a triagem e propõe personas.

**6. A primeira oferta é construída.** Quando as avaliações do lote terminarem (o Telegram avisa, e
as concepções aparecem avaliadas em `/lote/<data>`), abra uma em `/concepcao/<id>`, leia a extração
e a triagem e **aprove**. Aprovar é o que enfileira o `construir-oferta`.

Daí para frente a esteira anda por liberação sua no painel, uma fase por vez:

| Fase | Fluxo | Onde você libera |
|---|---|---|
| 1 | `construir-oferta` — tabelas, validação, bônus, bumps, copy, página, mockups, depoimentos | aprovar a concepção em `/concepcao/<id>` |
| 2 | `completar-entregavel` | `/construcoes`, depois de verificar a página |
| 3 | `produzir-bonus` | `/construcoes`, depois de verificar página e entregável |
| 4 | `produzir-bumps` | `/construcoes`, no cartão Order bumps, marcando quais |
| 5 | `produzir-criativos` | `/criativos/<id>`: takes por link do Drive ou upload, copy colada por você |

Acompanhe cada uma por `/construcao/<id>` no painel e por `logs/<id>.log`. O ticket salva cada
passo concluído: queda de energia, reinício ou atualização do motor retomam do ponto.

---

## 8. Manutenção

### Serviços e timers

Três processos de vida longa e dois timers, todos em `docs/systemd/`:

| Unidade | O que faz |
|---|---|
| `despachante.service` | lê a fila e sobe um agente por ticket, respeitando os tetos e os pisos de RAM e disco |
| `painel.service` | o painel do operador, em `PAINEL_BIND:PAINEL_PORTA` |
| `telegram.service` | o bot que avisa e recebe resposta do passo humano |
| `garimpo.timer` | dispara o `garimpo.service` uma vez por dia (03:30 UTC, 00:30 em Brasília): coleta na Biblioteca e enfileira até 30 concepções |
| `limpeza.timer` | dispara o `limpeza.service` às 04:30 locais: log e arquivo temporário |

```bash
sudo systemctl enable --now despachante painel telegram
sudo systemctl enable --now garimpo.timer limpeza.timer
systemctl status despachante painel telegram --no-pager
systemctl list-timers --no-pager
```

As três linhas de ambiente que as unidades carregam são o que mais erra quando se escreve unidade à
mão:

```
Environment=AGENTES_ENV=/home/agentes/agentes.env
Environment=HOME=/home/agentes
Environment=PATH=/home/agentes/.npm-global/bin:/usr/local/bin:/usr/bin:/bin
```

Sem o `PATH`, o agente não acha o `claude` nem o `codex` e o ticket morre em
`env: 'claude': No such file or directory`. Sem o `HOME`, a CLI procura credencial no lugar errado.
(O `limpeza.service` não tem a linha do `PATH` porque não chama CLI nenhuma.)

### Os logs

| Arquivo | O que tem |
|---|---|
| `logs/<id>.log` | prompt e resposta de **cada passo** daquele ticket. É onde você olha primeiro |
| `logs/despachante.out` | o ciclo: quem subiu, quem foi segurado e por quê (RAM, disco, teto, conta sem barra) |
| `logs/painel.out`, `logs/telegram.out` | os dois serviços |
| `logs/garimpo.out` | a rodada do garimpo |
| `logs/limpeza.log` | a limpeza diária |
| `logs/contas/` | o cache da barra de uso de cada conta |

```bash
tail -f /home/agentes/agentes/logs/despachante.out
journalctl -u despachante -f        # quando o serviço nem chega a escrever no arquivo
```

Serviço que reinicia em loop sem log quase sempre é pasta de log inexistente: o systemd não sobe um
serviço cujo `StandardOutput` aponta para dentro de uma pasta que não existe.

### Parar e subir agente

Os agentes são processos separados, filhos do despachante mas sem vínculo de sinal: reiniciar o
despachante **não** mata agente nenhum.

```bash
# quem está rodando agora
pgrep -fa agente.py
sudo -u agentes -H bash -lc 'cd /home/agentes/agentes && python3 fila.py'

# parar a esteira sem matar o ticket no meio: o despachante para de subir agente novo
sudo systemctl stop despachante

# subir um ticket específico à mão, sem esperar o ciclo
sudo -u agentes -H bash -lc 'cd /home/agentes/agentes && export PATH=/home/agentes/.npm-global/bin:$PATH && python3 agente.py --ticket <id>'

# mais agentes ao mesmo tempo: é o teto no env, não serviço novo
#   MAX_AGENTES / MAX_CONSTRUCOES / MAX_GARIMPO no agentes.env, e depois:
sudo systemctl restart despachante
```

Segurar ou reordenar ticket sem cancelar: tela `/fila` do painel (Topo / ▲ / ▼ / Segurar).

**Depois de atualizar o código**, recarregue os três processos de vida longa juntos:

```bash
sudo /home/agentes/agentes/manutencao/recarregar.sh
```

Reiniciar só o painel é pior que não reiniciar nada: o despachante velho continua escrevendo cache
no formato antigo e a tela mostra o resultado do código velho.

### Limpeza (e o `~/.codex`)

```bash
sudo systemctl enable --now limpeza.timer
sudo -u agentes -H bash -lc 'cd /home/agentes/agentes && python3 manutencao/limpar.py'    # na mão
```

**Não deixe de ligar o `limpeza.timer`.** O Codex guarda histórico de sessão por chat, e cada passo
de imagem abre chats novos: sem a limpeza diária, o `~/.codex` passa de **10 GB**. Junto com os PNG de página de entregável, é o que enche o disco — e disco cheio é o
despachante parando de subir ticket pelo `DISCO_MINIMO_GB`.

Confira de tempo em tempo:

```bash
df -h /
du -sh /home/agentes/.codex /home/agentes/.codex-b /home/agentes/ofertas /home/agentes/agentes/logs 2>/dev/null
```

### Conferência final

Se estes cinco responderem, está de pé:

```bash
systemctl is-active despachante painel telegram
sudo /home/agentes/agentes/manutencao/logar-conta.sh
sudo -u agentes -H bash -c 'cd /home/agentes/agentes && python3 rodar_testes.py 2>&1 | tail -3'
ls /home/agentes/.claude/skills | wc -l
curl -s -o /dev/null -w '%{http_code}\n' http://127.0.0.1:8080
```

No quarto, `0` (ou "No such file or directory") quer dizer que nenhuma skill foi instalada ainda: o
motor sobe e a fila anda, mas a primeira construção vai parar no primeiro passo de texto. Seção 6.
