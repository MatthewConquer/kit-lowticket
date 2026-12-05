# Pesquisa de vocabulário do nicho (fase 1)

Objetivo: decidir, ANTES da primeira frase traduzida, como o nativo do país de referência nomeia as
15 a 25 coisas que a oferta repete. Não é pesquisa de mercado; é uma lista de termos com fonte.
Tempo: 30 a 60 minutos. Resultado: `references/glossario-<nicho>-en.md` nesta skill.

O inglês tem uma armadilha que o francês e o espanhol não têm: **o dicionário quase sempre dá uma
palavra certa, e quase sempre é a errada para vender**. `ramo-ladrão` → `thief branch` está correto e
não é o que o horticultor americano fala (`water sprout`). `ficha` → `form` está correto e não é o que o
estudante compra (`cheat sheet`, `one-pager`, `quick-reference card`). A pesquisa aqui não é sobre
tradução: é sobre **qual palavra o nativo digita na busca e vê no produto concorrente**.

## 1. Extrair os termos-chave (5 min)

Da página PT e dos entregáveis, liste:
- o **objeto central** e suas variações (ficha/card; mapa mental; guia/cartilha)
- os **nomes dos bônus e bumps** (títulos completos)
- o **jargão da área** que aparece 3 vezes ou mais (janela de poda, esporão, enxerto, ramo-ladrão)
- as **siglas e órgãos** que mudam (conselho de classe, órgão agrícola, vigilância sanitária — e as que ficam: ISO, pH, mg/kg)
- as **unidades** que podem virar imperiais nos EUA (kg, cm, °C, L)
- as **5 palavras da headline**

Grave a lista PT numa tabela antes de procurar qualquer coisa.

## 2. Procurar como o país fala (20 a 40 min)

Regra: **duas fontes concordando** fecham o termo. Uma só é hipótese.

| Tipo de termo | Onde olhar (EUA como padrão) | Como buscar |
|---|---|---|
| Objeto físico, equipamento | Amazon.com, Home Depot, Grainger, McMaster-Carr, Uline, Walmart | tradução literal + ver como o **vendedor** nomeia no título do anúncio, não o dicionário |
| Jargão profissional | órgão do país (USDA, EPA, FDA, DEFRA, APVMA), extension services de universidade (`.edu`, ex.: eXtension, land-grant extension bulletins), manuais públicos, YouTube do nicho em EN | termo + "site:.gov" ou "site:.edu"; ler 2 vídeos e anotar a palavra que o profissional fala |
| Instituição / órgão equivalente | conselho de classe → state licensing board; órgão agrícola → USDA; vigilância sanitária → FDA; mercado atacadista → wholesale produce market / terminal market | "US equivalent of X"; confirmar no site oficial |
| Palavras de copy | páginas de venda EN do mesmo nicho: Biblioteca de Anúncios do Meta com keyword em inglês, ClickBank marketplace, Gumroad, Teachable, Udemy, Etsy (para material didático) | copiar o **verbo e o substantivo** que a página nativa usa; anotar a estrutura da headline também |
| O que o comprador digita | Amazon autocomplete, Etsy autocomplete, Reddit do nicho (`r/gardening`, `r/permaculture`, `r/beekeeping`), Quora | digitar o termo e ler as sugestões; a sugestão é a palavra do mercado |
| Dúvida de norma / grafia | Merriam-Webster (EUA), **Oxford Learner's / Cambridge** (Reino Unido), Macquarie (Austrália) | termo + "definition"; conferir se a grafia bate com o país do manifesto |

Se o país âncora for o **Reino Unido**, troque as lojas (Amazon.co.uk, Screwfix, Argos), os órgãos
(DEFRA, HSE, NHS) e o dicionário (Cambridge/Oxford). **Austrália**: Bunnings, APVMA, Macquarie.

Ferramenta: pesquisa na web (WebSearch/WebFetch) lendo as páginas do país. Não é para rodar Google
Trends, scraper nem coleta automatizada: a pesquisa é leitura, termo a termo, com a fonte registrada.

## 3. Registrar (5 min)

Uma linha por termo no glossário do nicho:

```
| PT | EN (US) | Fonte | Nota |
| janela de poda | pruning window | extension bulletin (.edu), 2 vídeos do ofício | NUNCA "pruning period"; UK usa "pruning season" com mais frequência |
| ficha de estudo | quick-reference card / cheat sheet | Etsy autocomplete, 3 concorrentes ClickBank | "study sheet" existe mas não vende; "cheat sheet" é o que buscam |
```

Marque os 4 ou 5 termos que mais marcam a oferta como local: vão para o `LEIA-ME-EN.txt` como
"leitura de nativo".

## 4. Decidir as três coisas que só o inglês pede

Antes de sair da fase 1, feche e grave no manifesto:

1. **Grafia**: US ou UK/AU/CA. Uma só, em tudo. O `aplicar` reprova a outra.
2. **Title Case ou sentence case** em headline e botão. Uma só, na página, no card e no mockup.
3. **Unidade**: manter métrico ou converter para imperial nos EUA. Se converter, **o número muda** —
   e a página é o único lugar do kit onde isso é permitido. Vai para a lista "números diferentes
   do PT" do `aplicar.py` e para o `LEIA-ME-EN.txt`, com a conta. Para dose técnica em mg/kg ou mL/L,
   o métrico fica: o profissional americano também dosa assim.

## 5. Só então traduzir

O `pt-en.json` da página e os lotes dos entregáveis consultam o glossário do nicho + o geral
(`glossario-en.md`). Termo fora do glossário que aparece em mais de uma peça: volta ao passo 2.

## Fontes já usadas (para não repetir)

*(vazio: a primeira oferta levada ao inglês preenche esta lista, com data)*
