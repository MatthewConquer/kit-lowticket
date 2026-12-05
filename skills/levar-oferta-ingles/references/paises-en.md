# O que muda por país de referência

"Inglês" não é um lugar só. O inglês da página é o padrão escrito calibrado num país âncora: é ele que
decide a moeda, a grafia, o formato da data, o órgão que dá autoridade, a frase de compliance que
precisa estar no rodapé e as 4 ou 5 palavras que marcam a página como local. Padrão desta skill:
**Estados Unidos** (`--pais US`). O manifesto guarda a escolha.

| | EUA (padrão) | Reino Unido | Austrália | Canadá |
|---|---|---|---|---|
| `lang` | en-US | en-GB | en-AU | en-CA |
| Tratamento | **you**, contrações obrigatórias (`you'll`, `don't`) | you, contrações, registro um pouco mais contido | you, contrações, informal | you, contrações |
| Moeda | USD, `$19.90` (símbolo antes, colado) | GBP, `£19.90` | AUD, `A$19.90` (ou `$19.90` dentro do país) | CAD, `C$19.90` |
| Decimal / milhar | `1.1` / `20,000` | igual | igual | igual |
| Percentual | `20%` (colado) | `20%` | `20%` | `20%` |
| Data | **MM/DD/YYYY** | DD/MM/YYYY | DD/MM/YYYY | YYYY-MM-DD (oficial) |
| Grafia | color, center, organize, catalog, defense, license (subst.), enrollment, math, aluminum, gray, traveled | colour, centre, organise, catalogue, defence, licence (subst.), enrolment, maths, aluminium, grey, travelled | colour, centre, organise, **program** (não programme), enrol, maths, jewellery | **colour, centre** (britânico) **+ organize, aluminum, tire** (americano) |
| Medidas | imperial: lb, oz, ft, in, mile, °F, gallon | métrico oficial, imperial no dia a dia (stone, pint, mile) | métrico | métrico |
| Autoridade do insumo agrícola | **EPA**, USDA, FDA | **DEFRA**, HSE | **APVMA** | **Health Canada PMRA**, CFIA |
| Serviço público de extensão | **USDA Extension** e land-grant universities | **RHS**, AHDB | state **DPI** | provincial agriculture ministry |
| Guia técnico oficial | **extension bulletin**, fact sheet | **RHS advice profile** | **DPI note** | factsheet |
| Janela de poda | **pruning window**, dormant season | **pruning season** | pruning window | pruning window |
| Checkout usual | Stripe, PayPal, Apple Pay; "4 interest-free payments" (Klarna, Afterpay, Affirm) | Stripe, PayPal, Klarna | Stripe, PayPal, **Afterpay**, Zip | Stripe, PayPal, Interac |
| Imposto no preço | preço SEM imposto (sales tax entra no checkout) | preço **COM VAT** (o britânico espera o valor final) | preço **COM GST** | preço sem imposto |
| Direito autoral | 17 U.S.C. §106 | **CDPA 1988** | Copyright Act 1968 | Copyright Act R.S.C. 1985, c. C-42 |
| Órgão que regula o anúncio | **FTC** (Endorsement Guides) | **ASA / CAP Code** | **ACCC** | Competition Bureau |
| Marca a página como local | `$`, ZIP code, "nationwide", state | `£`, "post code", "the NHS", "across the UK" | `$`, "across Australia", GST | bilíngue obrigatório no Québec |

Os scripts escrevem os números na convenção inglesa (ponto decimal, milhar com vírgula) para os quatro
países — não há diferença entre eles nesse ponto, ao contrário do francês. O que difere e reprova é a
**grafia** (`en_comum.PAISES[<pais>]["regional"]`) e a **moeda** (`moeda_errada`).

## Compliance: a parte que não existe em português

Esta é a diferença de fundo entre traduzir para o inglês e traduzir para o francês ou o espanhol. Nos
EUA o anúncio e a página são fiscalizados por um órgão que já multou infoproduto, e a política do Meta
para o mercado americano é mais dura. Uma página que no Brasil passa sem nada, lá precisa de:

- **Disclaimer de resultado.** Depoimento e número de faturamento exigem a frase de que o resultado
  não é típico, visível perto da prova — não só no rodapé. `"Results not typical. Individual results
  will vary."` A FTC atualizou as Endorsement Guides em 2023 e o disclaimer "clear and conspicuous"
  é requisito, não gentileza.
- **Depoimento tem que ser real e verificável.** Depoimento inventado é infração direta. Os
  depoimentos da página PT **não atravessam**: nome, foto e print em português não passam. Entram na
  lista de pendências, não na tradução.
- **Nada de promessa de cura, diagnóstico ou tratamento** se a oferta toca saúde. Nos EUA isso puxa
  FDA junto com FTC.
- **Earnings claim** em oferta de negócio/renda: precisa de base documentada. Sem base, tira o número.
- **"Guarantee" é contrato.** Se a página diz 30-day money-back, o checkout tem que honrar. Não é a
  garantia legal de 7 dias do CDC — nos EUA não existe direito de arrependimento federal para
  infoproduto, a garantia é só a que você promete.
- Reino Unido: o **CAP Code** proíbe "free" quando há custo, e exige substanciação de superlativo
  ("the best", "the only"). Austrália: a **ACCC** trata promessa não cumprida como conduta enganosa.

Nada disso é tradução; é adaptação, e mora no `LEIA-ME-EN.txt` como lista do que falta antes de subir
tráfego. A skill marca o que encontrar, mas **não escreve o disclaimer por você** e não substitui
advogado do país.

## O idioma encolhe

Inglês traduzido do português fica **10 a 15% mais curto** — o oposto do francês, que cresce 15 a 20%.
Onde o francês estourava, o inglês sobra:

- H1 e headline ficam curtos demais e perdem peso. O padrão americano de direct response é headline
  **longa**, com especificidade e número. Encurtar por tradução literal é perder conversão.
- Card, botão e caixa de altura fixa ficam com vazio embaixo. Aparece em 390 px.
- Capa 1:1 e mockup: o título que preenchia a arte em PT deixa espaço morto em EN. O mockup EN quase
  sempre pede uma linha a mais ou um corpo maior — não é o mesmo problema do francês (que cortava).

## O tell de tradução

Quatro coisas entregam inglês traduzido do português, em ordem de gravidade:

1. **Sem contração.** `You will receive` em vez de `You'll get`. É o número 1 e o `avisos()` marca.
2. **Travessão (`—`).** Em 2026, em copy de venda americana, o em dash lê como texto de IA. A skill
   trata como **risco**, não aviso. Use vírgula, ponto ou parêntese.
3. **Frase longa com subordinada.** O português empilha; o inglês de DR corta. Uma ideia por frase.
4. **Nominalização.** `the realization of the process` em vez de `getting it done`. Verbo, não substantivo.

E um quinto, silencioso: **Title Case** em headline e botão é esperado no padrão americano
(`Get Instant Access`), e sentence case lê como página estrangeira. O script não força — é decisão
sua, registrada no `LEIA-ME-EN.txt` para ficar igual na página, no card e no mockup.
