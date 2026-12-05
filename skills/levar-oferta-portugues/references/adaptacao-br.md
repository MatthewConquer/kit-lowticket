# O que não é tradução: adaptar a oferta ao Brasil (fase 4)

Traduzir resolve o idioma. O resto da oferta continua estrangeiro: o preço, a forma de pagar, a
garantia, o órgão que dá autoridade, a unidade de medida e a lei citada no rodapé. Esta é a única
skill do kit em que **número muda**, e por isso toda mudança passa pelo `conversoes.py`.

## 1. Ticket

**O ticket brasileiro não é o gringo convertido pelo câmbio.** $27 não é R$ 150. É preço de mercado:
o que o brasileiro do seu nicho paga por um low ticket, hoje, com o ticket médio das suas ofertas.

| | Origem típica | Brasil |
|---|---|---|
| Low ticket de info | $17 a $47 | R$ 27 a R$ 97 |
| Percepção de "barato" | $9.90 | R$ 19,90 |
| Parcelamento | não existe para info; "4 interest-free payments" | **12x é esperado**, e muda a decisão de compra |
| Preço exibido | sem imposto (EUA), com VAT (UK) | com tudo incluído |

Registre: `conversoes.py registrar "<Oferta>" --de "$27.00" --para "R$ 97,00" --tipo ticket --por "..."`.

## 2. Pagamento e checkout

Entra: **Pix** (hoje é o primeiro meio em info no Brasil), **boleto**, cartão com **parcelamento**,
gateway nacional (Hotmart, Kiwify, Eduzz, Ticto, Monetizze, Cakto, Perfect Pay).

Sai, e o `pt_comum.riscos` acusa: Klarna, Afterpay, Affirm, Venmo, Zelle, Interac, Bizum, OXXO, SPEI,
Bancontact, TWINT, SEPA, "wire transfer", ACH.

O selo de pagamento da página de origem é imagem de terceiro e também não atravessa: o selo brasileiro
mostra as bandeiras, o Pix e o gateway que você usa.

## 3. Garantia

Duas coisas diferentes, e a página precisa das duas certas:

- **A garantia legal.** O CDC (art. 49) dá **7 dias** de arrependimento para compra fora do
  estabelecimento — compra online entra. Isso existe com ou sem a sua promessa, e não é "a garantia
  da oferta": é direito do consumidor.
- **A garantia da oferta.** Os 30 dias que a gringa promete são escolha dela. Você pode manter 30,
  reduzir para 7 ou subir para 60 — o que decidir, o checkout tem que honrar, e o gateway brasileiro
  costuma ter regra própria de reembolso. Confira antes de prometer.

## 4. Órgão, norma e autoridade

O brasileiro não reconhece FDA, USDA, FTC, RCVS, ANSES nem COFEPRIS, e citar esses órgãos numa página
brasileira não dá autoridade: dá cara de tradução. O `pt_comum.riscos` reprova.

| Origem | Brasil |
|---|---|
| FDA (medicamento, alimento) | **ANVISA** |
| USDA / DEFRA / APVMA (agro, insumo) | **MAPA** |
| Conselho de classe estrangeiro (AVMA, RCVS, OMVQ) | **o conselho da área no Brasil** (regional e federal) |
| FTC / ASA / ACCC (publicidade) | **CDC** (art. 37, publicidade enganosa) e **CONAR** |
| 17 U.S.C. / CDPA 1988 (direito autoral) | **Lei 9.610/98** |
| GDPR / CCPA (dados) | **LGPD** (Lei 13.709/18) |
| EPA (agrotóxico, ambiental) | **IBAMA**, MAPA |
| "board certified" | **título de especialista** pelo conselho |

Atenção: trocar o nome do órgão **não transfere a aprovação**. Se o produto de origem é "FDA approved",
o seu não é "aprovado pela ANVISA" só por estar em português. Ou você tem o registro, ou a frase sai.

## 5. Unidades

O `conversoes.py converter "<texto>"` faz a conta e mostra o de-para:

| Origem | Brasil | Fator |
|---|---|---|
| lb, pound | kg | × 0,4536 |
| oz | g | × 28,35 |
| ft, foot | m | × 0,3048 |
| inch | cm | × 2,54 |
| mile | km | × 1,6093 |
| gallon | L | × 3,7854 |
| acre | ha | × 0,4047 |
| °F | °C | (F − 32) × 5/9 |

Duas exceções que ficam como estão: **dose técnica em mg/kg ou mL/L** (é métrica em todo lugar) e
**polegada de equipamento** (`broca de 1/2"`, `tubo de 3/4"`), que o mecânico e o marceneiro brasileiro
falam em polegada.

## 6. Data, endereço e formato

- Data: `MM/DD/YYYY` → `DD/MM/AAAA`. O `avisos()` marca data ambígua, porque `03/04/2026` é 3 de abril
  ou 4 de março dependendo de quem escreveu — e você precisa olhar a origem para saber.
- Telefone, ZIP code, estado (`TX`, `CA`) e endereço: nada disso atravessa.
- Moeda: `$`, `£`, `€` reprovam. `R$ 19,90` — símbolo antes, **com** espaço, vírgula decimal.
- Milhar: `20,000` → `20.000`. Decimal: `1.1` → `1,1`. O `conv_num` faz.

## 7. Compliance brasileiro

Menos pesado que o americano, mas existe, e o Meta aplica:

- **Publicidade enganosa** (CDC art. 37): promessa sem lastro, resultado apresentado como típico,
  "antes e depois" sem ressalva.
- **Depoimento tem que ser real.** Vale aqui como vale lá. Depoimento traduzido do gringo é o pior dos
  dois mundos: é falso e é de outra pessoa.
- **Saúde**: promessa de cura, diagnóstico ou tratamento puxa ANVISA e reprova no Meta. Em qualquer área
  regulamentada, o ato técnico é privativo do profissional habilitado — material de estudo é material
  de estudo.
- **Renda**: promessa de faturamento sem base é o que mais derruba conta de anúncio no Brasil.
- **LGPD**: a página precisa de política de privacidade própria, não a traduzida da origem.

Nada disso a skill escreve por você. O `LEIA-ME-BR.txt` lista o que encontrou; a decisão é sua, e para
o que é jurídico, de advogado.
