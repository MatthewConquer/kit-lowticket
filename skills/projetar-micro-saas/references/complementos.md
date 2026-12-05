# Catálogo de complementos (ideias, não lista para copiar)

**Como usar:**
- Este catálogo serve para **gerar candidatos** na Fase 4. Cada candidato passa pelo filtro de 5 perguntas, e só entram **de 2 a 4** na v1.
- A coluna "Não faz sentido quando" vale tanto quanto a coluna "Faz sentido quando".
- Se a rotina da persona pedir algo que não está aqui, crie o complemento. O catálogo não limita.

**Os exemplos são fictícios**, os mesmos dois sistemas da `SKILL.md`, e servem só para mostrar a
forma do complemento:
- **Pomarim**: o podador informa a espécie, a idade da planta e o que viu nela, clica e recebe o
  plano de poda da quadra em PDF, pronto para entregar ao dono do pomar.
- **Colmeira**: o apicultor informa as colmeias que revisou e a florada da região, clica e recebe o
  plano da safra, com o cenário de dividir a colmeia comparado ao de deixar a colmeia produzir mel.

Nenhuma linha abaixo é instrução do que construir: o complemento entra pela rotina da **sua** persona.

## Pela rotina em volta do resultado

| Momento | Complemento | Faz sentido quando | Não faz sentido quando | Exemplo (fictício) |
|---|---|---|---|---|
| ANTES | **Carteira de clientes** (cadastro do cliente final, com histórico) | A persona atende vários clientes finais e volta a atendê-los; a norma pede identificar o cliente no documento | O resultado é para a própria persona; a norma ou a lei não permitem guardar o dado; o uso é único | Pomarim: carteira de pomares. Colmeira: carteira de apiários e de parceiros |
| ANTES | **Agenda** | O resultado nasce de um atendimento marcado com hora (consulta, visita, exame) | O trabalho não tem hora marcada, ou a persona já usa uma agenda da qual não vai sair (da empresa, da cooperativa) | Pomarim: a visita marcada abre o plano da quadra com um toque |
| ANTES | **Pedido ou entrada de dados pelo cliente final** (formulário ou link que o cliente preenche) | Boa parte dos dados de entrada é do cliente final e hoje chega pelo WhatsApp | A norma exige que a persona colete pessoalmente, ou os dados são sensíveis demais para um link | Colmeira: o parceiro da área manda por link o que floresceu no mês |
| DURANTE | **Atalhos do usuário** ("Meus modelos", frases salvas) | A persona repete as mesmas escolhas toda semana | Os casos são todos diferentes; o atalho viraria uma "conclusão pronta" que a norma proíbe | Pomarim: Meus Planos, sempre aplicados como pendentes |
| DURANTE | **Simulador / comparação de cenários** | O resultado depende de escolha entre caminhos e a persona precisa mostrar o efeito de cada um | Existe uma resposta só; o simulador viraria uma "recomendação" que a norma não permite | Colmeira: dividir a colmeia × deixar a colmeia produzir mel |
| DURANTE | **Parâmetros editáveis** (tabelas, valores de referência, preços) | O conteúdo do motor muda com o tempo ou é estimativa | O valor é fixo e oficial | Colmeira: preço do mel e calendário de floradas da região |
| DEPOIS | **Entrega ao cliente final** (WhatsApp com link seguro, e-mail com PDF) | O resultado vai para outra pessoa | O resultado fica só com a persona | Pomarim: envio do plano ao dono do pomar pelos dois canais |
| DEPOIS | **Marca do usuário no documento** (logo, dados, cores) | O resultado é entregue com o nome da persona | A norma proíbe marca no documento, ou ele é interno | O plano e o relatório saem com a logo de quem presta o serviço |
| DEPOIS | **Histórico e retorno com comparação** | O mesmo cliente final volta e a evolução importa | Atendimento único | Pomarim: a poda do ano seguinte puxa o plano anterior e compara |
| DEPOIS | **Lembretes e reativação** (avisar o cliente final que está na hora de voltar) | Existe um ciclo natural de retorno (revisão, renovação, prazo) | Não existe ciclo; o lembrete seria spam | Pomarim: aviso da próxima janela de poda por WhatsApp, com um toque |
| DEPOIS | **Painel / visão geral** (a situação da carteira num relance) | A persona acompanha muitos clientes finais ao mesmo tempo | Poucos clientes, ou um uso pontual | Pomarim: painel das quadras. Colmeira: painel dos apiários |
| DEPOIS | **Mapa / panorama do segmento** | A persona precisa explicar ao cliente final o contexto do setor dele | O resultado não depende de setor ou segmento | Colmeira: panorama da florada da região (não serviria no Pomarim) |
| DEPOIS | **Comunicação pronta** (mensagens e textos para enviar ao cliente final) | A persona precisa explicar o resultado e hoje escreve do zero | O resultado se explica sozinho | Colmeira: a mensagem que explica a safra ao parceiro da área |
| DEPOIS | **Imagens / anexos no documento** | O resultado é mais forte com prova visual | Não há imagem do trabalho | Pomarim: fotos da planta antes e depois, em página própria do plano |

## Sinais de que o complemento deve sair

- Ele precisa de configuração antes de servir para alguma coisa.
- Ele resolve outra dor, que é de outro produto.
- Ele faz o que só o profissional pode fazer.
- O dono já descartou algo parecido. No Pomarim foram: fechamento por propriedade, recibo, exportar a carteira, cartilhas dentro do plano e plano para outro podador.
- A única justificativa é "o outro sistema tem".
