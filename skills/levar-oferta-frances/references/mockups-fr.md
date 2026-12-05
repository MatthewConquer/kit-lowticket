# Mockups, capas e carrossel em francês (fase 4)

Toda imagem da página com texto desenhado vira uma peça do pacote `FR - <Oferta>\Mockups FR`, gerado pela
rota "página própria como referência" (`scripts/traduzir_pagina.py`) com `TIPO = "mockup"`. O prompt anexa
a imagem PT como IMAGEM 1 e manda reproduzi-la trocando só o texto pelos pares PT→FR listados por região.

## 1. De onde vem o texto do mockup

| Situação | Fonte dos pares PT→FR |
|---|---|
| O mockup tem motor (`ARSENAL - Mockups\motor\_fc_*.py`, `imagens_1x1.py` dos bumps) | os campos do motor, traduzidos com o glossário |
| O mockup mostra páginas do entregável (leque de cards, folha aberta) | o texto FR do próprio entregável já traduzido (pt-fr.json) |
| Só existe a imagem | leitura por visão da imagem PT em resolução cheia, com DUPLA conferência (dois passes, listar dúvidas no LEIA-ME) |

Nunca peça ao Codex "traduza o mockup": sem os pares explícitos o modelo reescreve o texto.

## 2. O módulo de inventário (um por grupo de peças)

```python
# Mockups FR/scripts/mk_bonus.py
OFERTA  = "bonus"                    # subpasta de saida/ e prefixo dos prompts
TIPO    = "mockup"
NOME_PT = "Mockups dos bônus, página PT"
NOME_FR = "Visuels des bonus, page FR"
PAGINAS = [
 {"id": "bonus-1", "slug": "bonus-1", "ref": r"C:\...\pagina-pt\images\bonus-1.webp",
  "titulo": "Bonus 1", "tam": "1024x1024", "fundo": "transparente",
  "nota": "É um objeto 3D (prancheta) recortado; mantenha o objeto, a sombra e o recorte.",
  "regioes": [("CAPA", [("BÔNUS #1", "BONUS #1"), ("Calendário de Poda por Espécie de Fruteira",
                         "Calendrier de taille par espèce d'arbre fruitier")]),
              ("RODAPÉ", [("ÉPOCA | CORTE | FERRAMENTA", "SAISON | COUPE | OUTIL")])]},
]
```

Campos: `tam` (1024x1024 para mockup e capa 1:1; 1024x1536 para carrossel retrato), `fundo`
(transparente quando o PT é recortado; a página usa alfa), `extras` para o completo:

```python
 {"id": "completo", "slug": "08-completo-final-960", "ref": r"...\08-completo-final-960.webp", "tam": "1024x1024",
  "fundo": "transparente", "titulo": "Formule Complète",
  "extras": [("saida/bonus/bonus-1.png", "o mockup FR do bônus 1"), ("saida/bonus/bonus-2.png", "o mockup FR do bônus 2")],
  "regioes": [("CAPA DO PRINCIPAL", [...])]}
```

`extras` com caminho `saida/...` cria a dependência no PROMPT-CODEX (gera depois); com caminho absoluto
copia a peça para `anexos/`.

No texto FR dos pares: aspas **« »** (aspa reta reprova, é o delimitador do prompt); o PT vai entre ⟦ ⟧
automaticamente. O script converte o milhar (`20.000` → `20 000`) e insere os espaços da pontuação.

## 3. Ordem e tamanhos

1. Bônus (um a um) e capas 1:1 dos bumps: independentes.
2. Principal (pode anexar cards/páginas FR do entregável como extras).
3. Completo: anexa o principal FR e os bônus FR; o prompt manda REPRODUZIR, não redesenhar.
4. Carrossel do entregável: é o próprio entregável FR; reaproveite as páginas geradas na fase 3.
5. Depoimentos: não se traduzem. Ficam no manifesto como "regerar" (pessoa e print em FR).

Rodar: `python scripts/traduzir_pagina.py "FR - <Oferta>\Mockups FR" mk_bonus,mk_bumps,mk_principal,mk_completo --pays FR`
depois `python ~/.claude/skills/pacote-codex/scripts/rodar_codex.py "FR - <Oferta>\Mockups FR"`.

## 4. Texto mais comprido

O francês cresce 15 a 20 % sobre o PT. O prompt já manda reduzir o corpo da fonte do bloco e não
abreviar; mesmo assim, em capa 1:1 com título de 3 linhas, confira se o Codex não cortou. Se cortou:
encurtar a frase no módulo (é decisão de copy, registrar no glossário) e regerar só aquela peça
(`rodar_codex.py "<pasta>" --so bonus-03`).

## 5. Fundo transparente

O Codex devolve PNG com alfa quando o cabeçalho diz `FUNDO: transparente`. Se vier xadrez ou fundo
sólido, use `pacote-codex\scripts\tirar_xadrez.py`; se a peça for composta (completo), gere com croma
magenta (`FUNDO: magenta`) e recorte com `tirar_magenta.py`.

## 6. Conferir antes de carregar

- Nenhuma palavra em PT em nenhuma peça (compare com a lista CONTEÚDO do prompt).
- Acentos em maiúsculas (É, À, Ç) e ligaduras (œ) desenhados; o modelo às vezes os omite em caixa alta.
- Números iguais ao PT (o script já abortou se não fossem), com o espaço do milhar.
- Objeto, sombra e recorte iguais ao PT; o completo mostra os bônus FR, não versões redesenhadas.
- Proporção igual à da imagem PT: a página usa `width`/`height` fixos.
