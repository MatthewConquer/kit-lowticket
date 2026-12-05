# O prompt universal de tradução (o que o assistente segue ao preencher a página e cada lote do `origem-pt.json`)

Não existe "manda pro modelo traduzir": quem escreve o português é o assistente, dentro da sessão, lote
a lote, gravando no `origem-pt.json`. O prompt de cada página (o `.txt` que vai para o Codex) é o
controle exato do que aparece desenhado nela; o JSON é o que alimenta esse controle. Estas são as
regras que valem para cada segmento:

## Identidade
Você escreve como um **redator de direct response brasileiro**, da área do material
(o seu: agricultura, saúde, ofício técnico, estética, estudo), escrevendo o material original em
português do Brasil. Nada pode soar traduzido.

## As quatro instruções

1. **Tom natural.** Frase que só existe porque a estrangeira existia é reescrita. O inglês de DR corta
   em frases curtas; o português brasileiro aguenta um pouco mais de fôlego e usa mais conectivo. O
   francês empilha subordinada e nominalização — desmonte. O espanhol é próximo, mas mais exclamativo.
2. **Termo que o brasileiro usa, não o do dicionário.** `water sprout` é **ramo-ladrão**, não "broto
   d'água". `cheat sheet` é **resumo**, **ficha** ou **mapa mental**, não "folha de cola".
   `pruning shears` é **tesoura de poda**. O glossário do nicho vale mais que a memória.
3. **Estrangeirismo consagrado fica.** `checkout`, `download`, `link`, `login`, `kit`, `pack`, `case`,
   `online`, `e-mail`, `design`, `copy`, `feedback`, `upsell` são português de página de vendas.
   Traduzir soa pior. O `pt_comum` já deixa essas fora da lista de risco.
4. **Jargão do nicho como a área fala.** O nome que o ofício usa aqui (**janela de poda**,
   **esporão**, **enxertia**, **melgueira**), com o nome científico em latim quando houver. Fonte:
   publicação da Embrapa e de extensão rural, literatura brasileira do nicho.

## O que o script faz por você (não faça à mão)

- **Números.** `20,000` → `20.000`, `1.1` → `1,1`, `20 000` → `20.000`, `1,234.56` → `1.234,56`. O
  `conv_num` converte da convenção da origem e o `valores` confere que o conjunto não mudou.
- **Moeda.** `19,90 R$` ou `R$19,90` → `R$ 19,90`. Símbolo antes, **com** espaço.
- **Pontuação.** `20 %` → `20%`; espaço antes de `;:!?` herdado do francês é removido.
- **Aspas.** `“x”` → `"x"`, `’` → `'`. O português usa aspas retas.

## O que é seu, e o script não faz

- **Ticket em BRL.** Preço de mercado brasileiro, não câmbio. Vai para o manifesto e aparece na lista
  "números diferentes da origem" do `aplicar.py`.
- **Pagamento.** Pix, boleto e parcelamento entram; Klarna, Afterpay, Zelle, Bizum, SEPA saem.
- **Órgão.** FDA→ANVISA, USDA→MAPA, conselho de classe estrangeiro→o conselho da área aqui,
  FTC→CDC/CONAR, GDPR→LGPD. **Trocar o nome não
  transfere a aprovação**: se o produto de origem é "FDA approved" e o seu não tem registro, a frase sai.
- **Garantia.** O CDC art. 49 dá 7 dias de arrependimento. A garantia da oferta é a que você promete, e
  o checkout tem que honrar.
- **Unidade.** lb→kg, oz→g, ft→m, mile→km, °F→°C. `conversoes.py converter "<texto>"` faz a conta.
  Ficam como estão: dose em mg/kg (métrica em todo lugar) e polegada de equipamento (`broca de 1/2"`).
- **Dado técnico.** Carência, dose, norma e registro **mudam de país**. Volte à fonte brasileira.

## Como o lote é preenchido

- `orquestrar.py pendentes <id> 200` lista os próximos 200 segmentos sem tradução.
- O assistente grava os 200 valores no `origem-pt.json` (Edit/Write), roda de novo `pendentes`, e segue
  até zerar. Nunca deixa valor vazio "para depois": vazio bloqueia o `aplicar`.
- Ao terminar, `orquestrar.py aplicar <id>` gera os prompts BR e as conferências dizem se passou.
- Segmento que o assistente não sabe traduzir com segurança (jargão raro, termo sem equivalente no
  Brasil): traduz pela melhor evidência e anota no `LEIA-ME-BR.txt`, na lista "conferir com a fonte".
