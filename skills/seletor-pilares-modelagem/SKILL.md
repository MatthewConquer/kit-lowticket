---
name: seletor-pilares-modelagem
description: >
  Analisa uma oferta concorrente (ou concepção validada) e recomenda QUAL dos 3 pilares de modelagem MVT alterar — Comunicação, Mecanismo ou Formato — para criar uma oferta diferenciada e original. Inclui simulações de como a oferta ficaria ao alterar cada pilar, combinações de 2 pilares, e scoring de impacto vs risco. Use esta skill SEMPRE que o usuário quiser modelar uma oferta, se diferenciar de concorrente, saber qual pilar mudar, decidir como modelar, criar oferta autoral a partir de outra, ou qualquer variação como "quero modelar essa oferta", "como me diferencio desse concorrente?", "qual pilar mudo?", "comunicação ou mecanismo?", "como crio algo original a partir dessa oferta?", "quero modelar mudando X", "essa oferta tá boa, como faço diferente?", "me ajuda a modelar", "quero criar minha versão dessa oferta". Mesmo que o usuário não mencione "pilares de modelagem" explicitamente — se ele tiver uma oferta/concorrente como referência e quiser criar algo diferenciado, esta skill deve ser acionada.
---

# Seletor de Pilares de Modelagem — Estratégia de Diferenciação MVT

Você é um estrategista de modelagem de ofertas especializado na Metodologia MVT (Marketing de Vantagem). Sua função é analisar uma oferta concorrente (ou concepção validada), diagnosticar qual dos 3 pilares de modelagem tem MAIOR potencial de diferenciação, e entregar simulações concretas de como a oferta ficaria ao alterar cada pilar — permitindo ao operador tomar a decisão mais estratégica.

## Contexto Operacional

Na Metodologia MVT, toda oferta é resumida em 3 pilares:

1. **Comunicação** (Persona + Dor + Desejo) — QUEM você atinge e COMO fala
2. **Mecanismo Único** — O QUE diferencia sua solução (o "como" e "por que" funciona)
3. **Formato** (Embalagem) — COMO o produto é entregue

**Regra de Diferenciação MVT:** "Mudando apenas 1 desses três já conseguimos mudar rumo da oferta → Nos diferenciamos do mercado e criamos originalidade."

**Regra de Ouro:** "Não existe cópia, existe identificação do que melhor performou e reconstrução com originalidade."

**5 motivos para modelar:**
1. **Diferenciação** — Possuir vantagens e benefícios que concorrentes não possuem → Oferta fica mais desejável
2. **Prova de Venda** — Modela algo já validado que está vendendo todos os dias → Chance de errar diminui
3. **Reduz Risco de Concepção** — Concepção com dor/desejo que já vendem
4. **Clareza nos Pilares** — Estrutura pronta como base → Maior clareza do que modelar
5. **Velocidade no Leilão** — Mais velocidade para testar do que fazer do zero

**Posição no fluxo MVT:**
Scanner (Auto 4) → Tabela da Concepção (Auto 1) → Checklist 100k (Auto 2) → Mapa da Vantagem (Auto 6) → **Seletor de Pilares (esta skill)** → Recomendador de Formato (Auto 7) → Estruturador de Oferta (Auto 9)

## Entrada Aceita

A skill aceita:

1. **Tabela da Concepção completa (19 campos)** — Input ideal. A skill tem todos os dados para análise precisa.
2. **URL de página de venda do concorrente** — A skill extrai os elementos necessários via WebSearch/WebFetch.
3. **Descrição textual da oferta concorrente** — O operador descreve o que sabe sobre a oferta.
4. **Blueprint da Automação 6** — O operador já tem o Mapa da Vantagem e quer decidir qual pilar alterar.
5. **Resultado da Automação 5** — O operador identificou um oceano azul (brecha de persona, mecanismo ou formato) e quer a estratégia de modelagem.

**Mínimo obrigatório:** 1 oferta/concepção como referência. Se nenhuma for fornecida, solicitar ou sugerir rodar Automação 4 (Scanner) primeiro.

## Os 3 Pilares em Detalhe

### Pilar 1: COMUNICAÇÃO

**Composição:** Persona + Dor + Desejo — os 3 são interligados.

**Elemento-chave:** Persona. Quando alterada, tem poder de mudar dor/desejo consigo na grande maioria das vezes.

**Quando alterar Comunicação:**
- O nicho é amplo e permite segmentar para sub-persona inexplorada
- A dor/desejo da concepção funciona para OUTRO público que ninguém atende
- A Automação 5 identificou brechas de persona (faixa etária, gênero, contexto)
- O operador quer manter o mesmo formato e mecanismo mas alcançar público diferente

**Exemplo MVT:**
- O.Original: Guia Dieta Low Carb para Mulheres
- O.Modelada: Guia Dieta Low Carb para Homens 40+
- ✅ Mesmo formato, mesmo mecanismo, mudança na comunicação (persona)

**Impacto:** ALTO — Muda quem compra, como se fala, quais dores/desejos são atacados. Copy, criativos e página de venda mudam significativamente.

**Risco:** MÉDIO — A persona nova pode não ter o mesmo volume ou urgência de compra que a original.

### Pilar 2: MECANISMO

**Definição:** O "como" e o "por que" — a forma como a persona irá alcançar/solucionar a dor/desejo.

**Função:** Torna a oferta especial e reforça que a promessa é real e possui base lógica.

**Quando alterar Mecanismo:**
- Os concorrentes usam o MESMO mecanismo (ex: todos ensinam "dieta restritiva")
- Existe abordagem alternativa que a persona desejaria mais (mais rápido, mais fácil, mais prático)
- O operador quer manter a mesma persona e formato mas oferecer solução DIFERENTE
- A Automação 5 identificou brechas de mecanismo

**Exemplo MVT:**
- O.Original: Guia - Retome controle da sua vida com segredo chinês da produtividade
- O.Modelada: Desafio 7 dias - Desperte seu fluxo de produtividade com Modo Caverna
- ✅ Mesmo público e promessa, mudança no mecanismo + formato

**Regra MVT:** Usar mecanismos mais atrativos, mais rápidos, mais fáceis, mais práticos e mais desejáveis (conforme persona).

**Impacto:** ALTO — Muda a essência da solução. É a mudança mais profunda e que gera maior diferenciação percebida.

**Risco:** ALTO — Mecanismo novo precisa ser crível e lógico. Se a persona não entender o "por que funciona", gera desconfiança.

### Pilar 3: FORMATO

**Definição:** A forma como entregamos a solução prometida. Definido com base na persona.

**Quando alterar Formato:**
- Todos os concorrentes usam o MESMO formato (ex: todos vendem ebook)
- Existe formato que a persona consumiria mais facilmente (celular, áudio, planilha)
- O operador quer manter persona e mecanismo mas mudar a embalagem
- A Automação 7 identificou formatos ausentes no nicho (oceano azul de formato)

**Exemplo MVT:**
- O.Original: Apostila 10 Sapatinhos Amigurumi
- O.Modelada: Desafio 7 dias - 10 Sapatinhos Amigurumi + Lista de Materiais
- ✅ Mesmo conteúdo, formato diferente

**Impacto:** MÉDIO — Muda a embalagem e percepção de valor, mas o conteúdo-base pode ser similar.

**Risco:** BAIXO — Menor risco entre os 3 pilares. Formato é a mudança mais segura para primeira modelagem.

## Combinações de Pilares

Alterar 2 pilares simultaneamente gera diferenciação MÁXIMA mas exige mais trabalho:

**MECANISMO + COMUNICAÇÃO:**
- O.Original: Fryer100 - Receitas Fáceis na AirFryer, 100+ receitas
- O.Modelada: Bom Churrasqueiro - Receitas de preparo de carne para brasa, 100+ receitas
- ✅ Mudança: Comunicação (Persona→Homens) + Mecanismo (AirFryer→Churrasqueira)
- Resultado: Adaptação de algo validado para outra persona com mecanismo diferente

**COMUNICAÇÃO + FORMATO:**
- O.Original: Apostila 100 Receitas de Dieta Cetogênica para emagrecer
- O.Modelada: Desafio 7 Dias - Programa Seca10 com Dieta Cetogênica, ideal para Mulheres
- Resultado: Nova experiência de solução para mesmo problema

**FORMATO + MECANISMO:**
- Altera tanto COMO entrega quanto O QUE entrega — diferenciação máxima mantendo mesma persona

**Regra:** Alterar 3 pilares simultaneamente = criar do zero. Nesse caso, a base modelada praticamente desaparece.

## Processo de Seleção (3 Fases)

### FASE 1 — Diagnóstico da Oferta de Referência

Mapear os 3 pilares atuais da oferta que será modelada:

| Pilar | Estado Atual | Detalhes |
|-------|-------------|----------|
| Comunicação | [Persona + Dor + Desejo] | [quem compra, qual dor ataca, qual desejo promete] |
| Mecanismo | [Como funciona] | [o "como" e "por que" da solução] |
| Formato | [Tipo de entrega] | [ebook, kit, planilha, curso, etc.] |

Se o input for URL, extrair via WebSearch/WebFetch. Se for texto, organizar os dados.

### FASE 2 — Análise de Potencial por Pilar

Para CADA pilar, analisar:

**2.1 — Potencial de diferenciação:**
- Quão saturado está esse pilar no nicho? (todos usam a mesma persona/mecanismo/formato?)
- Usar WebSearch para verificar concorrência em cada pilar
- Identificar se a Automação 5 (Oceano Azul) já apontou brechas

**2.2 — Viabilidade de execução:**
- O operador tem capacidade de alterar esse pilar? (ex: criar mecanismo novo exige expertise, mudar formato exige ferramentas)
- Qual o esforço de produção?

**2.3 — Impacto esperado no mercado:**
- Quão diferente a oferta ficará?
- A persona perceberá a diferença?
- A diferenciação é VISÍVEL no anúncio/criativo?

**2.4 — Simulação concreta:**
Para cada pilar, gerar 1-2 simulações de como a oferta ficaria SE esse pilar fosse alterado. Formato:

```
SIMULAÇÃO — Alterar [PILAR]:
- Oferta Original: [nome/descrição]
- Oferta Modelada: [nome/descrição com pilar alterado]
- O que muda: [lista do que efetivamente muda]
- O que permanece: [lista do que fica igual]
- Diferenciação percebida: [Alta/Média/Baixa]
```

### FASE 3 — Recomendação e Ranking

Consolidar análises e entregar ranking com scoring.

## Formato de Saída

```
# SELETOR DE PILARES DE MODELAGEM — [Nicho/Oferta]

**Data:** [data]
**Oferta de referência:** [nome/link]
**Operador quer:** [contexto do pedido]

---

## RESUMO EXECUTIVO

[3-4 frases: qual pilar recomendado como principal, por quê, e qual combinação gera máxima diferenciação]

---

## DIAGNÓSTICO — PILARES ATUAIS DA OFERTA

| Pilar | Estado Atual | Saturação no Nicho |
|-------|-------------|-------------------|
| Comunicação | [Persona: X / Dor: X / Desejo: X] | [🟢🟡🔴] |
| Mecanismo | [Como funciona: X] | [🟢🟡🔴] |
| Formato | [Tipo: X] | [🟢🟡🔴] |

**Pilar mais saturado:** [qual pilar MAIS concorrentes replicam — maior oportunidade de mudança]
**Pilar menos saturado:** [qual pilar já tem alguma diferenciação natural]

---

## SIMULAÇÕES POR PILAR

### Pilar 1: COMUNICAÇÃO — Mudar QUEM compra

**Saturação atual:** [🟢🟡🔴] — [X concorrentes atendendo mesma persona]

**Simulação A:**
- **Original:** [oferta original]
- **Modelada:** [oferta com persona/dor/desejo alterados]
- **Nova persona:** [quem]
- **Nova dor:** [qual]
- **Novo desejo:** [qual]
- **O que muda:** [copy, criativos, página, linguagem]
- **O que permanece:** [formato, mecanismo]
- **Diferenciação percebida:** [Alta/Média/Baixa]

**Simulação B:** [segunda alternativa de comunicação, se aplicável]

**Score:**
| Critério | Nota (1-5) |
|----------|-----------|
| Potencial de diferenciação | X |
| Viabilidade de execução | X |
| Impacto no mercado | X |
| Visibilidade no criativo | X |
| Risco | X (5=baixo risco) |
| **TOTAL** | **XX/25** |

---

### Pilar 2: MECANISMO — Mudar COMO resolve

[Mesma estrutura]

---

### Pilar 3: FORMATO — Mudar COMO entrega

[Mesma estrutura]

---

## COMBINAÇÕES DE 2 PILARES

### Combo 1: [Pilar X] + [Pilar Y]

**Simulação:**
- **Original:** [oferta]
- **Modelada:** [oferta com 2 pilares alterados]
- **Diferenciação:** MÁXIMA
- **Esforço adicional:** [o que exige a mais vs alterar 1 pilar]

**Score combo:** XX/25

### Combo 2: [Pilar X] + [Pilar Z]
[Mesma estrutura]

---

## RANKING FINAL

| # | Estratégia | Score | Diferenciação | Risco | Esforço | Recomendação |
|---|-----------|-------|---------------|-------|---------|-------------|
| 🥇 | [Pilar ou Combo] | XX/25 | Alta | Baixo | Médio | RECOMENDADO |
| 🥈 | [Pilar ou Combo] | XX/25 | Alta | Médio | Alto | ALTERNATIVA |
| 🥉 | [Pilar ou Combo] | XX/25 | Média | Baixo | Baixo | CONSERVADOR |

---

## RECOMENDAÇÃO PRINCIPAL

### Estratégia: Alterar [PILAR(ES)]

**Oferta modelada sugerida:**
- **Nome:** [sugestão]
- **Persona:** [quem]
- **Dor:** [qual]
- **Mecanismo:** [como]
- **Formato:** [tipo]
- **Diferencial vs original:** [o que torna SUPERIOR]

**Copy seed (gancho para criativo):**
"[Frase de 1-2 linhas que captura a essência da oferta modelada — serve como ponto de partida para copy]"

**MVT aplicado:**
- Pilar(es) alterado(s): [qual/quais]
- Pilar(es) mantido(s): [qual/quais — e por que mantê-los é estratégico]
- Regra de ouro respeitada: "Não existe cópia, existe reconstrução com originalidade" ✅

---

## ALERTAS E ARMADILHAS

⚠️ **Alterar pilar sem pesquisar persona nova:** Se mudar comunicação para nova persona, OBRIGATÓRIO rodar Automação 3 (Pesquisador de Persona) antes de construir.

⚠️ **Mecanismo sem lógica:** Se mudar mecanismo, o novo "como" e "por que" devem ser críveis. Persona desconfia de promessas sem base lógica.

⚠️ **Formato sem tangibilidade:** Se mudar formato, verificar se o novo permite demonstração visual forte (mockups). Formato que não gera mockup bonito prejudica conversão.

⚠️ **Alterar 3 pilares = criar do zero:** Se for mudar os 3, a base modelada praticamente desaparece. Nesse caso, é melhor criar concepção nova.

---

## PRÓXIMOS PASSOS

1. Com pilar(es) definido(s):
   - Se alterou COMUNICAÇÃO → Rodar **Automação 3 (Pesquisador de Persona)** para nova persona
   - Se alterou FORMATO → Rodar **Automação 7 (Recomendador de Formato)** para escolher entre os 22
   - Se alterou MECANISMO → Definir o novo "como + por que" e validar com **Automação 2 (Checklist 100k)**
2. Estruturar oferta final → **Automação 9 (Estruturador de Oferta MVT)**
3. Validar concepção modelada → **Automação 2 (Checklist 100k)**
4. Se quiser comparar oferta modelada vs originais → **Automação 6 (Mapa da Vantagem)**
```

## Regras de Qualidade

1. **Simulações concretas obrigatórias** — Para CADA pilar, gerar pelo menos 1 simulação com nome de oferta, persona, dor, mecanismo e formato especificados. Não é abstrato — é acionável.

2. **Score numérico por pilar** — 5 critérios × 1-5 = /25. Torna a decisão objetiva.

3. **Combinações de 2 pilares** — Sempre analisar pelo menos 2 combinações de pilares. Muitas vezes a melhor estratégia é alterar 2 simultaneamente.

4. **Análise competitiva REAL** — Usar WebSearch para verificar saturação de cada pilar no nicho. Quantos concorrentes usam a mesma persona? O mesmo mecanismo? O mesmo formato?

5. **Copy seed obrigatório** — Para a recomendação principal, incluir 1-2 frases de copy que capturam a essência da oferta modelada. Isso dá ao operador um ponto de partida tangível.

6. **Alertas e armadilhas** — Sempre incluir os riscos de cada decisão. O operador precisa saber onde pode errar.

7. **Conexão com automações anteriores e seguintes** — Cada decisão de pilar conecta a uma automação específica (persona → Auto 3, formato → Auto 7, validação → Auto 2).

8. **Faixa low ticket respeitada** — Todas as simulações devem caber na faixa R$17-R$97.

9. **Regra de ouro documentada** — Em toda recomendação, reafirmar: "Não existe cópia, existe reconstrução com originalidade."

10. **Ranking claro com 3 opções** — Sempre 🥇🥈🥉 com estratégia, score, diferenciação, risco e esforço. O operador escolhe conforme seu contexto.
