# Skills que os fluxos chamam

Toda skill citada por algum `fluxos/*.json`. O motor não instala skill nenhuma: ele invoca pelo nome, e
o agente procura em `~/.claude/skills/<nome>`. Skill que falta não dá erro de import, dá passo que
termina sem a saída esperada, então esta lista é o pré-requisito de instalação do kit.

## As skills de método VEM no pacote

**As skills deste documento estão em `skills/`, dentro do kit.** São **23 com `SKILL.md`** mais a pasta `apps/`, que não é skill: é o esqueleto do app de upsell (o esquema do `motor.json` e o avaliador), que o fluxo lê por caminho, em `SKILLS_DIR/apps/esqueleto`. Ela mora junto das skills porque é ali que `SKILLS_DIR` aponta. Confira:

```bash
ls -1 skills | wc -l         # 24
find skills -name SKILL.md | wc -l
```

O `instalar.sh` liga cada uma em `~/.claude/skills/<nome>` por **link simbólico** (seção 7b dele),
que é onde a CLI do Claude procura. Link e não cópia: `git pull` do kit atualiza a skill e o link
acompanha na hora. Se você já tem uma skill sua com o mesmo nome em `~/.claude/skills/`, o
instalador **não a sobrescreve** — ele avisa e pula.

### Os exemplos de dentro das skills são FICTÍCIOS

Várias skills ensinam por exemplo: uma oferta, um nicho, um sistema, um precedente. **Todos os
exemplos deste pacote foram inventados** — a oferta de poda de fruteiras, a de apicultura, os dois
micro-SaaS das skills de upsell, as personas, os precedentes de pacote de imagem. Nenhum é oferta
de ninguém, e nenhum é recomendação de nicho: eles estão ali para a FORMA ficar clara. Troque-os
pelos seus na primeira oferta, e não tome nenhum deles como mercado validado.

Duas coisas citadas DENTRO de outras skills não vêm no pacote, e as skills que as citam dizem o que
fazer sem elas: a skill `orquestrar-agentes` (a conferência de pré-requisitos passa a ser um pedido
manual, item por item) e a etapa de CÓDIGO do upsell (o documento de concepção é o briefing, e a
construção do sistema em si fica fora deste kit).

### O que vem, e o que não vem

O que veio é o **método**: o processo, o prompt e os scripts. O que **não** veio é o **conteúdo**,
porque conteúdo é o que diferencia uma operação da outra, pesa megabytes e tem dono:

| Pasta de conteúdo | De quem é a skill | Onde conseguir |
|---|---|---|
| `skills/paginas-de-vendas/templates/` | os HTML de página de vendas já validados | o site público do arsenal: https://site-arsenal-three.vercel.app |
| `skills/entregaveis-vault/estilos/` | o cofre de estilos de entregável | **não está no site:** o cofre nasce vazio e enche com o que você ingerir — cada oferta construída ingere o estilo do concorrente, e da terceira em diante já há estilo para reaproveitar |
| `$OFERTAS_DIR/ARSENAL - Mockups/` | o acervo de mockups 3D | o mesmo site |
| `skills/apps/templates/` | os apps de upsell já feitos | **não está no site:** você escreve o seu a partir do `esqueleto/`, que vem no pacote e é o método (o esquema do `motor.json` e o avaliador) |

O site é **aberto**: sem convite e sem token. Enquanto a URL não estiver preenchida acima, ela é
uma lacuna, não um endereço — igual ao `<COLE-AQUI-A-URL-DO-REPOSITORIO>` do `README.md`.

Com o método no pacote, **a primeira oferta sai**: os passos `validar` e `bonus` do
`construir-oferta`, que travavam por falta de `validador-mvt-10-caracteristicas`,
`validador-checklist-100k` e `gerador-bonus-mvt`, têm as três no disco. O que fica mais magro sem o
conteúdo é o VISUAL: a página nasce do template que você escolher (ou que você escrever) e os
mockups saem do acervo que você baixar.

Coluna **tipo** — ela diz onde está a fronteira entre método e conteúdo:

- **método** = processo, prompt e script. É escrita uma vez e serve para toda oferta.
- **método + conteúdo** = a skill é método, mas depende de uma pasta de material de oferta
  (`templates/` da página, `estilos/` do cofre, acervo de imagens do arsenal) que é o que diferencia
  uma operação da outra. Essa pasta nasce vazia e enche com o que você baixar do site público do arsenal ou ingerir.

| Skill (`~/.claude/skills/<nome>`) | Para que serve | Fluxo: passo que a invoca | Tipo |
|---|---|---|---|
| `extrator-tabela-concepcao` | Tabela da Concepção (19 campos) e Tabela da Oferta a partir da página do concorrente | avaliar-concepcao: `extrair-tabelas`<br>construir-oferta / construir-idioma: `tabela-concepcao`<br>_exemplo: `modelagem` | método |
| `tier-de-persona` | as personas alternativas (modelagem por Comunicação) que o operador escolhe | avaliar-concepcao: `modelar` | método |
| `seletor-pilares-modelagem` | escolhe os pilares que a modelagem mantém do concorrente | _exemplo: `modelagem` | método |
| `estruturador-oferta-mvt` | Tabela da Oferta: promessa, composição, bônus, matemática do ticket | construir-oferta / construir-idioma: `tabela-oferta`<br>_exemplo: `modelagem` | método |
| `validador-mvt-10-caracteristicas` | valida a concepção nas 10 características MVT | construir-oferta / construir-idioma: `validar` | método |
| `validador-checklist-100k` | valida a oferta no Checklist 100k | construir-oferta / construir-idioma: `validar` | método |
| `gerador-bonus-mvt` | os 6 bônus da oferta | construir-oferta / construir-idioma: `bonus`<br>_exemplo: `bonus-e-bumps` | método |
| `gerador-orderbumps-mvt` | order bumps. Nos fluxos de hoje ela é citada para ser EXPLICITAMENTE não usada: os bumps saem do checkout do concorrente mais os 3 nossos | construir-oferta / construir-idioma / levar-idioma / refazer-bumps: `bumps`<br>produzir-bumps: `entregavel-bumps` | método |
| `pacote-codex` | toda geração de imagem: a pasta pronta para o Codex (prompts/, anexos/, saida/, PROMPT-CODEX.txt) e a classe `Pacote` usada pelos builds em `src/` | preâmbulo de construir-oferta, construir-idioma, completar-entregavel(-idioma), produzir-bonus(-idioma), produzir-bumps, levar-idioma<br>construir-*: `entregavel-amostras`<br>produzir-bumps: `capas-bumps`<br>_exemplo: `pacote-mockups`, `pacote-entregavel` | método |
| `lote-imagens-codex` | lote de imagens no Codex chamando outra skill por cena (as fotos de depoimento) | construir-oferta / construir-idioma / levar-idioma: `pacote-depoimentos` | método |
| `ugc-realista` | o prompt de cada foto de depoimento (cena realista, sem cara de IA) | construir-oferta / construir-idioma / levar-idioma: `pacote-depoimentos` | método |
| `paginas-de-vendas` | o template da página de vendas (o fluxo carrega o que o operador escolheu, pelo `INDEX.md` da skill) e a conferência da página | construir-oferta / construir-idioma: `pagina-html`<br>projetar-upsell: `copy-da-pagina`<br>_exemplo: `pagina-de-vendas` | método + conteúdo (os `templates/`) |
| `entregaveis-vault` | o estilo visual do entregável: o cofre de estilos e a ingestão de um estilo novo | preâmbulo de construir-oferta e construir-idioma<br>construir-*: `ingerir-estilo`, `entregavel-amostras`<br>_exemplo: `pacote-entregavel` | método + conteúdo (os `estilos/`) |
| `arsenal-de-mockups` | as famílias de mockup 3D do principal, dos bônus, do completo e das capas de bump | preâmbulo de construir-oferta e construir-idioma<br>construir-* / refazer-mockups: `pacote-mockups`<br>produzir-bumps: `capas-bumps` | método + conteúdo (acervo de imagens e `catalogo.md`) |
| `criativo-video-perfeito` | montagem do criativo em vídeo a partir dos takes e da copy, e a revisão dele | preâmbulo de produzir-criativos e revisar-criativo | método |
| `projetar-micro-saas` | o upsell em forma de app de um clique: filtro, concepção e esqueleto | projetar-upsell: preâmbulo, `cabe-em-um-clique`, `promessa-ao-resultado`, `normas`, `como-faz-hoje`, `referencia-tecnica`, `concorrentes-e-riscos`, `motor`, `complementos`, `concepcao` | método |
| `decidir-micro-saas` | as fontes do domínio que alimentam a decisão do upsell | projetar-upsell: preâmbulo | método |
| `apps` | `esqueleto/esquema.json` (a forma do `motor.json` do app) e os templates do app do upsell | projetar-upsell: `concepcao`, `motor-json` | método + conteúdo (os `templates/`) |
| `levar-oferta-portugues` | método do idioma pt-BR: as três variáveis de skill do português | construir-idioma / levar-idioma, por variável (ver abaixo) | método |
| `levar-oferta-latam` | método do espanhol LATAM (`{skill}`): fases da tradução e referências de país | levar-idioma: preâmbulo, `manifesto`, `pagina`, `entregavel-amostras`, `pacote-mockups`, `montar-pagina`, `compliance`, `entrega`<br>construir-idioma: `vocabulario` | método |
| `traduzir-oferta-latam` | a página em espanhol (`{skill_pagina}`), com `scripts/extrair.py` e `scripts/aplicar.py` | construir-idioma: preâmbulo, `tabela-concepcao`, `copy-pagina`, `pagina-html`, `entrega`<br>levar-idioma: preâmbulo, `pagina` | método |
| `traduzir-entregavel-latam` | o entregável em espanhol (`{skill_entregavel}`) | construir-idioma / levar-idioma: preâmbulo, `entregavel-amostras` | método |
| `levar-oferta-frances` | método do francês: as três variáveis de skill do francês | os mesmos passos do espanhol, com o idioma do ticket em francês | método |
| `levar-oferta-ingles` | método do inglês: as três variáveis de skill do inglês | os mesmos passos do espanhol, com o idioma do ticket em inglês | método |

## O que você vê quando a skill falta, e onde o ticket para

**Não é erro.** O motor não procura a skill antes de rodar: ele põe o nome dela no prompt e o agente
vai ler `~/.claude/skills/<nome>`. Não achando, o agente faz o passo do jeito que conseguir, com o
que estiver no prompt, e **termina sem escrever a `saida_esperada`**. Aí o motor vê que o arquivo não
existe, marca o passo como não feito e o ticket para ali, dentro de um passo que "rodou".

No painel isso aparece como construção parada naquele passo, sem mensagem de erro; no
`logs/<id>.log` você vê o prompt do passo, a resposta do agente e nenhum arquivo novo. **Se uma
construção empacou num passo desta lista, a primeira coisa a conferir é se a skill dele existe em
`~/.claude/skills/`.**

A primeira oferta do seu amigo (`avaliar-concepcao` → `construir-oferta`) atravessa estes passos, na
ordem. Com `~/.claude/skills/` vazio, ela para no primeiro deles:

| Fluxo | Passo | Skill que o passo exige | Arquivo que deixa de existir |
|---|---|---|---|
| `avaliar-concepcao` | `extrair-tabelas` | `extrator-tabela-concepcao` | `01-tabelas.md` |
| `avaliar-concepcao` | `modelar` | `tier-de-persona` | `03-modelagens.md`, `modelagens.json` |
| `construir-oferta` | `tabela-concepcao` | `extrator-tabela-concepcao` | `docs/01-concepcao.md` |
| `construir-oferta` | `tabela-oferta` | `estruturador-oferta-mvt` | `docs/02-oferta.md` |
| `construir-oferta` | `validar` | `validador-mvt-10-caracteristicas` **e** `validador-checklist-100k` | `docs/03-validacao.md` |
| `construir-oferta` | `bonus` | `gerador-bonus-mvt` | `docs/04-bonus.md` |
| `construir-oferta` | `bumps` | `gerador-orderbumps-mvt` | `docs/05-bumps.md` |
| `construir-oferta` | `pagina-html` | `paginas-de-vendas` | `pagina/index.html`, `pagina/PENDENCIAS.md` |
| `construir-oferta` | `ingerir-estilo` | `entregaveis-vault` | `docs/07-estilo.md` |
| `construir-oferta` | `entregavel-amostras` | `entregaveis-vault` + `pacote-codex` | `Entregavel/PROMPT-CODEX.txt`, `Entregavel/prompts`, `docs/08-entregavel.md` |
| `construir-oferta` | `pacote-mockups` | `arsenal-de-mockups` | `Mockups/PROMPT-CODEX.txt`, `Mockups/prompts` |
| `construir-oferta` | `pacote-depoimentos` | `lote-imagens-codex` + `ugc-realista` | `Depoimentos/PROMPT-CODEX.txt`, `Depoimentos/TEXTOS.md`, `Depoimentos/depoimentos.json` |

Os outros fluxos, com os passos que param:

| Fluxo | Passos que exigem skill | Skills |
|---|---|---|
| `produzir-bumps` | `entregavel-bumps`, `capas-bumps` | `gerador-orderbumps-mvt`, `arsenal-de-mockups`, `pacote-codex` |
| `completar-entregavel`, `produzir-bonus` | o preâmbulo inteiro (toda imagem do fluxo) | `pacote-codex` |
| `produzir-criativos`, `revisar-criativo` | o preâmbulo inteiro | `criativo-video-perfeito` |
| `projetar-upsell` | preâmbulo e os 10 passos da pesquisa, até `motor-json` | `projetar-micro-saas`, `decidir-micro-saas`, `apps` |
| `construir-idioma`, `levar-idioma`, `completar-entregavel-idioma`, `produzir-bonus-idioma` | os mesmos passos dos fluxos em português, mais os de idioma | as quatro da tabela abaixo, conforme o idioma do ticket |
| `refazer-bumps`, `refazer-mockups` | `bumps`, `pacote-mockups` | `gerador-orderbumps-mvt`, `arsenal-de-mockups` |

O `_exemplo.json` não é fluxo de produção: é o molde da forma de um fluxo, e as skills que ele cita
(`seletor-pilares-modelagem` entre elas) só valem se você usar esse molde.

Comece pelas que a primeira oferta atravessa — a tabela de cima, na ordem — e deixe para depois as de
idioma, de criativo e de upsell: ficar sem elas não impede a primeira oferta de sair.

## As quatro que chegam por variável

Nos fluxos de idioma o nome da skill não está escrito no prompt: ele vem de
`construcao/idiomas.py`, nas chaves `skill`, `skill_pagina` e `skill_entregavel` de cada idioma.
Trocar o nome lá troca a skill exigida, e é o único lugar a mudar:

| Idioma | `{skill}` | `{skill_pagina}` | `{skill_entregavel}` |
|---|---|---|---|
| pt | `levar-oferta-portugues` | `levar-oferta-portugues` | `levar-oferta-portugues` |
| es | `levar-oferta-latam` | `traduzir-oferta-latam` | `traduzir-entregavel-latam` |
| fr | `levar-oferta-frances` | `levar-oferta-frances` | `levar-oferta-frances` |
| en | `levar-oferta-ingles` | `levar-oferta-ingles` | `levar-oferta-ingles` |

## O que o kit NÃO traz, de propósito

- **As pastas de conteúdo das quatro skills de "método + conteúdo"** (a tabela do começo deste
  arquivo): `templates/` do `paginas-de-vendas`, `estilos/` do `entregaveis-vault`, o acervo de
  imagens do `arsenal-de-mockups` e `templates/` do `apps`. Elas nascem vazias e enchem com o que
  você baixar do site do arsenal ou ingerir.
- Nenhum nome de template está chumbado em prompt ou em código: o fluxo `pagina-html` carrega o
  template cujo nome você escolhe (entrada `template_pagina`) e, sem nome, manda listar o
  `INDEX.md` da skill de páginas e escolher.
- Os per-nicho: **glossário de nicho de nenhum idioma vem no pacote**. Ele é a SAÍDA da fase 1 do
  método (`references/pesquisa-vocabulario-*.md`), não o método — você gera o do seu nicho na
  primeira tradução. O glossário GERAL de cada idioma, que vale para toda oferta, vem.
- Qualquer oferta, nicho, persona, preço ou depoimento de exemplo que seja de alguém de verdade.
