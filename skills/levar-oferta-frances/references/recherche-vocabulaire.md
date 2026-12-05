# Pesquisa de vocabulário do nicho (fase 1)

Objetivo: decidir, ANTES da primeira frase traduzida, como o nativo do país de referência nomeia as
15 a 25 coisas que a oferta repete. Não é pesquisa de mercado; é uma lista de termos com fonte.
Tempo: 30 a 60 minutos. Resultado: `references/glossaire-<nicho>-fr.md` nesta skill.

## 1. Extrair os termos-chave (5 min)

Da página PT e dos entregáveis, liste:
- o **objeto central** e suas variações (ficha/card/carte; mapa/planche; guia/cartilha)
- os **nomes dos bônus e bumps** (títulos completos)
- o **jargão da área** que aparece 3 vezes ou mais (janela de poda, ramo-ladrão, esporão, enxerto)
- as **unidades e siglas** que podem mudar (conselho de classe, órgão agrícola, mercado atacadista; ISO fica)
- as **5 palavras da headline**

Grave a lista PT numa tabela antes de procurar qualquer coisa.

## 2. Procurar como o país fala (20 a 40 min)

Regra: **duas fontes concordando** fecham o termo. Uma só é hipótese.

| Tipo de termo | Onde olhar (França como padrão) | Como buscar |
|---|---|---|
| Objeto físico, equipamento | lojas e fabricantes do país: Amazon.fr, ManoMano, Leroy Merlin, Castorama, Cdiscount, catálogos profissionais (Otelo, RS France, Würth France) | nome PT traduzido literal + "France"; ver como o VENDEDOR nomeia no título do anúncio |
| Jargão profissional | ordens e órgãos do ofício (ministère de l'Agriculture, chambres d'agriculture, INRAE, INRS, Légifrance), manuais públicos, YouTube em FR do nicho, fóruns profissionais | termo + "France" + site oficial; ler 2 vídeos e anotar a palavra que o profissional usa |
| Mercado central, instituição | equivalente local (mercado atacadista → MIN de Rungis / marché de gros; órgão agrícola → ministère de l'Agriculture, DGAL; conselho de classe → ordre professionnel) | "équivalent de X en France" |
| Palavras de copy | páginas de vendas FR do mesmo nicho (Biblioteca de Meta com keyword em FR, Systeme.io, Podia FR, Hotmart FR, Udemy FR) | copiar o verbo e o substantivo que a página nativa usa, não o dicionário |
| Dúvida de norma | Le Robert (dico en ligne), Larousse, **OQLF Grand dictionnaire terminologique** (vale para a França também quando o termo é técnico), Académie française (Dire, ne pas dire) | termo + "définition"; o GDT dá o termo recomendado e os sinônimos por país |

Se o país âncora for o **Québec**, a fonte primária de norma é o GDT/OQLF e a Banque de dépannage
linguistique; lojas: Amazon.ca (fr), Canadian Tire, Rona; órgãos: MAPAQ, ACIA.

Ferramenta: pesquisa na web (WebSearch/WebFetch) lendo as páginas do país. Não é para rodar Google Trends,
scraper nem coleta automatizada: a pesquisa é leitura, termo a termo, e a decisão é registrada com a fonte.

## 3. Registrar (5 min)

Uma linha por termo no glossário do nicho:

```
| PT | FR (France) | Fonte | Nota |
| poda de fruteira | taille des arbres fruitiers | ManoMano (3 vendedores), chambre d'agriculture | "élagage" é poda de árvore ornamental; em fruteira o termo é "taille" |
```

Marque os 4 ou 5 termos que mais marcam a oferta como local: vão para o LEIA-ME-FR como "leitura de nativo".

## 4. Só então traduzir

O `pt-fr.json` da página e os lotes dos entregáveis consultam o glossário do nicho + o geral
(`glossaire-fr.md`). Termo fora do glossário que aparece em mais de uma peça: volta ao passo 2.

## Fontes já usadas (para não repetir)

*(vazio: a primeira oferta levada ao francês preenche esta lista, com data)*
