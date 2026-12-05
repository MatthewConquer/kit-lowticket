---
name: "Lote de Imagens para Codex (Grid + Depoimento + Mockup)"
description: "Monta o pacote completo de geracao de imagens de uma oferta/pagina pelo Codex: descobre os slots (galeria/grid, depoimentos, mockups de bonus), modela o estilo das imagens originais do template, escolhe qual imagem do entregavel anexar em cada slot, escreve os prompts (delegando as cenas realistas a skill ugc-realista) e junta tudo numa pasta com UM unico .md + subpasta anexos/ + prompt-mestre pronto pra colar no Codex. Use quando o usuario disser 'gera os prompts das imagens de grid/depoimento', 'monta o lote de imagens pro codex', 'prepara a pasta de anexos + .md', 'quero as imagens da galeria e dos depoimentos', 'gera os mockups dos bonus', ou pedir pra reproduzir esse fluxo (prompts + pasta de anexos) pra outra oferta. Combina com ugc-realista, que escreve o prompt ultra-detalhado de cada cena realista. ATENCAO: aqui mockup significa ILUSTRACAO CHAPADA (sketchnote) para preencher slot de galeria. Mockup 3D de produto com fundo magenta para recorte de croma, catalogo de formatos fisicos e plano completo com N bonus e a skill arsenal-de-mockups."
---

# Lote de Imagens para Codex — Grid + Depoimento + Mockup

Esta skill é a **camada de montagem**: transforma os slots de imagem de uma oferta em um
**pacote pronto pro Codex** — um único `.md` de prompts + uma pasta `anexos/` com as imagens
do entregável já copiadas + um **prompt-mestre**. O usuário sobe a pasta no Codex e gera tudo.

> **Divisão de trabalho:** a skill **`ugc-realista`** escreve o *prompt de cada cena realista*
> (foto UGC/lifestyle, 600–800 palavras). Esta skill **orquestra o lote**: descobre os slots,
> modela o estilo do template, mapeia os anexos, chama a `ugc-realista` pras cenas realistas,
> usa o bloco de mockup pras ilustrações, e **monta a pasta + o .md + o prompt-mestre**.

## O que MUDA de um projeto pra outro (as variáveis)
1. **Pasta de origem** do entregável (capa, fichas, mockups já gerados).
2. **Slots** a preencher: galeria/grid (N), depoimentos (N), mockups de bônus (N).
3. **Template/página modelo** (pra puxar o estilo das imagens originais), se houver.
4. **Personas** dos depoimentos (quem segura a folha, em que ambiente).

## O que NÃO muda (já vem pronto)
- Os **3 blocos de estilo** (Grid lifestyle / Depoimento UGC / Mockup sketchnote), as **regras
  fixas** e o **template do prompt-mestre**. → `references/blocos-de-estilo.md`
- O **formato de entrega** (1 `.md` com seções + `anexos/` + prompt-mestre). → molde preenchido,
  com um caso fictício, em `references/exemplo-poda-fruteiras.md`

---

## Fluxo (guarde tudo em `<projeto>/geracao-imagens/` — NUNCA na raiz)

**0. Coletar as 3 entradas** — pasta de origem do entregável; lista de slots; template modelo.

**1. Modelar o estilo das originais** — se a oferta modela um template, **abra as imagens
equivalentes do template** (o grid e os depoimentos) e extraia a estrutura visual (enquadramento,
cena, props, formato). Os 3 blocos em `references/blocos-de-estilo.md` já trazem o padrão; ajuste
só o que o template pedir. *(Baixe/converta pra PNG se precisar visualizar webp.)*

**2. Mapear anexos** — pra cada slot, escolha a imagem do entregável que entra na cena (a folha
impressa / o print da tela), **casando com o tema**: quem fala de uma espécie segura a ficha
daquela espécie; card de um problema → a ficha daquele problema; flat-lay/standing → a capa. Uma
imagem pode repetir em cenas diferentes.

**3. Escrever os prompts**
- **Cenas realistas** (depoimentos + grid lifestyle): **invoque a skill `ugc-realista`** pra
  escrever o prompt ultra-detalhado de cada cena. Injete sempre a **REGRA DE OURO** (a folha
  reproduz o anexo fielmente) + o **formato** + **o que anexar** + **nome de saída**.
- **Mockups de bônus** (ilustração sketchnote, não é foto): **NÃO** use ugc-realista — use o
  **bloco de mockup** de `references/blocos-de-estilo.md`.

**4. Montar a pasta**
- `geracao-imagens/anexos/` — copie pra cá **só** as imagens do entregável usadas (nomes originais).
- `geracao-imagens/PROMPTS-<tema>.md` — **um** arquivo, seções separadas por estilo
  (🟦 Grid / 🟩 Depoimento / 🟨 Bônus). Cada prompt diz **o que anexar** e **com que nome salvar**
  (`GRID-01…`, `D01…`, `BONUS-N`).
- **PROMPT-MESTRE** no topo do `.md`, referenciando o `.md` + `anexos/`. → template no reference.

**5. Entregar** — o caminho da pasta + o prompt-mestre em texto pro usuário colar no Codex junto
com a pasta. Confirme o mapeamento anexo↔cena antes de fechar.

---

## Regras fixas (sempre)
- **REGRA DE OURO:** a folha/print da cena **reproduz fielmente a imagem anexada** (mesmo título,
  cores, ilustrações, textos) — não redesenhar, não trocar cor, não inventar conteúdo.
- **Formato definido NO GERADOR**, não só no texto: **1:1** (grid/mockup) · **4:5 retrato** (depoimento).
- **Nomes de saída batem com os slots** da página (`GRID-01…`, `D01…`, `BONUS-N`) pra facilitar o swap dos placeholders.
- **Pessoas fictícias e não identificáveis**; sem marca d'água, sem logos reais, sem texto inventado na cena além da folha anexada.
- **1 único `.md`** com seções por estilo; **`anexos/`** só com o subconjunto usado; **nunca salvar na raiz**.

## Combina com
- **`ugc-realista`** — escreve o prompt ultra-detalhado de cada cena realista (depoimento/grid). Esta skill orquestra o lote.
- **A skill (ou a pasta) do entregável da sua operação** — as fichas, cartilhas e capas já geradas são o que vira anexo de cada cena.
- **`paginas-de-vendas`** — define os slots de imagem que este lote preenche.

## Referências
- Blocos de estilo (Grid / Depoimento / Mockup) + regras + template do prompt-mestre: `references/blocos-de-estilo.md`
- Molde preenchido, num caso fictício de poda de fruteiras: `references/exemplo-poda-fruteiras.md`
