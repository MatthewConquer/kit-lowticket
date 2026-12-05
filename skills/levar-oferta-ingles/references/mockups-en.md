# Mockups, capas e carrossel em inglês (fase 4)

Toda imagem da página com texto desenhado vira uma peça do pacote `EN - <Oferta>\Mockups EN`, gerado pela
rota "página própria como referência" (`scripts/traduzir_pagina.py`) com `TIPO = "mockup"`. O prompt anexa
a imagem PT como IMAGEM 1 e manda reproduzi-la trocando só o texto pelos pares PT→EN listados por região.

## 1. De onde vem o texto do mockup

| Situação | Fonte dos pares PT→EN |
|---|---|
| O mockup tem motor (`ARSENAL - Mockups\motor\_fc_*.py`, `imagens_1x1.py` dos bumps) | os campos do motor, traduzidos com o glossário |
| O mockup mostra páginas do entregável (leque de cards, folha aberta) | o texto EN do próprio entregável já traduzido (pt-en.json) |
| Só existe a imagem | leitura por visão da imagem PT em resolução cheia, com DUPLA conferência (dois passes, listar dúvidas no LEIA-ME) |

Nunca peça ao Codex "traduza o mockup": sem os pares explícitos o modelo reescreve o texto.

## 2. O módulo de inventário (um por grupo de peças)

```python
# Mockups EN/scripts/mk_bonus.py
OFERTA  = "bonus"                    # subpasta de saida/ e prefixo dos prompts
TIPO    = "mockup"
NOME_PT = "Mockups dos bônus, página PT"
NOME_EN = "Bonus visuals, EN page"
PAGINAS = [
 {"id": "bonus-1", "slug": "bonus-1", "ref": r"C:\...\pagina-pt\images\bonus-1.webp",
  "titulo": "Bonus 1", "tam": "1024x1024", "fundo": "transparente",
  "nota": "É um objeto 3D (prancheta) recortado; mantenha o objeto, a sombra e o recorte.",
  "regioes": [("CAPA", [("BÔNUS #1", "BONUS #1"), ("Calendário de Poda por Espécie de Fruteira",
                         "Pruning Calendar by Fruit Tree Species")]),
              ("RODAPÉ", [("ÉPOCA | CORTE | FERRAMENTA", "SEASON | CUT | TOOL")])]},
]
```

Campos: `tam` (1024x1024 para mockup e capa 1:1; 1024x1536 para carrossel retrato), `fundo`
(transparente quando o PT é recortado; a página usa alfa), `extras` para o completo:

```python
 {"id": "completo", "slug": "08-completo-final-960", "ref": r"...\08-completo-final-960.webp", "tam": "1024x1024",
  "fundo": "transparente", "titulo": "Complete Bundle",
  "extras": [("saida/bonus/bonus-1.png", "o mockup EN do bônus 1"), ("saida/bonus/bonus-2.png", "o mockup EN do bônus 2")],
  "regioes": [("CAPA DO PRINCIPAL", [...])]}
```

`extras` com caminho `saida/...` cria a dependência no PROMPT-CODEX (gera depois); com caminho absoluto
copia a peça para `anexos/`.

No texto EN dos pares: aspas **curvas “ ”** (aspa reta reprova, é o delimitador do prompt); o PT vai
entre ⟦ ⟧ automaticamente. O script inverte os separadores (`20.000` → `20,000`, `1,1` → `1.1`), cola a
moeda antes do número (`$19.90`) e cola a pontuação.

## 3. Ordem e tamanhos

1. Bônus (um a um) e capas 1:1 dos bumps: independentes.
2. Principal (pode anexar cards/páginas EN do entregável como extras).
3. Completo: anexa o principal EN e os bônus EN; o prompt manda REPRODUZIR, não redesenhar.
4. Carrossel do entregável: é o próprio entregável EN; reaproveite as páginas geradas na fase 3.
5. Depoimentos: não se traduzem. Ficam no manifesto como "regerar" (pessoa e print em EN).

Rodar: `python scripts/traduzir_pagina.py "EN - <Oferta>\Mockups EN" mk_bonus,mk_bumps,mk_principal,mk_completo --pais US`
depois `python ~/.claude/skills/pacote-codex/scripts/rodar_codex.py "EN - <Oferta>\Mockups EN"`.

## 4. Texto mais CURTO (o oposto do francês)

O inglês encolhe 10 a 15 % sobre o PT. O problema não é corte, é **vazio**: o título que preenchia a
capa 1:1 em português deixa faixa morta em inglês, e o Codex costuma resolver isso sozinho — aumentando
a fonte de um bloco e não do outro, ou centralizando o que era alinhado. Confira a composição, não só
o texto.

Se ficou vazio, a correção é de copy, não de layout. Headline americana de DR é longa e específica: use
o espaço para o número e a prova (`Pruning Calendar for 87 Fruit Tree Species`, não `Pruning Calendar`).
Edite o módulo, registre no glossário e regere só aquela peça
(`rodar_codex.py "<pasta>" --so bonus-03`).

## 5. Fundo transparente

O Codex devolve PNG com alfa quando o cabeçalho diz `FUNDO: transparente`. Se vier xadrez ou fundo
sólido, use `pacote-codex\scripts\tirar_xadrez.py`; se a peça for composta (completo), gere com croma
magenta (`FUNDO: magenta`) e recorte com `tirar_magenta.py`.

## 6. Conferir antes de carregar

- Nenhuma palavra em PT em nenhuma peça (compare com a lista CONTEÚDO do prompt).
- Nenhum acento desenhado onde não deve haver: em inglês o acento é sinal de português sobrando. As
  exceções legítimas estão em `en_comum.ACENTO_OK` (café, résumé, nome próprio).
- Números iguais ao PT (o script já abortou se não fossem), com a vírgula do milhar (`20,000`) e o
  ponto decimal (`1.1`) — e a moeda colada antes (`$19.90`).
- Grafia do país (color x colour) igual em todas as peças e igual à da página.
- Title Case ou sentence case igual ao que a página usa.
- Objeto, sombra e recorte iguais ao PT; o completo mostra os bônus EN, não versões redesenhadas.
- Proporção igual à da imagem PT: a página usa `width`/`height` fixos.
