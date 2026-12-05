# Modo EMISSÃO — gerar o prompt

> Lida no modo EMISSÃO: regime de layout, anatomia do prompt e o modelo alvo (ChatGPT).
> Texto movido do SKILL.md em 2026-12-04 (skill-pasta), sem alteração de conteúdo.

### Modo EMISSÃO — gerar o prompt

Quando o usuário pede uma folha nova.

1. Leia o `ESTILO.md` e o `PROMPT-BASE.md` do estilo pedido. Se o usuário chegou com a oferta e não com o estilo, escolha pela seção **Pré-recomendação de oferta** dos `ESTILO.md` (ou pela coluna *Encaixe de oferta* do `INDEX.md`) e diga qual escolheu e por quê
2. **Pergunte ao usuário o regime de layout da série** — ver abaixo. É decisão dele, não sua.
3. **Escolha os valores das dimensões rotativas** — paleta antes de tudo. Se for uma série, escolha uma diferente para cada peça e mantenha a tabela de controle
4. Preencha as lacunas com o nicho e o conteúdo específico
5. Entregue o prompt **fechado, pronto para colar** — nunca um molde com lacunas para o usuário preencher
6. Diga qual imagem de `refs/paginas/` ele deve anexar junto — a que carrega a paleta escolhida, porque a referência ancora a cor tanto quanto a estrutura

#### O regime de layout da série

A tabela invariante × rotativo diz o que **pode** rodar no estilo. Ela não diz o que **vai**
rodar nesta série — isso é decisão de produto, e é do usuário. Pergunte antes de emitir:

| Regime | O que acontece | Quando serve |
|---|---|---|
| **Layout único** | Todas as peças no mesmo arranjo. Roda só a paleta e o conteúdo. | Série curta, material de consulta onde a posição fixa é a função — o profissional acha o campo pelo lugar. É o caso do flashcard: os oito blocos ficam sempre nas mesmas posições, e mudar isso destrói o uso. |
| **Layout rotativo** | Roda também o arranjo dos blocos e a âncora, entre os N catalogados no `ESTILO.md`. | Série longa de leitura, onde repetição vira monotonia. É o caso dos mapas: cinco âncoras e quatro arranjos ao longo de 40 páginas. |

**Como rodar sem repetir vizinhos:** use contagens **coprimas**. Cinco âncoras × quatro
arranjos dá vinte combinações distintas; em 40 páginas cada uma aparece duas vezes e nenhuma
página vizinha repete a anterior.

**O regime não afeta a camada de identidade.** Cabeçalho, rodapé, grade e assinatura ficam
travados nos dois casos — é o que o leitor lê como coleção. O regime decide só a camada de
corpo, que é o que ele lê como variedade.

Se o usuário não disser, **o padrão vem da função de uso** declarada no `ESTILO.md`: peça de
consulta rápida → layout único; peça de leitura ou aula → layout rotativo. Mas diga qual você
assumiu, para ele poder trocar.

## Anatomia obrigatória do prompt emitido

Sempre nesta ordem, sem exceção:

1. **Bloco de âncora** — instrução ao modelo de usar a imagem anexada como referência de estilo, e o que exatamente replicar dela
2. **Bloco de estilo** — a especificação destilada do ESTILO.md, em prosa densa
3. **Bloco de conteúdo** — o que essa folha específica precisa dizer, com o texto exato entre aspas
4. **Bloco de restrições** — proporção, margens, idioma, e o que não inventar

## Modelo alvo: ChatGPT (GPT Image)

O vault é afinado para o ChatGPT. Consequências práticas que os prompts já embutem:

- **Formato de papel: bloco FORMATO próprio, com as três medidas.** Quando o entregável é uma folha — A4, carta, meia-folha — o prompt abre com um bloco `FORMATO` isolado, antes do `ESTILO`, que dá **centímetros, proporção e pixels na mesma frase**. As três medidas juntas funcionam; uma só não. Para A4 retrato:

  ```
  FORMATO
  Folha A4 em retrato: 21 cm de largura por 29,7 cm de altura, proporção 1:1,414,
  300 DPI — 2480 x 3508 pixels. A composição ocupa a folha A4 inteira.
  ```

  E a linha de dimensão se repete em dois outros pontos, sempre em papel e nunca em pixel de tela: na abertura do `ESTILO` (*"folha A4 retrato (21 x 29,7 cm)"*) e na primeira frase das `RESTRIÇÕES` (*"Gere em folha A4 retrato: 21 cm x 29,7 cm, proporção 1:1,414, 300 DPI (2480 x 3508 pixels)."*). Verificado em 07/09/2026: a folha sai em A4 correto.
  **Não escreva "1024x1536" em prompt de entregável de papel.** Ancorar no pixel de tela entrega 0,667 — 6% mais alto que A4 — e obriga recorte depois.
- **Instrução anti-reinterpretação.** O ChatGPT tende a "melhorar" o layout e enxugar blocos. Toda restrição termina com a ordem de manter a mesma quantidade de blocos e a mesma organização espacial da referência.
- **Uma imagem por mensagem.** Anexe a referência e cole o prompt inteiro abaixo dela, na mesma mensagem.
- **Refino por conversa.** Se a primeira saída errar um bloco, peça a correção pontual em vez de recolar o prompt — o ChatGPT mantém o contexto da imagem gerada.

Se um dia mudar de modelo, o que precisa ser reescrito é só o bloco de âncora e a linha de dimensão. O bloco de estilo e o de conteúdo são portáveis.
