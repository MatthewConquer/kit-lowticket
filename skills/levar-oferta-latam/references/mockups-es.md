# Mockups, capas e carrossel em espanhol (fase 4)

Toda imagem da página com texto desenhado vira uma peça do pacote `LATAM - <Oferta>\Mockups ES`, gerado
pela rota "página própria como referência" (`traduzir-entregavel-latam/scripts/traduzir_pagina.py`) com
`TIPO = "mockup"`. O prompt anexa a imagem PT como IMAGEM 1 e manda reproduzi-la trocando só o texto pelos
pares PT→ES listados por região.

## 1. De onde vem o texto do mockup

| Situação | Fonte dos pares PT→ES |
|---|---|
| O mockup tem motor (`ARSENAL - Mockups\motor\_fc_*.py`, `imagens_1x1.py` dos bumps) | os campos do motor, traduzidos com o glossário |
| O mockup mostra páginas do entregável (leque de cards, folha aberta) | o texto ES do próprio entregável já traduzido (pt-es.json) |
| Só existe a imagem | leitura por visão da imagem PT em resolução cheia, com DUPLA conferência (dois passes, listar dúvidas no LEIA-ME) |

Nunca peça ao Codex "traduza o mockup": sem os pares explícitos o modelo reescreve o texto.

## 2. O módulo de inventário (um por grupo de peças)

```python
# Mockups ES/scripts/mk_bonus.py
OFERTA  = "bonus"                    # subpasta de saida/ e prefixo dos prompts
TIPO    = "mockup"
NOME_PT = "Mockups dos bônus, página PT"
NOME_ES = "Mockups de los bonos, página ES"
PAGINAS = [
 {"id": "bonus-1", "slug": "bonus-1", "ref": r"C:\...\pagina-pt\images\bonus-1.webp",
  "titulo": "Bono 1", "tam": "1024x1024", "fundo": "transparente",
  "nota": "É um objeto 3D (prancheta) recortado; mantenha o objeto, a sombra e o recorte.",
  "regioes": [("CAPA", [("BÔNUS #1", "BONO #1"), ("Calendário de Poda por Espécie de Fruteira",
                         "Calendario de Poda por Especie de Frutal")]),
              ("RODAPÉ", [("ÉPOCA | CORTE | FERRAMENTA", "ÉPOCA | CORTE | HERRAMIENTA")])]},
]
```

Campos: `tam` (1024x1024 para mockup e capa 1:1; 1024x1536 para carrossel retrato), `fundo`
(transparente quando o PT é recortado; a página usa alfa), `extras` para o completo:

```python
 {"id": "completo", "slug": "08-completo-final-960", "ref": r"...\08-completo-final-960.webp", "tam": "1024x1024",
  "fundo": "transparente", "titulo": "Plan Completo",
  "extras": [("saida/bonus/bonus-1.png", "o mockup ES do bônus 1"), ("saida/bonus/bonus-2.png", "o mockup ES do bônus 2")],
  "regioes": [("CAPA DO PRINCIPAL", [...])]}
```

`extras` com caminho `saida/...` cria a dependência no PROMPT-CODEX (gera depois); com caminho absoluto
copia a peça para `anexos/`.

## 3. Ordem e tamanhos

1. Bônus (um a um) e capas 1:1 dos bumps: independentes.
2. Principal (pode anexar cards/páginas ES do entregável como extras).
3. Completo: anexa o principal ES e os bônus ES; o prompt manda REPRODUZIR, não redesenhar.
4. Carrossel do entregável: é o próprio entregável ES; reaproveite as páginas geradas na fase 3.
5. Depoimentos: não se traduzem. Ficam no manifesto como "regerar" (pessoa e print em ES).

Rodar: `python traduzir_pagina.py "LATAM - <Oferta>\Mockups ES" mk_bonus,mk_bumps,mk_principal,mk_completo`
depois `python ~/.claude/skills/pacote-codex/scripts/rodar_codex.py "LATAM - <Oferta>\Mockups ES"`.

## 4. Fundo transparente

O Codex devolve PNG com alfa quando o cabeçalho diz `FUNDO: transparente`. Se vier xadrez ou fundo
sólido, use `pacote-codex\scripts\tirar_xadrez.py`; se a peça for composta (completo), gere com croma
magenta (`FUNDO: magenta`) e recorte com `tirar_magenta.py`.

## 5. Conferir antes de carregar

- Nenhuma palavra em PT em nenhuma peça (compare com a lista CONTEÚDO do prompt).
- Números iguais ao PT (o script já abortou se não fossem).
- Objeto, sombra e recorte iguais ao PT; o completo mostra os bônus ES, não versões redesenhadas.
- Proporção igual à da imagem PT: a página usa `width`/`height` fixos.
