---
name: tier-de-persona
description: Use when modeling a competitor's low ticket offer by swapping ONLY the persona (mechanism, format, composition and promise kept intact) and the user asks for "tier de persona", "tier A", "modelagem por comunicação", "lateralizar a persona", or the agent must produce up to 5 alternative personas for a concept extracted from a sales page.
---

# Tier de Persona

Modelagem por Comunicação: a oferta de origem fica **inteira** (mecanismo, formato, composição, promessa,
blocos do entregável, bônus, preço) e só a persona muda. O produto é um ranking de até **5 personas
Tier A**: volume igual ou maior que o da original **e** carente da mesma solução, com o mecanismo
transferindo sem adaptação de fundo. Não há Tier B nem C nesta operação, e não se pesquisa leilão.

**Todos os exemplos desta skill saem de um caso de demonstração, não de uma oferta sua.** O caso é o
**Atlas de Poda** — "+90 Cartilhas de Poda de Fruteiras", nicho Agro: manejo de pomar — e por este
método ele virou duas personas Tier A: **CAFEZAIS E RECEPA DE CAFÉ** e **ROSEIRAS E ORNAMENTAIS**.
Leia os exemplos como forma a copiar, e troque o conteúdo pela sua oferta de origem ao rodar.

## Entrada

As duas tabelas da oferta de origem (`extrator-tabela-concepcao`: 19 + 11 campos) já extraídas da
página real. Sem as tabelas, não rode: o método depende de saber exatamente o que o mecanismo é.

## Passo 1: congelar o que não muda

Escreva em uma linha cada:

- **Mecanismo**: o que a oferta entrega e como resolve (ex.: "cartilha visual de onde fazer cada corte
  em cada planta e em que época, para o pé produzir mais sem morrer de poda errada").
- **Slot da headline**: o pedaço que muda. Quase sempre é o que vem depois de "PARA". Copie a forma:
  se o original preenche o slot com **ocasião** ("na formação, na safra e na entressafra") e
  não com cargo, as personas novas também vão por ocasião; se preenche com **ofício** ("viveiristas"),
  vão por ofício; se com **objeto** ("fruteiras"), vão por objeto.

  **O slot já existe na headline de origem, e o que você faz com ele é trocar o VALOR.** Nunca
  acrescente ao público uma locução que o estreita. "Fruteiras" virou "cafezais" porque o valor do slot
  "objeto" saiu e outro entrou. O mesmo *Atlas de Poda* virou, numa tentativa ruim,
  "para estudantes de Agronomia" porque alguém grudou uma locução no fim: o produto sai idêntico e
  passa a vender para um quarto do público. Isso é perda por construção, não diferenciação.

  Se você não consegue apontar na headline de origem o pedaço que vai sair, **essa oferta não tem
  slot de persona**. Então não há modelagem por persona aqui: diga isso no `03-modelagens.md`, com o
  motivo, e proponha menos personas (ou nenhuma) em vez de recortes. O caminho dessa oferta é outra
  modelagem, por Mecanismo ou por Formato, que não é desta skill.
- **Composição e formato**: quantas páginas/mapas/fichas, como se consome, pagamento único ou não.
- **Blocos do entregável**: a lista de blocos ou seções (ex.: "época do corte, tipo de corte, formação
  da copa, condução dos ramos, pós-corte e cicatrização").
- **Bônus** da original, em uma linha cada.

## Passo 2: descobrir de onde vem o volume da original

"Volume igual" não é tamanho de mercado. É a **fórmula** que faz a original vender. Escreva-a:

- Atlas de Poda (a origem): volume = estabelecimentos com pomar × plantas que exigem corte por ano ×
  agudez do erro (o corte errado só aparece na safra seguinte, e aí não se desfaz) × vazio de material.
- Roseiras e ornamentais: volume = viveiros e jardineiros profissionais × vezes por ano que a MESMA
  planta é podada. O viveirista poda a mesma planta 6 vezes por ano contra 1 do pomar: ganha mesmo
  com base menor.
- Cafezais: volume = propriedades com café × ciclo de recepa e esqueletamento × tamanho do prejuízo
  (recepa errada tira a lavoura de produção por duas safras).

Sem essa fórmula, você compara populações erradas e escolhe persona bonita e pequena.

## Passo 3: derivar os filtros de transferência

A partir do mecanismo, escreva os **3 a 5 filtros** que uma persona precisa passar para o mecanismo
funcionar nela sem mexer no conteúdo. Exemplo do Atlas de Poda: (1) a planta exige corte periódico;
(2) o corte é irreversível e o erro só aparece na safra seguinte; (3) quem corta é executor prático
sem formação em agronomia; (4) existe conflito entre cortar pouco (planta improdutiva) e cortar demais
(planta perdida). Os filtros são específicos da oferta; não reutilize os de outra.

Para ofertas de **mapa de repertório de escolha** (o comprador escolhe um insumo e aplica num
substrato), some os sete testes do **critério de substrato**: ela decide o insumo · o insumo é
opaco antes do uso · o substrato varia · o substrato é legível · catálogo grande e crescente · ela
acredita que informação organizada resolve · e o par 3 + 4 é o motor. **Irredutibilidade**: se a
dúvida some com dez anos de ofício (limoeiro se poda sempre depois da colheita, e pronto), a dor tem
prazo de validade e a persona cai.

## Passo 4: levantar candidatas e cortar

Liste 8 a 12 candidatas rápidas, uma linha cada, e corte pelas quatro lâminas, nesta ordem:

1. **Contenção**: o público da candidata já está dentro do que a página de origem atende hoje? Fora.
   Não é modelagem, é recorte. Três perguntas decidem, e as três precisam de resposta escrita:
   *a origem já vende para essa pessoa como está?* · *o que separa essa candidata da origem é a mesma
   coisa que define o conteúdo do entregável, ou é cargo, curso e senioridade enquanto o conteúdo é
   assunto?* · *trocando para ela, quantas páginas do entregável mudam?* Se a resposta honesta da
   terceira for "o título, a capa e os exemplos", é recorte.
2. **Reprova em filtro**: fora.
3. **Volume menor que o da original por ordem de grandeza**: fora, mesmo com a dor mais aguda. No
   caso do Atlas, **bonsai** tinha a dor mais forte de todas — um corte errado mata dez anos de
   trabalho — e uma base cerca de 20 vezes menor que a do pomar; não escala.
4. **Semelhança de cena**: "também é gente que compra insumo e trabalha com a mão" não é filtro. É o
   erro que gerou três personas bonitas e frágeis seguidas.

A lâmina 1 é nova (07/11/2026) e nasceu de uma rodada ruim do próprio *Atlas de Poda*: quatro personas
Tier A que eram agrônomo, estudante de Agronomia, técnico agrícola e produtor familiar, todas já
atendidas pela página de origem, todas com as mesmas 90 cartilhas dentro. Repare no desenho delas: as
quatro headlines dividiam 89% da frase e mudavam só o rabo. **Quando duas candidatas suas só diferem
no fim da headline, elas são recortes uma da outra.** O valor do slot troca DENTRO da frase.

A persona é **camada de comportamento, não pessoa**: quatro ou cinco situações de vida se reconhecem
no mesmo texto (no cafezal: o dono que poda, o filho que assumiu o sítio, o diarista contratado para a
safra, o vizinho que copia o que deu certo). Escrever só o recorte profissional fecha a porta para o
segmento que costuma ser o maior.

## Passo 5: provar o volume com dado

Cada persona Tier A carrega um número: negócios abertos no segmento (CNAE, associação do setor),
pessoas na ocupação (IBGE, conselho profissional), matrículas (INEP), área plantada ou nº de
estabelecimentos (Censo Agropecuário/IBGE), frequência da ocasião. Regras:

- Número que você sabe com segurança: escreva a fonte e o ano.
- Número que você estima: marque **[aproximado]** ou **[estimativa, validar]**. Nunca apresente
  estimativa como dado; a correção do bonsai veio de uma estimativa "médio-alto" que eram 60 mil
  praticantes contra 1,3 milhão de estabelecimentos com pomar.
- Se o dado oficial não existe (o Censo não separa pomar comercial de pomar de subsistência), diga
  isso em uma **[ressalva]** e explique de onde veio a inferência.
- Compare sempre **na mesma unidade** da original (negócios com negócios, plantas com plantas,
  ocasiões por ano com ocasiões por ano).

## Passo 6: escrever cada persona (até 5, em ordem de preferência)

Para cada uma, exatamente estes campos:

- **Rank e nome**: "A1. CAFEZAIS E RECEPA DE CAFÉ", com "minha nº 1" e "minha nº 2" nas duas que você
  apostaria primeiro.
- **Headline**: o slot preenchido, mantendo o resto da headline original letra por letra.
- **Troca do slot**: qual é o slot (ofício, ocasião, objeto, assunto, tema), o valor que estava nele
  na origem e o valor que entra. Escrito assim, fica visível se você trocou o valor ou só estreitou o
  público; é o que a conferência do motor lê.
- **O que muda no entregável**: quais páginas, blocos ou fichas saem diferentes por causa dessa
  persona. "O título e os exemplos" não é resposta: é a confissão de que o produto é o mesmo.
- **Quem compra**: as 4 ou 5 situações de vida em volta do comportamento.
- **Por que o volume bate**: o número, a fonte, a fórmula do Passo 2 aplicada.
- **Por que a dor é igual ou mais forte**: a tensão que o mecanismo resolve, na vida dessa persona.
- **Como o mecanismo se traduz**: qual bloco sobe ou desce de importância ("pós-corte e cicatrização"
  é o quinto bloco no pomar e o argumento principal no cafezal), o que muda só de nome ("poda de
  formação" vira "recepa"). Se algo muda além do nome, declare: é a única persona que mexe no mecanismo.
- **Bônus natural**: onde a lista de bônus da original ganha força nessa persona (calendário de safra
  + tabela de adubação pós-corte + ficha de desinfecção da ferramenta) e qual bônus vira argumento
  central.
- **Ajuste de linguagem**: termos que trocam no corpo da copy e o que fica na headline para não perder
  a busca.
- **Ponto fraco**: sobreposição com a original ou com oferta já rodando, sazonalidade, dado frágil.
  Declarar o ponto fraco junto com a nota, nunca só as forças.

## Saída

1. `03-modelagens.md`: o critério (Passos 1 a 3 em meia página) e as personas do Passo 6, legíveis.
2. `modelagens.json`: lista com um objeto por persona e as chaves `n`, `rank`, `nome`, `headline`,
   `quem_compra`, `volume`, `dor`, `traducao_mecanismo`, `bonus_natural`, `ajuste_linguagem`,
   `ponto_fraco`, `vantagem` (uma frase: por que vender para ela e não para a original), `slot`,
   `valor_original`, `valor_novo` e `o_que_muda_no_entregavel`.

   As quatro últimas são conferidas pelo motor (`garimpo/conferir_modelagens.py`): persona sem elas,
   ou que ponha no slot o mesmo valor da origem, ou que só acrescente um qualificador, ou cuja
   headline divida o começo com a de outra persona, faz o passo rodar de novo com o motivo. Não é
   burocracia: é a trava contra o recorte.

## O que a skill não faz

- Não mexe no mecanismo, no formato nem no preço: isso é outra modelagem (por Mecanismo ou por
  Formato), fora daqui.
- Não pesquisa leilão nem Biblioteca da Meta.
- Não acessa a internet quando roda no garimpo: os números vêm do conhecimento do modelo, marcados;
  a validação com fonte acontece na construção, depois da aprovação.
