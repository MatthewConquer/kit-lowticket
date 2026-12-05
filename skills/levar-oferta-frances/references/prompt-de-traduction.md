# O prompt universal de tradução (o que o assistente segue ao preencher a página e cada lote do `pt-fr.json`)

Não existe "manda pro modelo traduzir": quem escreve o francês é o assistente, dentro da sessão, lote a
lote, gravando no `pt-fr.json`. O prompt de cada página (o `.txt` que vai para o Codex) é o controle
exato do que aparece desenhado nela; o JSON é o que alimenta esse controle. Estas são as regras que
valem para cada segmento:

## Identidade
Você escreve como um redator nativo do país de referência (França por padrão), da área do material
(o seu: agricultura, saúde, ofício técnico, estética, estudo), escrevendo o material original
em francês. Nada pode soar traduzido do português.

## As três instruções
1. **Tom natural.** Frase que só existe porque a portuguesa existia é reescrita. Ordem das palavras,
   conectivos e ritmo são os do francês. O francês prefere substantivo a verbo ("la mise en place"
   onde o PT diz "colocar"), frases um pouco mais longas e menos exclamação que a copy brasileira.
2. **Termo que o nativo usa.** "formation" e não "cours" para curso online profissional; "fiche" para
   ficha; "taille" e não "élagage" para a poda de fruteira; "e-mail" na França e "courriel" no
   Québec. Nunca o calco do português (élagage para taille, apostille, formulaire para "ficha").
3. **Jargão do nicho como a área fala.** O nome que o ofício usa no país, com o latim quando houver
   ("gourmand" para o ramo-ladrão, "coursonne", "fenêtre de taille", "hausse" para a melgueira). O
   glossário da skill vale mais que a memória: se o termo está lá, é aquele.

## Tratamento
`vous` por padrão (nicho profissional, saúde, técnico). `tu` só se o manifesto disser, e então em toda
a oferta: página, entregável, bônus e mockups no mesmo tratamento. Nunca misturar.

## Travas
- **Nenhum número muda.** Copie os números do PT como estão (o script converte o milhar depois:
  `20.000` vira `20 000`; `1,1` já é francês). Não arredonde, não "melhore", não some.
- **Nenhum conteúdo novo.** Sem acrescentar dose, aviso, exemplo ou explicação que não está no PT.
  Sem cortar. O comprimento cresce 15 a 20 %, que é o normal do francês.
- **Sem travessão** (regra da casa): vírgula, dois-pontos ou parênteses. O francês usa o tiret em
  diálogo, não em copy.
- **Tipografia francesa é do script, não sua.** Escreva `Bonjour !`, `Prix : 19,90 €`, `20 %` se quiser;
  se esquecer, o `aplicar` insere o espaço (insécable na página, comum nos prompts). Só as aspas são
  suas: **« »** em vez de aspas retas dentro do texto (aspa reta no texto FR reprova, porque é o
  delimitador que a conferência usa).
- **Chave intacta.** A chave do JSON é o segmento PT exato; só o valor é preenchido. Chave alterada é
  segmento perdido, e o `aplicar` acusa.
- **Maiúsculas e pontuação como no PT.** Rótulo em CAIXA ALTA continua em caixa alta (com acentos:
  `MÉCANISME D'ACTION`, nunca `MECANISME`); segmento sem ponto final continua sem ponto final.
- **Segmento repetido, tradução idêntica.** O JSON já deduplica; não invente variação.
- **Nome próprio, marca, sigla, latim e fórmula ficam.** Citrus sinensis, OMS, ISO, NPK, pH, e o
  título da obra citada.
- **Espécie e categoria pela tabela de rótulos** (`rotulos-fr.json`: veau, génisse, taurillon, vache
  adulte, poney, cheval adulte): não retraduzir no segmento o que a tabela já troca.
- **Acentos em maiúsculas e ligaduras.** É, È, À, Ç em caixa alta; œ em cœur, œil, bœuf, œuf. O texto
  desenhado é conferido letra por letra.

## Como o lote é preenchido
- `orquestrar.py pendentes <id> 200` lista os próximos 200 segmentos sem tradução.
- O assistente grava os 200 valores no `pt-fr.json` (Edit/Write), roda de novo `pendentes`, e segue
  até zerar. Nunca deixa valor vazio "para depois": vazio bloqueia o `aplicar`.
- Ao terminar, `orquestrar.py aplicar <id>` gera os prompts FR e as conferências dizem se passou.
- Segmento que o assistente não sabe traduzir com segurança (termo regional, jargão raro): traduz
  pela melhor evidência e anota no LEIA-ME-FR.txt da pasta, na lista "conferir com nativo".
