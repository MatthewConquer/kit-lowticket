# Modelo do documento de concepção

Copie este modelo para `{PASTA}/CONCEPCAO-{PRODUTO}.md` e preencha. Cada decisão leva uma marca:
- **[DECIDIDO]**: o dono aprovou; anote a data;
- **[PROPOSTO]**: sugestão nossa, ainda sem resposta do dono;
- **[ABERTO]**: falta informação ou decisão.

De onde sai cada parte: as partes 1 e 2 da Fase 1; a parte 3 da Fase 2; as partes 4 e 5 da Fase 3;
a parte 6 da Fase 4; as partes 7 a 10 da Fase 5. Parte sem conteúdo fica escrita como **[ABERTO]**,
nunca apagada: o documento é a lista do que ainda falta decidir.

---

```markdown
# CONCEPÇÃO: {PRODUTO}

Versão · data · mercados da v1

## Parte 1. O sistema em uma página
- Frase do sistema: "O <persona> informa <X>, clica e recebe <Y> pronto para <uso>."
- Persona · oferta de entrada · pilar de origem (1, 2 ou 3) · a prova (da ficha da decisão).
- Hoje: <passos> em <tempo>. Com o sistema: <toques> em <tempo>.
- O sistema NUNCA: <as 3 linhas mais importantes da fronteira>.

## Parte 2. A promessa e a oferta
- A promessa literal: o título, os bullets e as garantias da página e do bump.
- Onde o resultado do sistema aparece na promessa.
- Coerência: o que a oferta de entrada diz que o sistema não pode contradizer.

## Parte 3. Pesquisa do domínio (resumo; o completo fica em pesquisa-dominio.md)
### 3.1 Normas e regras, por mercado
| Regra | Fonte (como foi lida) | Efeito no sistema |
### 3.2 Como a persona faz hoje (o passo a passo e onde dói)
### 3.3 Referência técnica do conteúdo (de onde vem cada frase e número)
### 3.4 Concorrentes
| Nome | Mercado | Campos/cliques | O que entrega | Preço | Reclamações |
### 3.5 Riscos e o que precisa de confirmação de um profissional ou advogado
### 3.6 Lacunas: o que a norma exige e o material do bump não tem

## Parte 4. O motor
### 4.1 Entradas
| Informação | Classe S/C/P | De onde vem / como é perguntada |
### 4.2 Árvore de decisão (o fluxo em toques)
### 4.3 Estados e bloqueios (o que impede a emissão e a mensagem ao usuário)
### 4.4 Saída: a estrutura do documento, os campos obrigatórios, a marca, os formatos, a entrega, a imutabilidade
### 4.5 Conteúdo como dado: o catálogo, as fontes e como cresce sem mexer na tela
### 4.6 Três casos testados no papel (a entrada e o resultado completo de cada um)

## Parte 5. A fronteira: o que o sistema NUNCA faz
| Nunca | Motivo | Fonte |

## Parte 6. Complementos
### 6.1 Rotina da persona em volta do resultado (antes, durante, depois)
### 6.2 Escolhidos para a v1 (de 2 a 4)
| Aba | O que faz | Momento da rotina | Ligação com o núcleo | Dado guardado e regra |
### 6.3 Para a v2 e descartados
| Candidato | Por quê (qual pergunta do filtro falhou, ou a nota) |

## Parte 7. Telas da v1
- A navegação lateral, em ordem: o núcleo primeiro.
- Cada tela: o que mostra à primeira vista e qual é a ação principal.

## Parte 8. Modelo de dados inicial
- As entidades e os campos. Os obrigatórios pela norma marcados com (N).

## Parte 9. Regras do projeto (vão para o CLAUDE.md do sistema)
1. ...
- Limites da copy: o que a página de venda e o sistema não podem dizer.

## Parte 10. Decisões
### 10.1 Decididas pelo dono (com data)
### 10.2 Perguntas abertas ao dono (só as de negócio)
### 10.3 O que falta verificar (com quem)
```
