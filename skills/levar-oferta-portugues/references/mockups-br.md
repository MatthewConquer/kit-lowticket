# Mockups, capas e carrossel em português do Brasil (fase 4)

Toda imagem da página de origem com texto desenhado vira uma peça do pacote `BR - <Oferta>\Mockups BR`,
gerado pela rota "página própria como referência" (`scripts/traduzir_pagina.py`) com `TIPO = "mockup"`.
O prompt anexa a imagem da origem como IMAGEM 1 e manda reproduzi-la trocando só o texto pelos pares
ORIGEM→PT listados por região.

## 1. De onde vem o texto do mockup

| Situação | Fonte dos pares ORIGEM→PT |
|---|---|
| O mockup tem motor (`ARSENAL - Mockups\motor\_fc_*.py`, `imagens_1x1.py` dos bumps) | os campos do motor, traduzidos com o glossário |
| O mockup mostra páginas do entregável (leque de cards, folha aberta) | o texto BR do próprio entregável já traduzido (`origem-pt.json`) |
| Só existe a imagem (aqui é o caso mais comum) | leitura por visão da imagem da origem em resolução cheia, com DUPLA conferência (dois passes, listar dúvidas no LEIA-ME) |

Nunca peça ao Codex "traduza o mockup": sem os pares explícitos o modelo reescreve o texto.

## 2. O módulo de inventário (um por grupo de peças)

```python
# Mockups BR/scripts/mk_bonus.py
OFERTA      = "bonus"                # subpasta de saida/ e prefixo dos prompts
TIPO        = "mockup"
NOME_ORIGEM = "Mockups dos bônus, página da origem"
NOME_BR     = "Visuais dos bônus, página BR"
PAGINAS = [
 {"id": "bonus-1", "slug": "bonus-1", "ref": r"C:\...\origem\images\bonus-1.webp",
  "titulo": "Bônus 1", "tam": "1024x1024", "fundo": "transparente",
  "nota": "É um objeto 3D (prancheta) recortado; mantenha o objeto, a sombra e o recorte.",
  "regioes": [("CAPA", [("BONUS #1", "BÔNUS #1"),
                        ("Pruning Calendar by Fruit Tree Species",
                         "Calendário de Poda por Espécie de Fruteira")]),
              ("RODAPÉ", [("SEASON | CUT | TOOL", "ÉPOCA | CORTE | FERRAMENTA")])]},
]
```

Campos: `tam` (1024x1024 para mockup e capa 1:1; 1024x1536 para carrossel retrato), `fundo`
(transparente quando a imagem da origem é recortada; a página usa alfa), `extras` para o completo:

```python
 {"id": "completo", "slug": "08-completo-final-960", "ref": r"...\08-completo-final-960.webp",
  "tam": "1024x1024", "fundo": "transparente", "titulo": "Plano Completo",
  "extras": [("saida/bonus/bonus-1.png", "o mockup BR do bônus 1"),
             ("saida/bonus/bonus-2.png", "o mockup BR do bônus 2")],
  "regioes": [("CAPA DO PRINCIPAL", [...])]}
```

`extras` com caminho `saida/...` cria a dependência no PROMPT-CODEX (gera depois); com caminho absoluto
copia a peça para `anexos/`.

No texto BR dos pares: **aspas retas** — o português não usa as curvas, e a aspa reta é o delimitador do
prompt, então o script grava o par sem ela por dentro. O texto da origem vai entre ⟦ ⟧ automaticamente.
O script converte os separadores para a convenção brasileira (`20,000` → `20.000`, `1.1` → `1,1`,
`20 000` → `20.000`), escreve `R$ 19,90` (símbolo antes, com espaço) e cola a pontuação.

## 3. Ordem e tamanhos

1. Bônus (um a um) e capas 1:1 dos bumps: independentes.
2. Principal (pode anexar cards/páginas BR do entregável como extras).
3. Completo: anexa o principal BR e os bônus BR; o prompt manda REPRODUZIR, não redesenhar.
4. Carrossel do entregável: é o próprio entregável BR; reaproveite as páginas geradas na fase 3.
5. Depoimentos: **não se traduzem**. Ficam no manifesto como "regerar" — pessoa, rosto e print são de
   gente real do outro país, e prova social brasileira é peça nova.

Rodar: `python scripts/traduzir_pagina.py "BR - <Oferta>\Mockups BR" mk_bonus,mk_bumps,mk_principal,mk_completo --origem EN`
depois `python ~/.claude/skills/pacote-codex/scripts/rodar_codex.py "BR - <Oferta>\Mockups BR"`.

## 4. Texto mais comprido

O português cresce 10 a 15 % sobre o inglês (fica parecido com o espanhol e um pouco menor que o
francês). O prompt já manda reduzir o corpo da fonte do bloco e não abreviar; mesmo assim, em capa 1:1
com título de 3 linhas, confira se o Codex não cortou.

Se cortou, a correção é de copy, não de layout: encurte a frase no módulo (é decisão registrada no
glossário) e regere só aquela peça (`rodar_codex.py "<pasta>" --so bonus-03`).

Vindo do **francês** a conta inverte: o francês é mais longo, e o texto BR costuma sobrar espaço.

## 5. Fundo transparente

O Codex devolve PNG com alfa quando o cabeçalho diz `FUNDO: transparente`. Se vier xadrez ou fundo
sólido, use `pacote-codex\scripts\tirar_xadrez.py`; se a peça for composta (completo), gere com croma
magenta (`FUNDO: magenta`) e recorte com `tirar_magenta.py`.

## 6. Conferir antes de carregar

- Nenhuma palavra no idioma de origem em nenhuma peça (compare com a lista CONTEÚDO do prompt).
- **Acentos e cedilha desenhados, inclusive em CAIXA ALTA** (Á, Ã, Ç, Ê, Õ): o modelo às vezes os omite
  quando o texto é maiúsculo, e é o erro mais comum do mockup em português.
- Nenhum `ñ`, `¿`, `¡`, `è` ou `œ`: sobra de espanhol ou de francês.
- Números iguais aos da origem (o script já abortou se não fossem), com o ponto do milhar (`20.000`),
  a vírgula decimal (`1,1`) e `R$ 19,90` — símbolo antes, com espaço.
- Nenhuma moeda estrangeira e nenhum órgão de fora (FDA, USDA, FTC) desenhado na peça.
- Objeto, sombra e recorte iguais à origem; o completo mostra os bônus BR, não versões redesenhadas.
- Proporção igual à da imagem da origem: a página usa `width`/`height` fixos.
