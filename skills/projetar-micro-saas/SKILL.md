---
name: projetar-micro-saas
description: Define O QUE um micro-SaaS de upsell precisa ter, depois que a decisão de qual micro-SaaS montar já foi tomada (veio de um bump validado, de uma dor da persona ou de uma ferramenta que falta). Parte da promessa da oferta e faz uma pesquisa profunda do domínio (normas e regras da profissão, como a persona faz hoje, fontes de referência, concorrentes). Desenha o motor como uma sequência lógica de decisões, com pouca informação de entrada e o resultado pronto num clique, dentro da norma. Escolhe as abas complementares que dão valor (carteira, agenda, envio, histórico etc.) pela necessidade real da persona, e entrega o documento de concepção que alimenta a construção. Use quando o usuário disser que já decidiu o micro-SaaS e quer saber o que ele deve ter, pedir a concepção, o escopo, as funcionalidades, as abas ou o PRD de um sistema novo, ou pedir para pesquisar as normas e o fluxo do resultado que o sistema entrega.
---

# Projetar o micro-SaaS (o que o sistema tem que ter)

**Posição no fluxo:**
- vem **depois da decisão** (skill `decidir-micro-saas`, que entrega a ficha da decisão e o dossiê da persona);
- vem **antes da construção do sistema** (a etapa de código, que não vem neste kit). O documento de
  concepção desta skill é o que essa etapa consome: o documento de contexto, o escopo da v1 e o
  material de domínio. Quem for construir sem uma skill própria para isso usa o documento como
  briefing único do projeto.

**Antes de tudo:** se você tiver a skill `orquestrar-agentes` instalada, carregue-a e siga a Fase 1 dela com os pré-requisitos abaixo. **Ela não vem neste kit**, e sem ela o equivalente é feito na mão: peça numa única mensagem todos os pré-requisitos da Fase 0, confira item por item e só comece quando a CHECAGEM 0 fechar.

**Variáveis:**
- `{PRODUTO}`: nome provisório do micro-SaaS.
- `{PERSONA}`: quem usa. Exemplo: podador que atende pomares pequenos de terceiros.
- `{MERCADOS}`: BR, EN, LT ou mais de um.
- `{PASTA}`: onde fica o trabalho. Exemplo: `~/Downloads/concepcao-{produto}/`. Se o projeto do sistema já existir, use `{projeto}/docs/`.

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

---

## Os 7 princípios (o dono definiu; valem para toda decisão desta skill)

1. **A promessa manda.** O núcleo do sistema entrega o que a promessa da oferta (ou do bump) vende. Se uma função não ajuda a cumprir a promessa, ela não é núcleo.
2. **Um clique, um resultado.** O cliente informa pouco, clica e recebe o resultado pronto. **Ele não monta: ele recebe feito.**
3. **Prático, nunca robusto.** O mínimo de campos, de telas e de passos. Na dúvida entre "mais completo" e "mais rápido", vence o mais rápido.
4. **Dentro da norma.** O resultado pode ser entregue ao cliente final (o dono da propriedade, o parceiro, a empresa) sem ferir regra da profissão, lei ou conselho. A norma define o que é obrigatório e o que é proibido.
5. **Sequência lógica de decisões.** O resultado sai de um motor de regras previsível: a mesma entrada sempre gera o mesmo resultado. O conteúdo (frases, tabelas, valores de referência, modelos) é **dado com fonte**, não texto inventado nem preso no código.
6. **Complementos que dão valor, escolhidos pela persona.** Além do núcleo, o sistema tem algumas abas que aumentam o valor da oferta. Elas são escolhidas pela rotina real da persona, **nunca copiadas** de um sistema que já existe só porque ele as tem.
7. **Honestidade.** Estimativa é estimativa, sugestão é sugestão, e o que só o profissional pode decidir fica com ele. O "feito para você" para exatamente no limite da norma.

> **Como os princípios 2 e 4 convivem:** o sistema faz **todo** o trabalho que a norma deixa ele fazer. Sobram para o cliente só as decisões que, por norma ou por fato, só ele pode tomar, cada uma reduzida a um toque. No Pomarim:
> - o podador marca o que viu, planta a planta, porque o corte é decisão dele e não dá para desfazer;
> - o sistema escreve o plano inteiro, confere os campos obrigatórios do documento de serviço, monta o PDF e envia ao dono do pomar.

---

## Fase 0: pré-requisitos (coletar e validar TODOS antes de começar)

### Do dono (numa única mensagem)

| # | Item | Por quê |
|---|---|---|
| 1 | A **ficha da decisão**: pilar de origem, persona, oferta de entrada, "um clique, um resultado" | Ponto de partida; sem ela, pare e rode a skill `decidir-micro-saas` antes |
| 2 | A **página de venda** da oferta de entrada e a **copy do bump** (link ou arquivo) | A promessa, palavra por palavra |
| 3 | O **material do bump ou da oferta** que vira sistema: modelos, PDFs, planilhas, cartilhas | É o conteúdo de partida do motor. Exemplo: os 40 modelos de plano de poda do bump do Pomarim |
| 4 | O **relatório de dores** e o **dossiê da persona** (`dossie-persona.md`), se a decisão os produziu | As palavras, a rotina e a urgência da persona; se faltar o dossiê, ele é montado na Fase 2B |
| 5 | Os **mercados** da v1 (BR, EN, LT) | A norma muda por país |
| 6 | **Regras fixas** do dono para este produto. Exemplo: "o sistema nunca decide o corte no lugar do profissional" | Restrições que não se reabrem |
| 7 | **Forma de venda**: pagamento único ou assinatura | Interfere na guarda de dados (ver Fase 2) |
| 8 | **Perguntas do suporte** e comentários dos anúncios da oferta, se tiver | A voz do comprador real |

### Técnicos (verificar sozinho)

- WebSearch e WebFetch funcionando.
- `yt-dlp --version`. Se faltar, instale o binário oficial: `sudo curl -sL -o /usr/local/bin/yt-dlp https://github.com/yt-dlp/yt-dlp/releases/latest/download/yt-dlp_linux && sudo chmod +x /usr/local/bin/yt-dlp` (nesta VPS o `pip3 --user` é barrado pelo PEP 668 e não há `python3-venv`). Serve para baixar a transcrição e os comentários de vídeos-aula e tutoriais. Os comandos e o script de comentários estão em `decidir-micro-saas/references/fontes-da-dor.md`, seção 2.4.
- `pdftotext -v`, para ler as normas e os PDFs originais. Se faltar, `sudo apt-get install -y poppler-utils`.
- `{PASTA}` criada, com as subpastas `fontes/` (cópia de cada norma ou artigo baixado) e `rascunhos/`.

**CHECAGEM 0:** os 8 itens estão respondidos ou marcados "não tem", e as ferramentas respondem.

---

## Fase 1: da promessa ao resultado

1. **Copie a promessa literal** da página de venda e do bump. Inclua o título, a promessa principal, os bullets do que entrega e as garantias.
2. **Defina o resultado** numa linha para cada pergunta:
   - **O que é:** laudo, cálculo, documento, relatório, mensagem, plano.
   - **Quem recebe:** a própria persona, ou um cliente final dela.
   - **Em que formato:** PDF, tela, mensagem de WhatsApp, e-mail, arquivo.
   - **Para que serve depois:** entregar, assinar, arquivar, decidir, cobrar.
3. **Escreva a frase do sistema:**
   > "O \<persona\> informa \<pouca coisa\>, clica e recebe \<resultado\> pronto para \<uso\>."
4. **Meça o processo de hoje**, o que o sistema substitui:
   - os passos;
   - o tempo;
   - as ferramentas e os improvisos (Word, planilha, WhatsApp).

   Fonte: o material do bump (como o cliente usa hoje), vídeos-tutoriais e o relatório de dores. **Meta da v1:** o mesmo resultado com, no mínimo, metade do tempo e dos passos.

**CHECAGEM 1:**
- a frase do sistema cabe em uma linha;
- o resultado aparece na promessa da oferta.

Se o resultado não está na promessa, pare: o sistema está resolvendo outra coisa.

---

## Fase 2: pesquisa profunda do domínio

**Antes de pesquisar, abra os dois guias de fontes:**
- `references/fontes-do-dominio.md`: onde buscar as normas e o conteúdo técnico conforme a profissão da persona. Médico, engenheiro e pedreiro têm fontes diferentes;
- `decidir-micro-saas/references/fontes-da-dor.md`: como garimpar a persona e a rotina dela (busca na web, portais, notícias, blogs, YouTube com comentários, comunidades).

**Nada de pesquisa rasa.** Toda fonte verdadeira e válida sobre o resultado e sobre a persona entra:
- busca na web;
- portais oficiais e da profissão;
- notícias do último ano;
- blogs técnicos;
- estudos e artigos;
- livros de referência;
- manuais;
- vídeos-aula famosos do YouTube, na transcrição e nos comentários. Os comentários mostram onde o profissional erra ou trava, e isso vira bloqueio, aviso ou valor padrão no sistema.

Objetivo: entender **tudo o que envolve o resultado** antes de desenhar uma tela. Pesquise os 5 temas abaixo, em cada mercado da v1.

| # | Tema | O que descobrir | Onde buscar |
|---|---|---|---|
| A | **Normas e regras** | campos obrigatórios do documento; o que é proibido (propaganda, assinatura sem preenchimento, prometer resultado); quem pode emitir e assinar; guarda e prazo de arquivo; dados pessoais (LGPD no BR, GDPR na Europa); regras da plataforma de venda | camada 1 de `fontes-do-dominio.md` para a família da persona: conselho (resoluções e código de ética), lei, órgão regulador, norma técnica; notícias de mudança de norma; **ler o texto original** e salvar em `fontes/` |
| B | **Como a persona faz hoje** | o passo a passo real, o tempo, onde erra, o que repete toda vez, o que copia e cola | o dossiê da persona; os vídeos-aula mais vistos (a transcrição mostra a sequência; os comentários, as travas); blogs e portais da profissão; cursos; o material do bump; o suporte |
| C | **Referência técnica do conteúdo** | de onde vem cada frase, número, tabela ou regra que o motor usa | camadas 2 e 3 de `fontes-do-dominio.md`: diretrizes, consensos, livros-texto, artigos (PubMed, SciELO, Google Scholar), normas técnicas, tabelas oficiais, manuais de fabricante; cada item com fonte |
| D | **Concorrentes** | quantos campos pedem; quantos cliques até o resultado; o que entregam e o preço; do que os usuários reclamam | sites, vídeos de demonstração, teste grátis, avaliações em lojas e grupos |
| E | **Riscos do resultado** | o que pode sair errado e prejudicar o cliente final; quem responde por isso; o que a copy não pode prometer | normas (A), casos de processo ou reclamação, termos de uso de concorrentes |

**Regras da pesquisa:**
- **Profundidade mínima:**
  - em A, o texto original de cada norma citada;
  - em C, uma fonte para **cada** frase, número ou regra do conteúdo;
  - em B, pelo menos 3 vídeos-aula entre os mais vistos, com transcrição e comentários lidos, e mais 3 fontes de outro tipo (blog, portal, curso, suporte);
  - em D, pelo menos 3 concorrentes.
- Marque como cada fonte foi lida: **"lido no original"** ou **"lido por resumo"**. O que não abriu fica escrito como **"não acessado"**.
- **Isto não é parecer jurídico.** Não encontrar uma norma não prova que ela não existe. Anote o que precisa de confirmação de um profissional da área ou de um advogado.
- **Cruze a norma com o material do bump.** O que a norma exige e o bump não tem é **lacuna**, e o sistema precisa cobrir. Exemplo do Pomarim: a ficha do bump não trazia a identificação da propriedade nem o nome de quem assina o serviço, e o documento de serviço exige os dois.
- **Cruze a norma com a forma de venda.** Exemplo: guardar o documento por 5 anos não combina com pagamento único sem prazo de acesso. Anote para o dono decidir.
- **Mercado fora do Brasil:** a regra do Brasil não vale lá. Sem pesquisa do país, marque "a pesquisar" e não invente.

**Entrega da fase:** `{PASTA}/pesquisa-dominio.md`, com:
- uma seção por tema (A a E);
- a tabela de registro da seção 3 de `fontes-do-dominio.md`: cada item do resultado com a fonte, a camada, como foi lida, a versão e o efeito no sistema.

**CHECAGEM 2:**
- toda regra do tema A tem fonte e efeito no sistema;
- todo conteúdo do tema C tem fonte;
- as lacunas e as perguntas ao dono estão listadas.

---

## Fase 3: o motor (sequência lógica de decisões)

1. **Liste cada pedaço do resultado.** Para cada campo, frase ou número, anote de onde ele vem.
2. **Classifique cada informação de entrada** em uma de três classes:

   | Classe | O que é | O que o sistema faz |
   |---|---|---|
   | **S: o sistema já sabe** | dado do perfil, do cadastro, do histórico, da última vez | preenche sozinho |
   | **C: o sistema calcula** | sai de outras informações ou de uma regra com fonte | calcula sozinho e mostra |
   | **P: só a pessoa sabe**, ou a norma exige que ela decida | o que ela observou, escolheu ou assina | pergunta, com o menor esforço possível |

   **Objetivo:** reduzir ao máximo a classe P. Tudo o que pode virar S ou C, vira.
3. **Desenhe cada pergunta P como um toque:**
   - botões de escolha, nunca texto livre como caminho principal (o texto livre fica como "observação" opcional);
   - um valor padrão sensato, quando a norma permitir;
   - lembrar a escolha da última vez;
   - atalhos do próprio usuário. Exemplo: "Meus planos" no Pomarim.
4. **Monte a árvore de decisão:**
   - a ordem das perguntas;
   - o que cada resposta abre ou fecha;
   - os estados de cada item (exemplo: Normal / Alterado / Limitado / Não avaliado);
   - os **bloqueios**: campo obrigatório pela norma, ou item sem resposta que geraria resultado falso. O sistema **não emite** e diz o que falta.

   Desenhe em texto, no mesmo formato do fluxo do Pomarim:
   ```
   1. CADASTRO   busca ou cria (S)
   2. TIPO       A | B | C | D (P, 1 toque)
   3. ITENS      tudo numa tela: [opção] [opção] [opção] (P, 1 toque cada)
   4. DETALHE    só se "alterado": marcar atributo + medida (P)
   5. EMITIR     confere obrigatórios → resultado pronto → entrega
   ```
5. **Defina a saída:**
   - a estrutura do documento e os campos obrigatórios pela norma;
   - de quem é a marca no documento: a do usuário; a nossa só quando a norma permite;
   - os formatos;
   - a entrega ao cliente final;
   - se o documento muda depois de emitido. Se a norma pedir integridade: congelar ao emitir e corrigir só por adendo.
6. **Escreva a fronteira:** a lista "o sistema NUNCA" (decidir pelo profissional, sugerir conclusão, prometer número oficial, deixar sair item não avaliado como normal…). Cada linha precisa de motivo e fonte.
7. **Sem IA no núcleo da v1**, por padrão: regras dão resultado previsível, sem custo por uso e auditável. Se a IA entrar depois, só reescreve o que o usuário digitou.
8. **Conte os toques.** Exemplo: uma quadra inteira no Pomarim = cerca de 12 toques numa tela só. Compare com o processo de hoje (Fase 1, passo 4).
9. **Teste no papel com 3 casos reais**, tirados do material do bump ou da pesquisa:
   - um caso simples;
   - um caso com alteração;
   - um caso no limite (item não avaliado, dado faltando).

   Para cada caso, percorra a árvore e escreva o resultado que sairia.

**Entrega da fase:** a seção "Motor" do documento de concepção, com:
- a tabela S/C/P;
- a árvore;
- os bloqueios;
- a saída;
- a fronteira;
- os 3 casos.

**CHECAGEM 3:**
- nenhum resultado dos 3 casos fere a norma da Fase 2;
- nenhum item sem resposta sai como se tivesse sido avaliado;
- a classe P tem o menor número possível de perguntas;
- o número de toques bate a meta da Fase 1.

---

## Fase 4: complementos (as abas que dão valor além do núcleo)

O núcleo resolve a dor. Os complementos fazem a oferta valer mais e trazem o cliente de volta. **Nenhum complemento é obrigatório:** cada um entra porque a rotina da persona pede, e por nenhum outro motivo.

1. **Desenhe a rotina em volta do resultado.** Para cada momento, anote o que a persona faz, com que frequência e com que ferramenta:
   - **ANTES de precisar do resultado:** marcar, receber o pedido, cadastrar o cliente, juntar dados;
   - **DURANTE:** o núcleo;
   - **DEPOIS:** entregar, explicar ao cliente final, arquivar, acompanhar, cobrar, repetir, comparar com a vez anterior, lembrar o cliente de voltar.
2. **Gere os candidatos** pelos momentos da rotina. Consulte `references/complementos.md` como **catálogo de ideias, não como lista para copiar**. Cada tipo de complemento lá diz quando faz sentido e quando não faz.
3. **Passe cada candidato pelo filtro.** Um "não" elimina:

   | # | Pergunta |
   |---|---|
   | 1 | Está **ligado ao resultado principal**: alimenta o núcleo ou usa o que ele produz? |
   | 2 | A persona faz isso **toda semana ou mais**, de verdade, segundo a pesquisa da Fase 2B? |
   | 3 | Mantém o padrão **um clique**: funciona sem configurar e serve mesmo vazio? |
   | 4 | **Não fere a norma**: guardar esse dado é permitido, e a função não faz o que só o profissional pode fazer? |
   | 5 | **Não canibaliza** outro produto do dono (outro bump, outra oferta, outro micro-SaaS)? |

4. **Dê uma nota a quem passou**, de 1 a 5 em cada critério:
   - **valor percebido:** dá para mostrar num print ou vídeo da página de upsell?
   - **frequência de uso;**
   - **facilidade de construir:** a base já tem algo parecido?
5. **Escolha de 2 a 4 complementos para a v1**, pela nota. O resto vai para a lista da v2, com o motivo.
6. **Para cada complemento escolhido, escreva:**
   - o nome da aba, na linguagem da persona;
   - o que faz, numa frase;
   - qual momento da rotina ele cobre;
   - a ligação com o núcleo;
   - o dado que guarda e a regra que se aplica.
7. **Liste também os descartados**, com o motivo. O dono decide se algum volta.

**Infraestrutura não conta como complemento.** Login, admin, feedback, novidades, demonstração e a marca do usuário já vêm da base do sistema, na etapa de construção.

**CHECAGEM 4:**
- cada complemento escolhido tem uma justificativa que **cita a rotina desta persona**;
- "o Pomarim tem" ou "a Colmeira tem" não aparece como motivo;
- são no máximo 4.

---

## Fase 5: escopo da v1 e documento de concepção

1. Monte `{PASTA}/CONCEPCAO-{PRODUTO}.md` pelo modelo em `references/modelo-concepcao.md`. Marque cada decisão como **[DECIDIDO]**, **[PROPOSTO]** ou **[ABERTO]**.
2. **Telas da v1:**
   - a lista de telas;
   - a navegação lateral, com o núcleo em primeiro e os complementos depois;
   - o que cada tela mostra à primeira vista, só com a ação principal visível e o resto num menu.
3. **Modelo de dados inicial:** as entidades e os campos. Os campos obrigatórios pela norma ficam marcados.
4. **Regras do projeto:** de 5 a 8 regras curtas para o `CLAUDE.md` do sistema. Saem dos princípios, da fronteira e das normas. Exemplo do Pomarim: "O podador decide o corte, o sistema só escreve o plano."
5. **Limites da copy:** o que a página de venda e o sistema **não podem dizer** pela norma.
   - Se o dono quiser um nome que fere a regra, proponha outro e deixe a decisão com ele. Exemplo: "Poda Pronta" virou "Modelos de Plano de Poda".
   - Confira a coerência com a oferta de entrada. Se a oferta diz "não substitui o profissional", o sistema não pode prometer o contrário.

**CHECAGEM 5:**
- o documento tem as 10 partes do modelo;
- toda regra tem fonte;
- toda decisão está marcada.

---

## Fase 6: validação com o dono

1. **Apresente em linguagem simples, numa mensagem só:**
   - a frase do sistema;
   - o fluxo em toques;
   - **um exemplo do resultado pronto**, preenchido com um caso realista (não só a estrutura);
   - os complementos escolhidos e os descartados, cada um com o motivo em uma linha;
   - os riscos e o que precisa de confirmação de um profissional ou advogado.
2. **Pergunte só o que é decisão de negócio**, em lista numerada. Tudo o que é técnico, você decide e informa.
3. Registre as respostas no documento: [PROPOSTO] vira [DECIDIDO] e anota a data.
4. Grave na memória do projeto:
   - as decisões do dono, com data;
   - o caminho do documento;
   - o próximo passo.
5. **Passe para a construção do sistema** (a etapa de código, fora deste kit), usando o documento de concepção como o briefing único: o documento de contexto, o escopo da v1 e o material de domínio.

**CHECAGEM 6:** o dono aprovou a frase do sistema, o fluxo e os complementos da v1.

---

## Erros que já aconteceram (não repetir)

| Erro | Correção |
|---|---|
| Função que começa pela conclusão: "plano pronto por espécie" preenchia cortes que ninguém viu na planta | O motor começa pelo que a pessoa observou. A conclusão é dela |
| Item sem resposta podia sair como "normal" | Tudo começa como "não avaliado" e sai assim; o campo obrigatório vazio bloqueia a emissão |
| Ficha do bump sem campos que a norma exige (identificação da propriedade, quem assina o serviço) | Cruzar a norma com o material do bump na Fase 2 |
| Frase do conteúdo sem fonte | Sem fonte não entra; quando não há frase segura, o motor bloqueia até o usuário escolher |
| Número que muda cravado no código (o preço do mel e a diária da mão de obra, na Colmeira) | Estimativa fica em configuração editável e é apresentada como estimativa |
| Sistema dizendo se a planta está "no ponto" de poda | Só o profissional interpreta; o sistema registra |
| Nome ou copy que a norma proíbe ("poda pronta") | Propor um nome alternativo e o dono decide |
| Produto de dor eventual (usado poucas vezes por ano) parou de vender | A frequência do núcleo e dos complementos vem da pesquisa, não da suposição |
| Complementos fora do núcleo propostos e depois descartados pelo dono (fechamento por propriedade, recibo, exportar carteira, plano para outro podador) | Filtro da Fase 4 e no máximo 4 complementos; construir só depois da aprovação |
| Pagamento único somado à guarda obrigatória de 5 anos | Cruzar norma × forma de venda na Fase 2 e levar ao dono |
| Pixel de anúncio dentro do sistema podia capturar dados de formulário | Pixel só nas páginas de venda, nunca no sistema |
| Copiar as abas de outro produto do dono (carteira, panorama da região) sem a persona precisar | Todo complemento justificado pela rotina desta persona |
| Pesquisa rasa: páginas de venda e opinião, sem a voz da persona nem a norma original | Os dois guias de fontes, os mínimos de profundidade e o registro de "não acessado" |
