# Kit de low ticket · esteira de agentes autônomos

Um laço em Python que roda numa VPS 24/7, pega tickets de uma fila e executa um fluxo passo a passo
dirigindo o **Claude Code** (texto) e o **Codex CLI** (imagem) pelo **login das suas assinaturas** —
sem API, sem chave, sem custo por token além do que você já paga nos dois planos.

Você garimpa concorrente na Biblioteca de Anúncios da Meta, aprova a concepção numa tela, e a
esteira constrói a oferta inteira enquanto você olha. Você libera fase por fase.

## A esteira

```
garimpo na Biblioteca de Anúncios da Meta
        ↓                                    (uma vez por dia, por timer)
avaliar concepção                            página do concorrente, extração da tabela da
        ↓                                     concepção, triagem, personas
   VOCÊ APROVA no painel
        ↓
construir oferta                             tabelas, validação, bônus, order bumps, copy,
        ↓                                     página HTML, mockups, depoimentos
completar entregável                         o entregável principal, página por página
        ↓
produzir bônus                                os bônus definidos na construção
        ↓
produzir bumps                                entregável e capa de cada bump do checkout
        ↓
produzir criativos                            narração, timeline, legendas, render dos anúncios
```

Cada seta de baixo é uma **liberação sua** no painel: nada passa de fase sozinho. Cada passo
concluído fica salvo no ticket — queda de energia, reinício ou atualização do motor retomam do
ponto. Bateu o limite da sua conta? O motor não falha: dorme até o reset e continua.

## O que você precisa ter

| | O quê | Por quê |
|---|---|---|
| 1 | **Assinatura do Claude** (plano, não API) | todo passo de texto |
| 2 | **Assinatura do ChatGPT** (para o Codex CLI) | todo passo de imagem. Lembre: o Codex tem **uma barra só** |
| 3 | **Uma VPS** Ubuntu 24.04 | 2 vCPU e 2 GB de RAM com swap rodam; 4 vCPU e 8 GB sobram. O motor é leve — o que pesa é o Codex e o render de vídeo |
| 4 | **Uma tailnet** (Tailscale, grátis no uso pessoal) | abrir o painel pela rede privada. O painel **nunca** fica exposto na internet |

Opcionais, e cada um só afeta o próprio passo: `ELEVENLABS_API_KEY` (narração do criativo),
credenciais da Hotmart (consulta ao checkout), um remoto `rclone` chamado `drive` (sincronizar a
saída e puxar takes do Google Drive).

## O que vem no pacote

O **motor**: a esteira (`agente.py`, `despachante.py`), os fluxos (`fluxos/*.json`), o painel do
operador (`painel/`), o garimpo (`garimpo/` + `coletor/`), a construção (`construcao/`), as
unidades do systemd (`docs/systemd/`) e os testes (`rodar_testes.py`).

E o **método**: as **23 skills** que os fluxos invocam, em `skills/`, mais a pasta `apps/`, que não é skill — é o esqueleto do app de upsell, que o fluxo lê por caminho. O `instalar.sh` liga cada uma
em `~/.claude/skills/` por link simbólico. Por isso a primeira oferta SAI: os passos que validam a
concepção e geram os bônus têm a skill deles no disco. Quais são, e o que cada uma faz, está em
[`docs/SKILLS-NECESSARIAS.md`](docs/SKILLS-NECESSARIAS.md).

## O que NÃO vem

**Conteúdo.** Os templates de página de vendas, os estilos de entregável e as imagens de mockup são
o que diferencia uma operação da outra, pesam megabytes e têm dono. As quatro pastas de conteúdo
(`skills/paginas-de-vendas/templates/`, `skills/entregaveis-vault/estilos/`,
`skills/apps/templates/` e `$OFERTAS_DIR/ARSENAL - Mockups/`) **nascem vazias**. O acervo pronto fica
num **site público, aberto, sem convite e sem token**: https://site-arsenal-three.vercel.app

Dessas pastas vazias o kit funciona: cada oferta construída ingere o estilo do concorrente, e da
terceira ou quarta em diante já há estilo para reaproveitar. O que fica mais magro sem o acervo é o
visual das primeiras ofertas, não a esteira.

Hoje o site serve três pacotes: os templates de página, o motor do arsenal de mockups e o acervo de
mockups. **O cofre de estilos e os apps não estão lá**: esses dois nascem vazios e enchem com o que
você ingerir. Como baixar: o site publica um índice em
`https://site-arsenal-three.vercel.app/index.json`, e o endereço de cada zip sai **de lá**, em tempo
de execução — o kit não grava endereço de armazenamento de ninguém. Pare se o `contrato` do índice
não for `1`, confira o `sha256` antes de descompactar, e cuidado com o `~` entre aspas, que no bash
não expande. O passo a passo inteiro está na seção 6 do [`INSTALAR.md`](INSTALAR.md).

**Glossário de nicho**, em nenhum idioma: ele é a saída da fase 1 do método de tradução, não o
método. Você gera o do seu nicho na primeira tradução. O glossário geral de cada idioma vem.

Também não vem, e nunca deveria: oferta pronta, dado de garimpo, segredo, login.

## A pasta `conferencia/`

Ela vem no pacote e **não faz parte da operação**: é a ferramenta que prova o kit em Ubuntu limpo
(`conferencia/tudo.sh` roda a suíte no kit e no sistema de origem e compara os vermelhos por
identificador). Você não precisa dela para operar, e pode apagá-la. Ela fica porque é com ela que se
verifica uma instalação quando algo não bate — e porque prova que é possível refazer a conferência,
em vez de acreditar num "passou" escrito à mão.

## Instalar

Primeiro o kit na máquina. A URL é a que o dono do kit te passou — o
`<COLE-AQUI-A-URL-DO-REPOSITORIO>` abaixo é um buraco, não um endereço:

```bash
# por git (preferido: o motor se atualiza sozinho a cada ciclo)
git clone <COLE-AQUI-A-URL-DO-REPOSITORIO> ~/kit-lowticket && cd ~/kit-lowticket

# ou baixando o pacote, quando não há acesso de clone
curl -fL -o kit.zip <COLE-AQUI-A-URL-DO-REPOSITORIO>/archive/refs/heads/main.zip
unzip -q kit.zip && cd kit-lowticket-main
```

Depois:

```bash
sudo bash instalar.sh
```

Ele põe o kit em `/home/agentes/agentes` (onde as unidades do systemd o esperam), prepara o
ambiente e termina dizendo o que falta. O passo a passo inteiro — baixar o kit, contas, VPS,
Tailscale, garimpo, primeira rodada e manutenção — está em **[INSTALAR.md](INSTALAR.md)**, que
começa pela **seção 0** com as duas formas acima por extenso.

Leia também o [`LEIA-ME.txt`](LEIA-ME.txt): é o mapa do motor, pasta por pasta, e as regras pelas
quais ele decide o que fazer.
