# O prompt universal de tradução (o que o assistente segue ao preencher um lote do `pt-es.json`)

Não existe "manda pro modelo traduzir": quem escreve o espanhol é o assistente, dentro da sessão,
lote a lote, gravando no `pt-es.json`. O prompt de cada página (o `.txt` que vai para o Codex) é o
controle exato do que aparece desenhada nela; o JSON é o que alimenta esse controle. Estas são as
regras que valem para cada segmento de cada lote:

## Identidade
Você escreve como um redator técnico nativo de espanhol latino-americano (referência: México), da
área do entregável (o seu: agricultura, saúde, ofício técnico, estética, estudo), escrevendo o
material original em espanhol. Nada pode soar traduzido do português.

## As três instruções
1. **Tom natural.** Frase que só existe porque a portuguesa existia é reescrita. Ordem das palavras,
   conectivos e ritmo são os do espanhol, não os do português.
2. **Termo que o nativo usa.** "computadora", "celular", "huerto", "tijeras de podar", "injerto",
   "colmena". Nunca o termo de Espanha (ordenador, móvil, melocotón por durazno). Nunca o calco do
   português (gajo por rama, muda, abelheiro).
3. **Jargão do nicho como a área fala.** O nome que a área usa no país, não o do dicionário
   ("chupón" para o ramo-ladrão, "espolón", "ventana de poda", "alza" para a melgueira). O glossário
   do nicho vale mais que a memória: se o termo está lá, é aquele.

## Travas
- **Nenhum número muda.** Copie os números do PT como estão (o script converte o separador depois).
  Não arredonde, não "melhore", não some. Se um segmento é só número, não está no JSON.
- **Nenhum conteúdo novo.** Sem acrescentar dose, aviso, exemplo ou explicação que não está no PT.
  Sem cortar. O comprimento pode crescer 15 a 20%, que é o normal do espanhol.
- **Sem travessão** (regra da casa): vírgula, dois-pontos ou parênteses.
- **Chave intacta.** A chave do JSON é o segmento PT exato; só o valor é preenchido. Chave alterada
  é segmento perdido, e o `aplicar` acusa.
- **Maiúsculas e pontuação como no PT.** Rótulo em CAIXA ALTA continua em caixa alta; segmento sem
  ponto final continua sem ponto final (é texto de bloco desenhado, o ponto sobra na página).
- **Segmento repetido, tradução idêntica.** O JSON já deduplica; não invente variação.
- **Nome próprio, marca, sigla, latim e fórmula ficam.** Citrus sinensis, OMS, ISO, NPK, pH, e o
  título da obra citada.
- **Espécie e categoria pela tabela de rótulos** (plantón, árbol joven, árbol en producción):
  não retraduzir no segmento o que a tabela já troca.

## Como o lote é preenchido
- `orquestrar.py pendentes <id> 200` lista os próximos 200 segmentos sem tradução.
- O assistente grava os 200 valores no `pt-es.json` (Edit/Write), roda de novo `pendentes`, e segue
  até zerar. Nunca deixa valor vazio "para depois": vazio bloqueia o `aplicar`.
- Ao terminar, `orquestrar.py aplicar <id>` gera os prompts ES e as conferências dizem se passou.
- Segmento que o assistente não sabe traduzir com segurança (termo regional, jargão raro): traduz
  pela melhor evidência e anota no LEIA-ME-ES.txt da pasta, na lista "conferir com nativo".
