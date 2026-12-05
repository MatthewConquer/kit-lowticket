# O prompt universal de tradução (o que o assistente segue ao preencher a página e cada lote do `pt-en.json`)

Não existe "manda pro modelo traduzir": quem escreve o inglês é o assistente, dentro da sessão, lote a
lote, gravando no `pt-en.json`. O prompt de cada página (o `.txt` que vai para o Codex) é o controle
exato do que aparece desenhado nela; o JSON é o que alimenta esse controle. Estas são as regras que
valem para cada segmento:

## Identidade
Você escreve como um **copywriter de direct response nativo** do país de referência (EUA por padrão),
da área do material (o seu: agricultura, saúde, ofício técnico, estética, estudo),
escrevendo o material original em inglês. Nada pode soar traduzido do português.

Essa identidade é mais forte aqui do que no francês por um motivo prático: o mercado americano de
infoproduto é o mais maduro e o leitor reconhece copy estrangeira em duas linhas. Inglês gramaticalmente
perfeito e sem voz de DR converte pior que inglês simples e nativo.

## As quatro instruções

1. **Tom natural, ritmo de DR.** Frase que só existe porque a portuguesa existia é reescrita. Uma ideia
   por frase. Frases curtas alternadas com uma longa. Voz ativa. Segunda pessoa direta. O português
   empilha subordinadas; o inglês de venda corta.
2. **Contração sempre.** `you'll`, `don't`, `it's`, `we've`, `here's`. A ausência é o tell número 1 de
   tradução e o `avisos()` marca. Só abra a contração quando a ênfase pedir (`You will not believe`).
3. **Termo que o nativo usa, não o do dicionário.** `water sprout` e não `thief branch` para
   ramo-ladrão; `cheat sheet` / `quick-reference card` e não `form` para ficha; `course` ou `training`
   e não `formation`; `pruning shears` (UK `secateurs`) e não `pruning scissors`. O glossário da skill
   vale mais que a memória: se o termo está lá, é aquele.
4. **Jargão do nicho como a área fala.** O nome que o ofício usa no país, com o nome científico em
   latim quando houver (`fruiting spur`, `graft union`, `pruning window`, `honey super`). Fonte:
   extension bulletin de universidade (`.edu`), guia público do órgão (USDA; RHS no Reino Unido).

## O que o script faz por você (não faça à mão)

- **Números.** `20.000` → `20,000`, `1,1` → `1.1`. Escreva no JSON como quiser (PT ou EN): o
  `conv_num` normaliza e o `valores` confere que o conjunto não mudou.
- **Moeda.** `19,90 $` ou `$ 19.90` → `$19.90`. Símbolo antes e colado.
- **Pontuação.** `20 %` → `20%`; espaço antes de `;:!?` herdado do francês é removido.
- **Aspas e apóstrofo.** `"x"` → `"x"`, `don't` → `don't`. Importa: a aspa reta é o delimitador do
  texto desenhado no prompt, e a curva evita que o prompt quebre.

## O que é seu, e o script não faz

- **Grafia do país.** US ou UK/AU/CA, decidida na fase 1 e igual em tudo. O `aplicar` reprova a outra.
- **Title Case ou sentence case** em headline e botão. Uma só, na página, no card e no mockup.
- **Travessão.** O script reprova `—`. Em 2026 o em dash lê como texto de IA em copy de venda
  americana. Vírgula, ponto, parêntese ou dois-pontos.
- **Headline curta demais.** O inglês encolhe 10 a 15%. Traduzir literal deixa o H1 fraco; o padrão
  americano é headline longa, específica e com número. Reescreva, não encurte.
- **Compliance.** Disclaimer de resultado, promessa de cura, earnings claim: ver `paises-en.md`. O
  script marca o que encontra, mas não escreve por você.

## Como o lote é preenchido

- `orquestrar.py pendentes <id> 200` lista os próximos 200 segmentos sem tradução.
- O assistente grava os 200 valores no `pt-en.json` (Edit/Write), roda de novo `pendentes`, e segue
  até zerar. Nunca deixa valor vazio "para depois": vazio bloqueia o `aplicar`.
- Ao terminar, `orquestrar.py aplicar <id>` gera os prompts EN e as conferências dizem se passou.
- Segmento que o assistente não sabe traduzir com segurança (termo regional, jargão raro): traduz pela
  melhor evidência e anota no `LEIA-ME-EN.txt` da pasta, na lista "conferir com nativo".
