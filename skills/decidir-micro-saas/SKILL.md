---
name: decidir-micro-saas
description: Decide qual micro-SaaS montar e de qual oferta de entrada (low ticket) ele vira upsell, olhando o portfólio inteiro do dono. Gera candidatos por 3 pilares (order bump validado com adesão ≥30%; dor mais urgente da persona achada por pesquisa profunda; ferramenta que a persona precisa, não tem e sabe que não tem), passa pelo filtro "um clique, um resultado", dá uma nota de 0 a 100 e decide entre CONSTRUIR, TESTAR COMO BUMP, GUARDAR ou DESCARTAR, com uma ficha da decisão. Use quando o usuário perguntar qual micro-SaaS fazer, qual upsell subir, qual bump virar sistema, quais dores da persona exploram ou pedir para validar uma ideia de sistema.
---

# Decidir qual micro-SaaS montar (e em qual oferta ele vira upsell)

**Posição no fluxo:**
- é a **primeira etapa** de um produto novo;
- a ficha da decisão vai para `projetar-micro-saas`, ou para a montagem de um bump de teste.

**Antes de tudo:** se você tiver a skill `orquestrar-agentes` instalada, carregue-a e siga a Fase 1 dela com os pré-requisitos abaixo. **Ela não vem neste kit**, e sem ela o equivalente é feito na mão: peça numa única mensagem todos os pré-requisitos da Fase 0, confira item por item e só comece quando a CHECAGEM 0 fechar.

**Não confundir:** esta skill decide para o **portfólio inteiro**. Ela não serve para caçar upsells de uma oferta só.

## O modelo de negócio (a base de tudo)

```
oferta de entrada (low ticket) ──► order bump ──► micro-SaaS como upsell
   ex.: +90 Cartilhas de Poda de Fruteiras  ex.: 40 planos de poda prontos  ex.: Pomarim
   ex.: Calendário do Apiário (PDF)         (ainda sem bump validado)       ex.: Colmeira
```

Um micro-SaaS só vende se a oferta de entrada tiver compradores. Por isso a decisão começa pelas ofertas, e não pelas ideias.

> **Os dois exemplos desta skill são fictícios.** Para não confundir exemplo com portfólio, toda a
> skill usa dois micro-SaaS inventados:
> - **Pomarim** — upsell da oferta de entrada "+90 Cartilhas de Poda de Fruteiras", cujo bump top 1
>   é "40 planos de poda prontos". O podador informa a espécie, a idade da planta e o que viu nela,
>   clica e recebe o plano de poda da quadra em PDF, pronto para entregar ao dono do pomar.
> - **Colmeira** — upsell da oferta de entrada "Calendário do Apiário (PDF)". O apicultor informa as
>   colmeias que revisou e a florada da região, clica e recebe o plano da safra, com o cenário de
>   dividir a colmeia comparado ao de deixar a colmeia produzir mel.
>
> Troque os dois pelos seus: nenhum exemplo aqui é instrução do que construir.

## O padrão de todo micro-SaaS: um clique, um resultado

O cliente preenche pouco, **clica** e **recebe o resultado pronto**: um laudo, um cálculo, um documento, um relatório.

**Não entra:** o que depende de o cliente estudar, configurar muita coisa, de uma pessoa do outro lado ou de uma comunidade. Isso pode virar curso, bump ou conteúdo, mas não micro-SaaS.

## Parâmetros (o dono pode mudar; os valores marcados "a validar" são provisórios)

| Parâmetro | Valor | Situação |
|---|---|---|
| `ADESAO_VALIDADA` | 30% (o normal é 35–40%) | **confirmado pelo dono** |
| `BUMPS_ANALISADOS` | top 1 e top 2 dos 3 bumps do checkout | **confirmado pelo dono** |
| `VOLUME_MINIMO` | vendas por dia da oferta de entrada | **a validar: perguntar ao dono** |
| `PEDIDOS_TESTE_BUMP` | 100 | a validar |
| `RITMO` | 1 CONSTRUIR + até 3 TESTAR COMO BUMP por rodada mensal | a validar |
| Pesos da nota | seção 4 | a validar |

---

## Fase 0: pré-requisitos (coletar e validar TODOS antes de começar)

### Do dono (numa única mensagem)

| # | Item | Por quê |
|---|---|---|
| 1 | Lista das ofertas ativas, com a persona, o mercado (BR/EN/LT) e as vendas por dia (média de 30 dias) | Passo 1 |
| 2 | Os 3 bumps de cada oferta, com a % de adesão de cada um. Pode vir do Dashboard, se ele tiver | Pilar 1 e cruzamento do Pilar 2 |
| 3 | A página de venda de cada oferta e a copy de cada bump | O que a oferta já promete e cobre |
| 4 | O material dos bumps top 1 e 2 (modelos, PDFs, planilhas) | Ver se dá para virar sistema |
| 5 | Os micro-SaaS que ele já tem, e para quais personas | Pergunta 5 do filtro |
| 6 | As perguntas do suporte e os comentários dos anúncios, por oferta | A fonte mais valiosa do Pilar 2: o comprador falando |
| 7 | Autorização para usar o Chrome logado no Instagram e no Facebook (grupos e comentários). Opcional | Pilar 2; sem ela, registrar "não acessado" |
| 8 | O `VOLUME_MINIMO` e os outros parâmetros "a validar", se ainda não respondidos | Passos 1 e 5 |

### Técnicos (verificar sozinho)

- WebSearch e WebFetch funcionando.
- `yt-dlp --version`. Se faltar, instale o binário oficial: `sudo curl -sL -o /usr/local/bin/yt-dlp https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp_linux && sudo chmod +x /usr/local/bin/yt-dlp` (nesta VPS o `pip3 --user` é barrado pelo PEP 668 e não há `python3-venv`). Comandos:
  - transcrição: `yt-dlp --write-auto-subs --sub-langs "pt.*,en.*,es.*" --skip-download -o "%(id)s" <url>`;
  - comentários: `yt-dlp --write-comments --skip-download -o "%(id)s" <url>`, que gera o `.info.json` com os comentários;
  - os vídeos mais vistos de um canal: `yt-dlp --flat-playlist --print "%(view_count)s %(id)s %(title)s" "<url do canal>/videos" | sort -rn | head -20`.
- `pdftotext -v`. Se faltar, `sudo apt-get install -y poppler-utils`.
- Pasta de trabalho `~/Downloads/decisao-micro-saas/rodada-<AAAA-MM>/`, com as subpastas `fontes/`, `vozes/` e `fichas/`.

**CHECAGEM 0:** os itens 1 a 5 e 8 estão respondidos; os itens 6 e 7 estão respondidos ou marcados "não tem"; as ferramentas respondem.

---

## Passo 1: portfólio

1. Monte a tabela:

| Oferta | Persona | Mercado | Vendas/dia | Bump 1 · adesão | Bump 2 · adesão | Bump 3 · adesão | Micro-SaaS existente |
|---|---|---|---|---|---|---|---|

2. **Corte:** ofertas abaixo de `VOLUME_MINIMO` saem desta rodada.
3. **Uma persona com várias ofertas:** junte numa linha só. O micro-SaaS pode virar upsell de todas.

**CHECAGEM 1:** toda oferta que ficou tem os 3 bumps com adesão.

---

## Passo 2: candidatos pelos 3 pilares

### Pilar 1: bump validado → micro-SaaS

Faça para cada oferta:

1. Ordene os 3 bumps pela adesão e fique com o top 1 e o top 2 que tiverem adesão ≥ `ADESAO_VALIDADA`.
2. Teste se o bump encaixa no padrão. Ele precisa entregar um **resultado pronto que muda de pessoa para pessoa**.
   - **Encaixa:** laudos, cenários, cálculos, documentos.
   - **Não encaixa:** um e-book de dicas, uma videoaula, um checklist igual para todos.
3. Escreva o candidato assim: "o cliente informa \<X\>, clica e recebe \<o resultado do bump, feito para o caso dele\>".
4. Todo candidato do Pilar 1 entra com **prova de pagamento = 5**.

### Pilar 2: a dor mais urgente da persona (pesquisa profunda)

**Para que serve:** achar a dor mais urgente da persona. O foco são as dores que **a oferta e os bumps deixaram passar**, para resolver no upsell.

**Antes de pesquisar, abra `references/fontes-da-dor.md`.** Ele indica onde cada tipo de persona fala, pergunta e reclama.

| Pesquisa rasa (não vale) | Pesquisa profunda (o padrão) |
|---|---|
| "O que seria bom para essa persona" | O que a persona **fala, pergunta e reclama**, com as palavras dela |
| Uma busca e opinião | **Pelo menos 3 tipos de fonte e 5 fontes independentes** para cada dor do top 3 |
| Dor descrita com palavras nossas | **Pelo menos 10 citações literais** por dor do top 3, cada uma com link |
| Ideias sem ordem | Dores **ranqueadas por urgência**, com a conta mostrada |
| Lacuna preenchida com suposição | O que não abriu fica escrito como **"não acessado"** |

1. **Monte o dossiê da persona** (`dossie-persona.md`) pela seção 1 de `references/fontes-da-dor.md`:
   - quem ela é e quanto ganha;
   - a rotina e as ferramentas;
   - o vocabulário;
   - os medos e os desejos;
   - em quem confia e o que já compra;
   - o momento atual da profissão.

   **Garimpe em tudo o que for fonte verdadeira e válida:**
   - busca na web;
   - portais da profissão;
   - notícias do último ano;
   - blogs e os comentários deles;
   - estudos e pesquisas;
   - os vídeos mais famosos do YouTube sobre os temas da persona, com transcrição e comentários. Os comentários costumam trazer o ouro: a dúvida com centenas de curtidas, o "eu também", a história com número.

   Aplique os critérios de validade da seção 3 do guia. O dossiê também serve à skill `projetar-micro-saas`.
2. **Classifique a persona** numa família da seção 4 do guia e monte o mapa da base dela, no mercado da oferta:
   - 5 a 10 influenciadores, com o tamanho da audiência;
   - 3 a 5 comunidades (grupos, fóruns, subreddits);
   - 3 a 5 blogs ou portais;
   - os conselhos e associações e as pesquisas deles sobre a profissão;
   - estudos e artigos sobre a rotina e o sofrimento da profissão;
   - os cursos e mentorias mais vendidos.
3. **Colete a voz da persona** em `vozes/`:
   - **YouTube:** os ~10 vídeos mais vistos de cada influenciador e os mais vistos da busca pelo tema. Guarde o título, a transcrição e pelo menos 200 comentários por vídeo. Para separar as perguntas e as queixas, use os comandos e o script da seção 2.4 do guia.
   - **Portais, notícias e blogs:** a dor do momento (lei nova, mudança de mercado) e as perguntas nos comentários.
   - **Comunidades:** os posts com mais respostas.
   - **Blogs:** as perguntas nos comentários.
   - **Estudos:** os números (quantos sentem a dor, quanto tempo ela toma, quanto custa).
   - **Cursos:** a promessa da página de venda e o preço.
   - **O suporte e os anúncios** da oferta.
4. **Agrupe as citações** em dores. Para cada dor, conte:
   - as menções;
   - as fontes independentes;
   - os tipos de fonte.
5. **Dê a nota de urgência**, de 0 a 5 em cada item:
   - **frequência;**
   - **consequência:** dinheiro, tempo, cliente, medo, vergonha, risco profissional;
   - **prazo:** precisa resolver hoje?
   - **já paga:** alguém cobra para aliviar e vende?

   **Urgência = soma (0 a 20).** Desempate pelo número de fontes independentes.
6. **Cruze com a oferta.** Marque cada dor como:
   - **passou batido**: é a prioridade;
   - **bump fraco**: abaixo de `ADESAO_VALIDADA`; anote qual bump e a %;
   - **bump validado**: já é Pilar 1, então sai daqui.
7. **Transforme em um clique.** Para as 5 dores mais urgentes, escreva a entrada e o resultado. A dor que não cabe em "um clique, um resultado" sai do pilar e vira sugestão de bump ou de conteúdo.
8. **Entregue o relatório de dores** (modelo abaixo). As 3 primeiras viram candidatas.

```
PERSONA: <quem>   MERCADO: <BR/EN/LT>   OFERTA: <nome>   BUMPS: <b1 x% · b2 y% · b3 z%>
FONTES USADAS: <n> fontes · <tipos>        NÃO ACESSADO: <o que não abriu e por quê>

# | DOR (palavras da persona) | URGÊNCIA (freq+cons+prazo+paga) | FONTES      | NA OFERTA?    | UM CLIQUE → RESULTADO
1 | "..."                     | 17 (5+4+4+4)                   | 9 / 4 tipos | passou batido | informa X → recebe Y

DOR 1, CITAÇÕES (mínimo 10, com link):
- "<frase literal>" (<fonte>, <link>)
PROVA DE PAGAMENTO: <quem cobra, quanto, se vende>
```

**Prova que vale no Pilar 2:** alguém já cobra para aliviar essa dor e vende. Dor sem ninguém cobrando é só reclamação, e por isso vai para o teste de bump.

### Pilar 3: ferramenta que falta

**Prioridade:** o que a persona **precisa**, **não tem** e **sabe que não tem**.

1. Monte o mapa das ferramentas que a persona usa hoje, por categoria:
   - gestão;
   - a ferramenta do trabalho principal;
   - financeiro e nota fiscal;
   - comunicação com o cliente;
   - estudo;
   - os **improvisos**: planilha, Word, WhatsApp, foto no celular.

   **Fontes:** as mesmas do Pilar 2, mais as avaliações de apps e sistemas da área (lojas de apps, Capterra, Reclame Aqui) e as pesquisas da profissão sobre uso de tecnologia.
2. Vira candidato quando:
   - a persona **precisa**;
   - **improvisa**;
   - **sabe** que falta;
   - no mercado dela **não existe** ferramenta feita para ela, ou a que existe é cara, genérica ou estrangeira.
3. **Prova que vale:** o improviso é generalizado e há um número. Exemplo: "só 26% usam algum software financeiro".

**CHECAGEM 2:**
- o dossiê da persona está pronto, com fonte em cada linha;
- cada oferta tem candidatos dos 3 pilares, ou o motivo de não ter;
- o Pilar 2 cumpre os mínimos de profundidade;
- toda citação tem link.

---

## Passo 3: filtro (um "não" elimina)

| # | Pergunta |
|---|---|
| 1 | **Um clique, um resultado?** O cliente preenche pouco, clica e recebe pronto, sem estudar, configurar muito ou depender de alguém do outro lado |
| 2 | A persona **sabe** que tem o problema? |
| 3 | Acontece **toda semana** ou mais? (produto de dor eventual tende a parar de vender) |
| 4 | Um dev monta a primeira versão **em semanas**, na mesma base (Next.js + Supabase)? |
| 5 | É **produto por si só**, e não uma função de um micro-SaaS que o dono já tem? Se for função, vai para a lista de melhorias daquele sistema |

**Elimina de cara:** o que depende de licença, lei ou conselho profissional que não dá para cumprir. Exemplo: o sistema "dar o diagnóstico".

---

## Passo 4: nota (0 a 100)

Cada critério recebe de 0 a 5 e é multiplicado pelo peso. Os pesos somam 20, então a nota máxima é 100.

| Critério | Peso | 1 = fraco | 5 = forte |
|---|---|---|---|
| Prova de pagamento | ×4 | ninguém cobra | bump top 1 ou 2 com ≥30%, ou serviço/curso caro que vende |
| Volume da oferta de entrada | ×3 | poucas vendas por dia | a oferta com mais vendas |
| Frequência | ×3 | uma vez por mês | todo atendimento ou todo dia |
| Intensidade (no Pilar 2, vem da urgência) | ×2 | incomoda | custa dinheiro, tempo ou gera medo |
| Espaço livre | ×3 | vários concorrentes bons e baratos | nada feito para essa persona nesse mercado |
| Facilidade de construir | ×2 | meses, integrações difíceis | semanas, reaproveita a base |
| Encaixe como upsell | ×3 | precisa explicar muito; outra persona | continuação natural da compra, ou a dor que a oferta deixou passar |

Mostre a conta de cada candidato: `prova 5×4 + volume 4×3 + …`.

---

## Passo 5: decisão

| Situação | Decisão | Próximo passo |
|---|---|---|
| Passou no filtro, nota ≥ 70 **e** prova ≥ 4 | **CONSTRUIR** | Skill `projetar-micro-saas` |
| Passou no filtro, nota ≥ 60 e prova ≤ 3 | **TESTAR COMO BUMP** | Montar o bump de teste |
| Passou no filtro, nota de 45 a 59 | **GUARDAR** | Volta na próxima rodada |
| Não passou no filtro, ou nota < 45 | **DESCARTAR** | Se for função de um sistema existente, vai para a lista de melhorias dele |

**Limite por rodada:** `RITMO`. Se mais de um candidato der CONSTRUIR, fica o de nota maior e os outros vão para GUARDAR.

### Teste de bump

1. Monte um bump que **entregue o resultado da dor de forma manual**: uma planilha, uma calculadora em PDF, um pacote de modelos.
2. Coloque o bump na oferta de entrada da persona, com preço de bump. Use a skill
   `gerador-orderbumps-mvt` deste kit para desenhar a oferta do bump e monte-o no painel do seu
   próprio gateway de pagamento.
3. Meça a adesão depois de `PEDIDOS_TESTE_BUMP` pedidos.
4. Leia o resultado:
   - **≥ 30%:** o candidato volta como Pilar 1 validado e vai para CONSTRUIR;
   - **< 15%:** descarta;
   - **15 a 30%:** ajuste a promessa uma vez e teste de novo.

---

## Passo 6: ficha da decisão

Uma ficha por candidato em CONSTRUIR ou TESTAR COMO BUMP, salva em `fichas/`:

```
MICRO-SAAS: <nome provisório>
DECISÃO: CONSTRUIR | TESTAR COMO BUMP
PILAR DE ORIGEM: 1 | 2 | 3   (se veio do 2 ou do 3: resultado do teste de bump)
PERSONA: <quem>              MERCADOS: BR / EN / LT
VAI SER UPSELL DE: <oferta de entrada>  (vendas por dia: <n>)
UM CLIQUE, UM RESULTADO: o cliente informa <X>, clica e recebe <Y>
PROVA: <bump X% | serviço Y cobra R$ Z | relatório de dores: urgência N, M fontes>
NA OFERTA HOJE: <passou batido | bump fraco X% | —>
CONCORRENTES NO MERCADO: <nomes e preços, ou "nenhum">
NOTA: <0–100>  (prova _ · volume _ · frequência _ · intensidade _ · espaço _ · facilidade _ · encaixe _)
O QUE O SISTEMA NUNCA FAZ: <limite legal ou ético>
PRÓXIMO PASSO: skill projetar-micro-saas  |  montar o bump <descrição>
```

## Passo 7: entrega ao dono

Numa mensagem, em linguagem simples:
- a decisão;
- o porquê, em 3 linhas;
- as fichas;
- os candidatos guardados ou descartados, com o motivo em uma linha;
- o que não deu para acessar.

**Pergunte só o que é decisão de negócio.** Registre na memória do projeto as decisões, com data.

**CHECAGEM FINAL:**
- no máximo 1 CONSTRUIR por rodada;
- toda decisão tem a conta da nota e a prova;
- o dono aprovou.

---

## Erros que já aconteceram (não repetir)

| Erro | Correção |
|---|---|
| A primeira versão caçou upsells de uma oferta só | A decisão olha o portfólio inteiro |
| A pesquisa da persona ficou rasa: páginas de venda e preços, sem a voz dela | Mínimos de profundidade do Pilar 2 e `fontes-da-dor.md` |
| Reddit e grupos de Facebook não abriram e a lacuna não foi dita | Registrar "não acessado" e pedir o Chrome logado na Fase 0 |
| Ideias que dependiam de alguém do outro lado (segunda opinião) ou de estudo (quiz) passaram como micro-SaaS | Pergunta 1 do filtro: um clique, um resultado |
| Função de um sistema existente proposta como produto novo (a tabela de épocas de poda, que já é uma aba do Pomarim) | Pergunta 5 do filtro |
| Produto de dor eventual (usado uma ou duas vezes por ano) deixa de vender | Pergunta 3 do filtro e peso ×3 da frequência |
| Construir sem prova de pagamento | Pilares 2 e 3 sem prova passam pelo teste de bump |
