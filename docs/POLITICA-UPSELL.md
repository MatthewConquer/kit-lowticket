# Política dos upsells em app

O que já está decidido para **todo** upsell em app, para nenhuma rodada perguntar de novo.

Na primeira rodada de produção (Croquis de Moda, 10/11/2026) a fase devolveu 12 perguntas ao dono.
Relendo uma a uma por quem pode respondê-las, só 3 eram do produto: 5 eram política da casa, que
vale igual para todos os apps, 3 eram técnicas, que o agente decide, e 1 não era da fase (era
conserto da oferta de entrada). O problema não é o dono demorar a responder: é a fase mandar para
ele pergunta que não é dele. Com vários upsells por semana, isso multiplica.

## Como o fluxo usa este arquivo

O passo `concepcao` do fluxo `projetar-upsell` lê este arquivo antes de escrever a Parte 10.2 da
concepção, e classifica cada ponto em aberto em três:

- **política**: este arquivo responde. Vira uma linha `Decisão: ... [DECIDIDO] pela política POL-N`
  na parte do documento onde o assunto mora, e **nunca** aparece na Parte 10.2.
- **técnica**: não depende do negócio do dono (uma tela, um nome, um valor sem fonte). O agente
  decide, marca `[PROPOSTO]` e segue. O dono veta na validação se quiser.
- **produto**: muda o que o app é, para quem ele serve ou o que ele promete. Só estas sobem para a
  Parte 10.2, e são as únicas que o portão `validar-com-o-dono` põe na frente do dono.

Quando aparecer uma pergunta que **não é deste produto** e este arquivo ainda não responde, ela não
vira pergunta ao dono: vira proposta de política nova, na seção `### 10.4 Para a política` da
concepção. O dono decide uma vez, a política cresce, e a rodada seguinte já não pergunta. É isso
que faz o número de perguntas cair em vez de se repetir.

A marca entra sempre fechada (`[DECIDIDO]`, `[PROPOSTO]`, `[ABERTO]`) e a citação vem depois dela,
porque é assim que a conferência do passo reconhece a linha.

## O estado de cada item

- `[POLÍTICA DO DONO, <data>]`: ele decidiu, com a data.
- `[PROPOSTA DO CLAUDE, <data>]`: proposta minha, lida como política pelo fluxo até ele dizer outra
  coisa. Vale como decisão de desenho, **não** como escolha do dono: no documento gerado, a linha
  diz de onde veio.
- `[ABERTO, <data>]`: ninguém decidiu. O item tem uma resposta de desenho para o fluxo não travar,
  e continua subindo ao dono até ele responder. É o único status que não fecha nada.

---

### POL-1. Prazo de acesso ao app

**Status:** [POLÍTICA DO DONO, 11/11/2026]
**Responde à pergunta:** a página do app promete acesso vitalício ou um prazo escrito?
**Resposta:** **vitalício**, como nas outras ofertas da casa. A página do app pode dizer vitalício,
e a palavra não precisa de ressalva nem de prazo escrito ao lado.
**Por quê:** decisão do dono em 11/11/2026, sobre a proposta de 12 meses renováveis. O que isto
obriga, e quem constrói precisa saber: a promessa publicada vincula (CDC arts. 30 e 35), então o
acesso não tem data para acabar e o custo de manter o app no ar é nosso enquanto houver comprador
com acesso. Desligar o app depois é quebra do que a página prometeu, não escolha de produto.
**Consequência na copy:** o limite da Parte 9 das concepções que proibia "vitalício" até haver
decisão do dono está resolvido. "Vitalício" está liberado para a página do app.

### POL-2. Guarda, exportação e fim dos dados

**Status:** [POLÍTICA DO DONO, 11/11/2026]
**Responde à pergunta:** por quanto tempo o app guarda os documentos, o que o cliente leva embora e
quando os dados pessoais somem?
**Resposta:** cada versão emitida tem PDF para baixar, sempre. A exportação de tudo cabe num
clique, a qualquer momento, e continua disponível por **90 dias** depois do encerramento da conta.
Os dados pessoais de quem não é o cliente do app (a cliente da costureira, o tutor do animal) são
apagados ou anonimizados **5 anos** depois da última emissão. Conta parada por **24 meses** recebe
aviso antes de qualquer apagamento.
**Por quê:** os prazos de prova vão de 90 dias a 10 anos, dependendo do que se discute, e quem
precisa da prova é o cliente do app, não nós. 5 anos cobre a prova do serviço sem guardar para
sempre dado de terceiro que nunca comprou nada da gente. O concorrente que mais apareceu na
pesquisa (GestãoClick) dá 90 dias de exportação, e perder o trabalho ao cancelar é reclamação
registrada de concorrente (Tailornova).
**A confirmar com o advogado** (não trava a construção): se 5 anos é o prazo certo para o setor
daquele app, e a base legal de cada dado.

### POL-3. Preço único e o que ele cobre

**Status:** [POLÍTICA DO DONO, 11/11/2026]
**Responde à pergunta:** o pagamento único cobre quanto tempo de operação e de atualização?
**Resposta:** **tudo, para sempre**, porque o acesso é vitalício (POL-1). Pagamento único, sem
mensalidade, sem renovação, sem cobrança por atualização das regras do motor. Se um dia existir
cobrança nova, ela vale só para quem comprar depois do anúncio: ninguém que já comprou passa a
pagar.
**Por quê:** decisão do dono em 11/11/2026, junto com o POL-1. Para quem constrói, duas contas
saem daqui: o custo de infraestrutura por comprador é permanente e entra no preço do app, e
qualquer funcionalidade que crie custo por uso (envio de e-mail, armazenamento sem teto, chamada
de IA) precisa de limite declarado na página, porque não há mensalidade para cobri-la.

### POL-4. Preço de insumo informado pelo cliente

**Status:** [ABERTO, 11/11/2026]
**Responde à pergunta:** a partir de quantos dias o app avisa que o preço está velho?
**Resposta:** o app mostra **sempre** a data ao lado do preço, e a partir de **60 dias** marca
como antigo e pede confirmação. Nunca bloqueia por causa disso. Vale como desenho provisório,
porque o status acima é [ABERTO]: ninguém decidiu ainda.
**Por que continua aberta:** em 11/11/2026 o dono respondeu "não teremos isso, venderemos como
vitalício". Vitalício é o POL-1 e o POL-3, e este item não é sobre o preço do app: é sobre o preço
do material que o cliente do app digita (o metro do tecido, o zíper) ficar velho dentro do sistema
dele. Como as duas leituras levam a apps diferentes, a resposta não foi gravada como decisão. A
pergunta é: o app marca preço de insumo antigo, ou não marca nada?
**Por quê:** nenhuma fonte dá esse prazo, e por isso ele não pode ser apresentado como dado. A data
ao lado do preço é o que resolve de verdade, porque quem sabe se o preço mudou é quem compra. Os 60
dias são escolha nossa, declarada como escolha nossa no documento e na tela.

### POL-5. O app nunca emite orçamento

**Status:** [POLÍTICA DO DONO, 11/11/2026]
**Responde à pergunta:** o app gera o orçamento que o CDC art. 40 pede?
**Resposta:** **não**. Os nossos apps produzem documento técnico (a ficha, o laudo, a lista), e a
própria peça diz, escrito, que não é orçamento. Nada no app, na página de venda ou no termo chama
aquilo de orçamento, de aprovação de pedido ou de contrato.
**Por quê:** orçamento exige mão de obra, forma de pagamento, datas e validade de 10 dias, que são
dados do negócio do cliente e não saem do nosso motor. Documento técnico virando orçamento por
engano é o risco mais caro que a pesquisa achou, com caso real: sem orçamento, valeu o preço que a
cliente alegou. Quem quiser orçamento usa o nosso documento como anexo do dele.

---

## O que não é política, e por isso não entra aqui

- **Pergunta de produto:** o que o app faz, para quem, o que entra na v1. Muda a cada oferta e é do
  dono. Exemplo da primeira rodada: calcular a quantidade de aviamento ou listar com o padrão do
  modelo.
- **Pergunta técnica:** quantas abas tem a v1, o nome do app, um valor sem fonte. O agente decide e
  marca `[PROPOSTO]`.
- **Conserto de outra coisa:** divergência de garantia, preço ou depoimento na página da oferta de
  entrada. Vira ticket próprio, não pergunta da fase.
