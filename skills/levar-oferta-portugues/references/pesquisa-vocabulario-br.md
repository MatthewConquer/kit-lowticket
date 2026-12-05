# Pesquisa de vocabulário do nicho (fase 2)

Objetivo: decidir, ANTES da primeira frase traduzida, como o brasileiro do nicho nomeia as 15 a 25
coisas que a oferta repete. Tempo: 30 a 60 minutos. Resultado:
`references/glossario-<nicho>-br.md` nesta skill.

Parece a fase mais fácil das quatro skills — é português, você fala. É a mais traiçoeira, por um
motivo: **você sabe o que a palavra significa, e não sabe qual palavra o mercado usa.** O produtor
brasileiro não diz "broto vertical vigoroso", diz **ramo-ladrão**. O apicultor não diz "caixa superior",
diz **melgueira**. O estudante não compra "material de revisão", compra **resumo** ou **mapa mental**. O
dicionário te dá a palavra certa e o mercado usa outra.

E há a armadilha inversa: **estrangeirismo que já é português**. `checkout`, `download`, `login`,
`upsell`, `link`, `kit`, `pack`, `case`, `online`, `feedback`, `design`, `copy` são palavras normais
numa página de vendas brasileira. Traduzir `checkout` para "finalização da compra" soa pior, não
melhor. O `pt_comum` já deixa essas de fora da lista de risco — mas quem decide o registro é você.

## 1. Extrair os termos-chave (5 min)

Da página de origem (o `RELATORIO.txt` que o `capturar.py` gerou já lista o H1 e as imagens):
- o **objeto central** e suas variações
- os **nomes dos bônus e bumps**
- o **jargão da área** que aparece 3 vezes ou mais (janela de poda, esporão, enxerto, melgueira)
- as **siglas e órgãos** que mudam (ver `adaptacao-br.md`)
- as **unidades** que vão para métrico
- as **5 palavras da headline**

## 2. Procurar como o brasileiro fala (20 a 40 min)

Regra: **duas fontes concordando** fecham o termo. Uma só é hipótese.

| Tipo de termo | Onde olhar | Como buscar |
|---|---|---|
| Objeto físico, equipamento | Mercado Livre, Amazon.com.br, Leroy Merlin, lojas do nicho | ver como o **vendedor** nomeia no título do anúncio — é a palavra que o comprador digitou |
| Jargão profissional | órgão brasileiro do ramo (ministérios, agências, Embrapa, institutos estaduais), manuais públicos, YouTube BR do nicho, grupos e fóruns | termo + "site:.gov.br"; ouvir 2 vídeos e anotar a palavra que o profissional **fala** |
| O que o comprador digita | autocomplete do Mercado Livre e do Google, Reddit BR, grupos de Facebook, comentários de vídeo do nicho | digitar o termo e ler as sugestões |
| Palavras de copy | páginas de venda BR do mesmo nicho: Biblioteca de Anúncios do Meta, Hotmart, Kiwify | copiar o verbo e o substantivo que a página nativa usa |
| Demanda e sazonalidade | a skill `radar-google-trends` | confirma se o termo que você escolheu é o que tem volume |
| Concorrente já rodando | a skill `biblioteca-meta-ads:source-command-biblioteca` | se já existe oferta BR no nicho, o vocabulário dela é o de mercado — e o leilão também |

## 3. Registrar (5 min)

```
| Origem | PT-BR | Fonte | Nota |
| water sprout | ramo-ladrão | Embrapa, 2 vídeos de produtor, autocomplete ML | NUNCA "broto d'água"; "ramo vigoroso" é aceito mas ninguém fala |
| cheat sheet | resumo / mapa mental / ficha | autocomplete ML, 3 concorrentes Hotmart | "cola" soa escolar e desvaloriza |
| checkout | checkout | 5 páginas BR | estrangeirismo consagrado: NÃO traduzir |
```

Marque os 4 ou 5 termos que mais marcam a oferta como brasileira: vão para o `LEIA-ME-BR.txt`.

## 4. A checagem que só esta skill precisa

Antes de sair da fase 2, confirme que **o termo existe no mercado brasileiro** — não só a palavra, a
coisa. Acontece de a oferta de origem girar em torno de um objeto, uma norma ou um serviço que não tem
equivalente aqui. Se o centro da oferta não existe no Brasil, o problema não é de vocabulário: é de
modelagem, e volta para a fase 1.

## 5. Só então traduzir

O `origem-pt.json` da página consulta o glossário do nicho. Termo fora do glossário que aparece em mais
de uma peça: volta ao passo 2.

## Fontes já usadas (para não repetir)

(vazio: a primeira oferta importada preenche esta lista, com data)
