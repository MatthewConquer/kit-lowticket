---
name: pacote-codex
description: Monta a pasta pronta para o Codex gerar imagens em massa (prompts/ + anexos/ + saida/ + PROMPT-CODEX.txt + LEIA-ME.txt) para qualquer coisa que vire imagem, páginas de entregável, mockups, capas de bônus, depoimentos, carrossel, criativos, em uma ou várias ofertas num chat só. Use sempre que a entrega envolver imagens a gerar.
---

# Pacote para o Codex

A entrega de qualquer lote de imagens é **uma pasta pronta**, nunca prompts soltos na conversa. O usuário
anexa a pasta num chat do Codex, cola o `PROMPT-CODEX.txt` e recebe as imagens em `saida/`, já com o nome
do arquivo que a página ou o livro usa. Já rodou em lotes da ordem de uma centena de páginas de
entregável num pacote só, e em pacotes de algumas dezenas de mockups cobrindo mais de uma oferta.

## A pasta

```
<Pasta do pacote>\
  prompts\        um .txt por imagem, fechado e autossuficiente (cabeçalho + prompt)
  anexos\         referências e peças já prontas que entram na cena (PNG; alfa preservado)
  saida\          vazia; uma subpasta por oferta quando o pacote cobre mais de uma
  PROMPT-CODEX.txt  o pedido único, por extenso
  LEIA-ME.txt     de onde veio cada texto e o que conferir depois
  scripts\        o build que gera prompts/ e anexos/ a partir da fonte de verdade
```

**Fonte de verdade do texto desenhado** é sempre um arquivo regerável, nunca o prompt em si: `pt-es.json`
(tradução), inventário `.md` (bônus, order bumps), `.py` de conteúdo (mockups), `transcricao/*.json` (PDF
sem fonte). O script de build lê essa fonte e escreve os prompts; corrigiu uma palavra, roda de novo.

## O cabeçalho de cada `.txt` (5 linhas, depois uma linha de `=` × 72)

```
ANEXE, NESTA ORDEM: anexos/X.png, anexos/Y.png, saida/<oferta>/Z.png
COLE O PROMPT ABAIXO NA MESMA MENSAGEM.
OFERTA: <oferta>  |  MOCKUP 03 de 08  |  <título legível da peça>
TAMANHO: 1024x1536  |  FUNDO: transparente | opaco
SALVE COMO: saida/<oferta>/<nome-exato>.png
========================================================================
```

- A ordem de `ANEXE` é a numeração que o prompt usa ("IMAGEM 1", "IMAGEM 2"…).
- Um caminho `saida/…` em `ANEXE` cria uma **dependência**: essa peça só roda depois da que a produz.
- `SALVE COMO` = o nome que a página/livro já usa (`mockup-principal.png`, `bonus-1.png`, `US-042-….png`).
- Tamanhos do gpt-image: `1024x1024`, `1024x1536` (retrato), `1536x1024` (paisagem). Transparente só onde
  o original tem alfa (mockup recortado); página de entregável é opaca.

## O corpo do prompt

1. Abertura: o que é a peça e quantas imagens vão anexadas, com o papel de cada uma ("IMAGEM 1: o
   original em PT, referência de composição e estilo; só o texto muda").
2. `FORMATO`: proporção, tamanho, fundo.
3. `COMPOSIÇÃO`: o objeto físico, enquadramento, objetos de apoio (igual à referência).
4. `CONTEÚDO`: **cada texto desenhado entre aspas**, na ordem de cima para baixo, com posição, cor e
   peso. É o que os scripts extraem, traduzem e conferem; texto fora de aspas é instrução.
5. `RESTRIÇÕES`: idioma, nenhum texto da referência, nenhum número inventado (dose/prazo viram
   CONSULTAR / VER TABLA / VER GUÍA), texto legível e nítido, sem travessão, sem marca real; quando há
   peças anexadas já prontas: "entram reproduzidas, nunca redesenhadas".

Instrução em português; texto desenhado no idioma da edição.

## O PROMPT-CODEX.txt

Modelo em `references/prompt-codex-modelo.md`. Sempre contém, por extenso:
- estrutura da pasta e o que é o cabeçalho de cada `.txt`;
- **a ordem em etapas**, com a cadeia de dependência explícita (bônus antes do completo, principal antes
  do pacote), e "nunca gere uma peça antes de as imagens que ela anexa existirem";
- uma chamada por peça, prompt inteiro, anexos na ordem exata, modo image-edit quando há referência;
- modelo mais capaz, qualidade máxima, tamanho e fundo do cabeçalho (`background=transparent`);
- salvar com o nome exato; retomável (pula o que já existe); concorrência baixa; 3 tentativas em 429/5xx;
- conferência por visão de cada imagem (existe, orientação/tamanho, nenhuma palavra do idioma errado,
  textos letra por letra, números só os listados), uma regeneração, depois `saida/_falhas.txt`;
- `saida/_relatorio.txt` com contagem por oferta e conferência final;
- "não me pergunte no meio; só me chame no final com o relatório".

## Fluxo

1. Levantar as peças: quais imagens, de onde vem o texto de cada uma, o que já existe pronto para anexar.
2. Escrever/adaptar `scripts/<xx>_build.py` usando `scripts/pacote.py` (cabeçalho, gravação, conferência,
   PROMPT-CODEX). Copiar referências para `anexos/` como PNG.
3. Rodar o build; rodar `python scripts/pacote.py conferir <pasta>`: aborta se um anexo não existe, se
   uma dependência aponta para saída que nenhum prompt produz, se há placeholder ("…", "igual ao
   anterior"), se o cabeçalho está incompleto, ou se um texto entre aspas tem travessão / palavra do
   idioma errado (quando `--idioma es`).
4. Escrever `LEIA-ME.txt`: origem dos textos, decisões, pontos a conferir depois de gerar.
5. Na resposta ao usuário: **caminho da pasta + `PROMPT-CODEX.txt` inteiro** dentro de um bloco de código.
6. Depois que o Codex rodar: conferir 3 imagens contra o `.txt`, atualizar o catálogo/memória.

## Regras que não se quebram

- Nenhum prompt com placeholder, reticências ou "igual ao anterior": cada `.txt` é completo.
- Nada de texto desenhado só na conversa: tudo vem da fonte de verdade e do build.
- Nomes de saída batem com os arquivos que a página/livro já usa.
- Peça já pronta (card, capa, bônus gerado) entra como anexo e "reproduzida fielmente", não descrita.
- Uma oferta ou várias, é sempre **um** PROMPT-CODEX; a separação é por subpasta de `saida/`.

## Referências

- `references/prompt-codex-modelo.md`: o texto-base do PROMPT-CODEX com os campos a preencher
- `references/armadilhas.md`: o que já reprovou lote e a regra que saiu de cada caso
- `scripts/pacote.py`: cabeçalho, gravação, conferência e geração do PROMPT-CODEX

## Fundo transparente: o que aprendemos

Pedir "fundo transparente" funciona para peça ÚNICA (um livro, uma prancheta, um leque): o modelo
devolve alfa de verdade. Em COMPOSIÇÃO com muitas peças (completo com bônus, tablet, fichas) ele tende
a DESENHAR um quadriculado cinza e branco como pixel opaco. Regra:
- peça única → `FUNDO: transparente` (+ `background=transparent` na API);
- composição com 4+ objetos → `FUNDO: magenta` (chapada #FF00FF, opaca) e recorte depois com
  `scripts/tirar_magenta.py <pasta de saida>` (a pasta é obrigatória);
- saiu xadrez desenhado mesmo assim → `scripts/tirar_xadrez.py <in> <out>` (detecta o padrão pela
  periodicidade, inunda pelas bordas, remove bolsões fechados; poupa ilustração cinza). Conferir sobre
  magenta antes de usar; se comeu ilustração, regerar com magenta.
O PROMPT-CODEX manda conferir por visão que "transparente" é alfa real, nunca xadrez desenhado.

## Rodar o pacote sem sair daqui

O app Codex instala um CLI em `%LOCALAPPDATA%\OpenAI\Codex\bin\codex.exe`, já logado com a conta ChatGPT
(`~/.codex/auth.json`, `auth_mode: chatgpt`). `codex exec` roda não interativo e tem a ferramenta
`image_gen.imagegen`: o pulo Claude → Codex deixa de existir.

```
python scripts/rodar_codex.py "<pasta do pacote>"            PROMPT-CODEX inteiro (retomável: gera só o que falta)
python scripts/rodar_codex.py "<pasta>" --so B4-02 B5-01     só as peças com esses prefixos (teste ou refazer)
```

- Pasta = workspace (`-C`), prompt entra por stdin, `--json` vai para `saida/_codex.log`, última mensagem em
  `saida/_ultima_mensagem.txt`; o próprio Codex escreve `saida/_relatorio.txt` e `_falhas.txt`.
- Rodar em segundo plano (`run_in_background`): cada página leva de 2 a 4 minutos, com a conferência por visão.
- `-m gpt-5.5` e `-c service_tier="fast"` são obrigatórios enquanto o CLI for o alpha 0.130: o `config.toml`
  do app pede `gpt-5.6-sol` e `priority`, que esse CLI não aceita.
- `--dangerously-bypass-approvals-and-sandbox`: com o sandbox do Windows o `exec` travava sem responder.
- Depois de rodar, o assistente confere as imagens (contact sheet + zoom) como sempre; o relatório do
  Codex é indício, não veredito.
- Lotes de ~10 páginas por chamada (`--so B1 B2`): sessões longas caem em "remote compact task 404" perto de 1 h.
- `scripts/progresso.py "<pasta>"` mostra quantas peças existem, a última e o que o Codex está fazendo.
