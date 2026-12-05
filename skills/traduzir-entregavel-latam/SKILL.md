---
name: traduzir-entregavel-latam
description: Orquestra a tradução dos ENTREGÁVEIS de uma oferta (flashcards, mapas mentais, fichas, bônus, o PDF/livro que a persona recebe) para espanhol latino-americano. Tem o inventário de todos os entregáveis (catalogo.json), extrai o conteúdo dos prompts ou dos motores .py, o assistente escreve o espanhol lote a lote no pt-es.json, e o orquestrador gera a pasta pronta para colar no Codex (prompts ES + referências + PROMPT-CODEX), com conferência de que nenhum número mudou. Use quando o usuário disser "traduz o entregável", "os cards em espanhol", "versão ES dos mapas/bônus", "o PDF para o LATAM", "status das traduções", ou depois de traduzir a página (traduzir-oferta-latam).
---

# Traduzir Entregável para o LATAM

O entregável não é um PDF de texto: é um conjunto de páginas geradas por prompt (um `.txt` por
página, ou um motor `.py` que escreve esses `.txt`), depois montado como livro. **O prompt de cada
página é o controle exato do que aparece desenhado nela.** Traduzir o entregável é, portanto,
escrever o conteúdo em espanhol dentro desse controle, regerar as páginas no Codex e remontar o
livro. Ninguém edita imagem; ninguém manda "traduz isso" para o modelo de imagem.

Irmã de `traduzir-oferta-latam` (a página): mesmas três instruções, mesmo país de referência. O
que muda é o peso do erro: na página, termo errado soa traduzido; no entregável, **termo errado é
dose errada**.

## Quem faz o quê

| Peça | Papel |
|---|---|
| `references/catalogo.json` | o inventário: todos os entregáveis, onde está a fonte PT, para onde vai a ES, em que fase está |
| `scripts/orquestrar.py` | a orquestração entre pastas: extrai, lista o que falta, gera a pasta ES pronta para o Codex, registra a fase |
| `pt-es.json` (um por entregável, na pasta ES) | a fonte de verdade: cada segmento de texto PT e a sua versão ES |
| **o assistente** | escreve o espanhol, lote a lote, seguindo `references/prompt-de-traducao.md` e o glossário |
| `scripts/aplicar_*.py` | remonta os prompts com o espanhol, converte o decimal, **confere que nenhum número mudou** e roda a lista de risco |
| o usuário | cola `PROMPT-CODEX.txt` + `prompts/` no Codex e recebe as páginas em `saida/` |

## Fluxo

```
python scripts/orquestrar.py status                 onde cada entregável está
python scripts/orquestrar.py extrair <id>           cria <destino>/pt-es.json (preserva o já traduzido)
python scripts/orquestrar.py pendentes <id> 200     próximo lote de segmentos sem tradução
   -> o assistente preenche os 200 no pt-es.json (regras em references/prompt-de-traducao.md)
   -> repete até zerar; nunca deixa valor vazio
python scripts/orquestrar.py aplicar <id>           gera <destino>/prompts + refs + PROMPT-CODEX.txt + LEIA-ME-ES.txt
                                                    aborta se: segmento sem tradução, número diferente do PT,
                                                    palavra em português, R$, travessão, termo de Espanha
-> usuário: colar PROMPT-CODEX.txt e a pasta prompts/ no Codex; páginas caem em saida/
-> conferir 3 páginas geradas contra o .txt (rótulos ES, números, nada de PT copiado da referência)
-> marcar "imagens geradas" no catálogo
-> livro ES: manifesto, páginas editoriais e CIP (references/livro-es.md); depois "livro montado"
-> só então mockups e carrossel da página de vendas em ES (fecha o pendente da traduzir-oferta-latam)
```

Entregável novo: uma entrada no `catalogo.json` (tipo `prompts` com modo `aspas` ou `linhas`, ou
tipo `py` com motor, módulos e build ES) e os rótulos fixos da linha em `rotulos-es.json`.

## As duas regras que não se quebram

1. **Nenhum número muda.** Dose, prazo, %, kg, UI: idênticos ao PT. Só o separador decimal segue o
   país (México: `1.1 mg/kg`, `20,000 UI`). O aplicador converte e aborta se o conjunto de números
   de qualquer página ficar diferente.
2. **Nome técnico é o termo consagrado da área no país, não transliteração.** Nome científico de
   espécie e de cultivar fica em latim; o resto segue o uso local: "ramo-ladrão" é **chupón**,
   "esporão" é **espolón**, "enxerto" é **injerto**, e o órgão do país é **la autoridad agrícola**.
   Quem decide é o glossário do nicho (`glossario-<nicho>-es.md`), não a memória.

## O que sempre muda no entregável

| Item | O que fazer |
|---|---|
| Separador decimal | ponto no México (automático); vírgula na Argentina/Colômbia (`"decimal": "virgula"` no catálogo) |
| Rótulos de bloco | `rotulos-es.json`, trocados por palavra inteira; acrescentar os da linha nova antes de rodar |
| Linha de idioma do prompt | `Idioma: português do Brasil` → `español (México)`; "Nenhum texto em inglês" → "ni en portugués" |
| Rótulo desenhado na peça | "USO EM FRUTEIRAS DE CAROÇO" → "USO EN FRUTALES DE HUESO" |
| Frase de remissão à fonte | "Confirme sempre a janela de poda no calendário…" → "Confirma siempre la ventana de poda en el calendario…" |
| Referência bibliográfica | traduzida; o título da obra citada fica como está |
| Siglas e normas de país | conselho de classe, Lei 9.610, órgão agrícola: equivalente local ou generalizar |
| Bloco de estilo do prompt | fica em português: é instrução para o modelo de imagem, não texto desenhado |
| Referências de estilo (`_REF`, `refs/`) | continuam sendo as páginas PT; o prompt manda copiar estilo, não texto |

## Volumes típicos (para planejar)

| Entregável | Segmentos | Caracteres |
|---|---|---|
| cards, 100 peças | ~2.600 a 2.900 | 113 a 119 mil |
| fichas, 150 peças | ~4.200 | ~200 mil |
| mapas, 70 peças | ~2.700 | ~120 mil |
| bônus de 39 páginas | 1.278 | ~60 mil |

A 200 segmentos por lote, um entregável de 100 cards são 13 a 15 lotes.

## O que a skill NÃO faz

- Não revisa o conteúdo técnico: número errado no PT sai errado no ES. A conferência é de igualdade.
- Não decide ISBN nem CIP (`references/livro-es.md`, item 3).
- Não escolhe entre dois termos regionais válidos: calibra no país de referência e lista os que
  marcam a peça como local no LEIA-ME-ES, para leitura de nativo.

## Referências

- `references/catalogo.json`: inventário e fases
- `references/prompt-de-traducao.md`: as regras que o assistente segue em cada lote
- `glossario-<nicho>-es.md` (na skill `traduzir-oferta-latam`): o jargão do nicho da oferta, com fonte por termo
- `references/rotulos-es.json`: rótulos fixos de bloco e categorias
- `references/builds-es.md`: o que traduzir num `_xx_build.py` (tipo `py`)
- `references/livro-es.md`: manifesto, páginas editoriais, CIP, capa, auditoria
- `scripts/orquestrar.py`, `segmentos.py`, `extrair_prompts.py`, `aplicar_prompts.py`, `extrair_py.py`, `aplicar_py.py`

## Armadilha registrada (13/09/2026)

Texto entre aspas com 1 caractere (`"5"`, `"P"`) fazia a regex de aspas pular para o `"` seguinte e
engolir o texto entre dois segmentos: 35 textos de uma página "Como utilizar" ficaram em PT sem
ninguém notar. `segmentos.py` agora aceita aspas de 1 caractere e proíbe quebra de linha dentro
delas. Depois de `aplicar`, rodar `python ~/.claude/skills/pacote-codex/scripts/pacote.py conferir
<destino> --idioma es`: ele acusa português dentro de aspas em qualquer prompt.

## Entregável sem fonte (só PDF de imagem): rota "página própria como referência"

Quando não há prompt nem `.py` de origem (bônus feitos fora, PDF só com imagens), o texto de cada página
é transcrito à mão para um inventário `scripts/<mod>.py` na pasta ES (pares PT → ES por região da página)
e `scripts/traduzir_pagina.py <pasta_es> <mod1,mod2,...>` gera o pacote no padrão pacote-codex: cada
prompt anexa a PRÓPRIA página PT como IMAGEM 1 e manda reproduzi-la igual trocando todo o texto pelo
espanhol listado (PT entre «», ES entre aspas, para a conferência de idioma olhar só o ES). Confere
números (decimal MX) e travessão; `saida/<oferta>/pNN-slug.png` na ordem do PDF. Já rodou em bônus
de 32 e de 123 páginas por esta rota. Se o PDF tiver camada de texto
(pymupdf `get_text`), extraia em vez de transcrever. Renders PT ficam em `<pasta_es>/_paginas-pt/`.

## Rota "página própria" também para mockups (16/09/2026)

`traduzir_pagina.py` aceita, por página, `tam` (1024x1024 para mockup e capa 1:1), `fundo`
("transparente" quando o PT é recortado) e `extras` (peças ES já geradas anexadas como IMAGEM 2..n,
para o mockup completo reproduzir os bônus ES sem redesenhar); no módulo, `TIPO = "mockup"` troca a
primeira frase do prompt. É a rota da fase 4 da skill `levar-oferta-latam` (orquestradora da oferta
inteira: manifesto, pesquisa de vocabulário, página, entregáveis, mockups, carga).
