# Pesquisa de vocabulário do nicho (fase 1)

Objetivo: decidir, ANTES da primeira frase traduzida, como o nativo do país de referência nomeia as
15 a 25 coisas que a oferta repete. Não é pesquisa de mercado; é uma lista de termos com fonte.
Tempo: 30 a 60 minutos. Resultado: `traduzir-oferta-latam/references/glossario-<nicho>-es.md`.

## 1. Extrair os termos-chave (5 min)

Da página PT e dos entregáveis, liste:
- o **objeto central** e suas variações (ficha/card/tarjeta; mapa/mapa mental; guia/cartilha)
- os **nomes dos bônus e bumps** (títulos completos)
- o **jargão da área** que aparece 3 vezes ou mais (janela de poda, ramo-ladrão, esporão, enxerto)
- as **unidades e siglas** que podem mudar (conselho de classe, mercado atacadista, órgão agrícola; ISO fica)
- as **5 palavras da headline**

Grave a lista PT numa tabela antes de procurar qualquer coisa.

## 2. Procurar como o país fala (20 a 40 min)

Regra: **duas fontes concordando** fecham o termo. Uma só é hipótese.

| Tipo de termo | Onde olhar (México como padrão) | Como buscar |
|---|---|---|
| Objeto físico, equipamento | fabricantes e lojas do país (MercadoLibre MX, Amazon MX, Home Depot MX, sites de equipamento) | nome PT traduzido literal + "México"; ver como o VENDEDOR nomeia no título do anúncio |
| Jargão profissional | associações e órgãos (SADER, colegios profesionales, universidades), manuais públicos, YouTube em ES do nicho | termo + "México" + sitio oficial; ler 2 vídeos e anotar a palavra que o profissional usa |
| Mercado central, instituição | equivalente local (mercado atacadista -> Central de Abasto; órgão agrícola -> SADER; conselho de classe -> cédula profesional) | "equivalente de X en México" |
| Palavras de copy | páginas de vendas ES do mesmo nicho (Biblioteca de Meta com keyword em ES, Hotmart ES) | copiar o verbo e o substantivo que a página nativa usa, não o dicionário |

Ferramenta: pesquisa na web (WebSearch/WebFetch) lendo as páginas do país. Não é para rodar Google Trends,
scraper nem coleta automatizada: a pesquisa é leitura, termo a termo, e a decisão é registrada com a fonte.

## 3. Registrar (5 min)

Uma linha por termo no glossário do nicho, no formato dos glossários existentes:

```
| PT | ES (MX) | Fonte | Nota |
| poda de fruteira | poda de frutales | MercadoLibre MX (3 vendedores), SADER | "podado" não circula como substantivo; "poda" é o termo do ofício |
```

Marque os 4 ou 5 termos que mais marcam a oferta como local: vão para o LEIA-ME-ES como "leitura de nativo".

## 4. Só então traduzir

O `pt-es.json` da página e os lotes dos entregáveis consultam o glossário do nicho + o geral. Termo fora
do glossário que aparece em mais de uma peça: volta ao passo 2.

## Fontes já usadas (para não repetir)

*(vazio: a primeira oferta levada ao espanhol preenche esta lista, com data)*
