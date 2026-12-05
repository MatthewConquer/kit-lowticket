---
name: levar-oferta-latam
description: Use quando o usuário disser "leva a oferta X para o LATAM", "versão em espanhol da oferta inteira", "quero rodar X no México/Colômbia", "traduz a oferta completa", ou pedir a página, os entregáveis, os bônus, os order bumps e os mockups de uma oferta em espanhol de uma vez. É o orquestrador; para uma peça isolada (só a página, só um entregável) as skills de fase continuam sendo chamadas diretamente.
---

# Levar Oferta para o LATAM

Esta skill é a **espinha**. As skills de fase são os órgãos e continuam existindo:
`traduzir-oferta-latam` (a página), `traduzir-entregavel-latam` (principal, bônus, bumps, e a rota
"página própria" para o que só existe como imagem), `pacote-codex` (a pasta para gerar) e
`rodar_codex.py` (gera daqui). O que faltava era: **um manifesto por oferta**, **a pesquisa de
vocabulário antes da primeira frase traduzida**, e **os mockups como fase**, não como improviso.

Já rodada ponta a ponta em três ofertas de nichos diferentes: página, entregáveis, bônus, bumps e
cerca de 25 mockups em espanhol por oferta.

## A ordem, e o que trava a passagem

```
0. INVENTÁRIO    python scripts/inventariar.py "<pasta PT da página>" "<Oferta>" [--pais MX]
                 -> Downloads\LATAM - <Oferta>\MANIFESTO.json : página, imagens da página (classificadas),
                    entregáveis do catálogo, etapas com status. `status` mostra o que falta.
                 TRAVA: nenhuma imagem "outro" sem classificação e nenhum entregável fora do catálogo.
                 Peça nova (bump ou bônus criado depois) entra no catalogo.json ANTES do manifesto; o
                 inventariar.py só lista o que o catálogo conhece.

1. VOCABULÁRIO   references/pesquisa-vocabulario.md (30 a 60 min, uma vez por oferta): pesquisa feita
                 lendo fontes do país na web, termo a termo; sem Trends, sem scraper, sem coleta automática.
                 -> references/glossario-<nicho>-es.md na traduzir-oferta-latam, com fonte por termo.
                 TRAVA: os 15 a 25 termos-chave da oferta decididos e gravados ANTES de qualquer pt-es.json.
                 Sem isso, cada peça traduz o mesmo termo de um jeito e a página diz "banca" onde o
                 mockup diz "puesto".

2. PÁGINA        traduzir-oferta-latam: extrair -> pt-es.json -> aplicar -> lista de risco = 0.
                 TRAVA: risco 0, H1 conferido, LEIA-ME-ES com o que a página promete em imagem.

3. ENTREGÁVEIS   traduzir-entregavel-latam, um id do catálogo por peça, no fluxo que leva a peça (no motor: principal na primeira fase pelo levar-idioma, o resto pelo completar-entregavel-idioma e pelo produzir-bonus-idioma).
                 Fonte .py/.txt -> pt-es.json -> aplicar (números iguais) -> pacote -> rodar_codex.py.
                 Peça sem fonte (PDF só imagem, planilha): rota página própria (traduzir_pagina.py) ou
                 rebuild do xlsx com os textos ES.
                 TRAVA: catálogo com "imagens geradas" em todas as peças do manifesto; 3 páginas de cada
                 conferidas contra o .txt; livro ES montado.

4. MOCKUPS       references/mockups-es.md: um pacote "LATAM - <Oferta>\Mockups ES" pela rota página própria
                 com TIPO="mockup": cada imagem da página PT (principal, bônus, completo, capas 1:1 dos bumps,
                 carrossel, antes/depois) vira IMAGEM 1 e o prompt troca só o texto. Ordem: bônus -> principal
                 -> completo (anexa os bônus ES gerados como IMAGEM 2..n). Depoimentos não se traduzem: regeram.
                 TRAVA: nenhuma imagem da página ES com texto em português; fundo transparente onde o PT era.

5. CARGA         scripts/carregar_imagens.py MANIFESTO.json: converte saida/ em .webp com o NOME que a página
                 usa, grava em <pagina-es>/images/ e <pagina-es>/imagens-es/ (sobrevive ao aplicar.py).
                 TRAVA: `inventariar.py status` sem pendência; página ES servida e olhada em 390 px.
```

> **Dentro do motor (fluxos levar-idioma, completar-entregavel-idioma e produzir-bonus-idioma), quem define o escopo é o prompt do passo, não esta lista.** No levar-idioma a fase 3 é só a PRIMEIRA FASE do entregável principal (as 30 páginas da lista Primeira fase do docs/08-entregavel.md); o resto do entregável é do completar-entregavel-idioma e o miolo dos bônus (src/bonus/, Bonus/) é do produzir-bonus-idioma, que o operador libera pelo painel. As TRAVAS acima (imagens geradas em todas as peças, livro montado) valem para a oferta inteira ao fim dos três fluxos, nunca para um passo: não adiante trabalho de outro passo para fechar uma trava, e não rode o rodar_codex.py dentro de um passo do motor (gerar imagem é passo próprio).

## Quem faz o quê

| Peça | Script / skill | Fonte de verdade |
|---|---|---|
| Manifesto e status | `scripts/inventariar.py` | `LATAM - <Oferta>\MANIFESTO.json` |
| Glossário do nicho | `references/pesquisa-vocabulario.md` | `traduzir-oferta-latam/references/glossario-<nicho>-es.md` |
| Página | `traduzir-oferta-latam` | `<pagina-es>/pt-es.json` |
| Entregáveis | `traduzir-entregavel-latam` (`orquestrar.py`) | `pt-es.json` por peça, `catalogo.json` |
| Mockups e capas | `traduzir_pagina.py` com `TIPO="mockup"` | `Mockups ES/scripts/<mod>.py` (pares PT→ES por região) |
| Carga na página | `scripts/carregar_imagens.py` | o manifesto |

## Regras que atravessam tudo

1. **Termo decidido uma vez vale para todas as peças.** A página, o card, o bônus, o bump e o mockup
   usam a mesma palavra. O glossário do nicho é a única fonte; quem traduz consulta antes de escrever.
2. **Nenhum número muda.** Só o separador decimal segue o país. Os scripts abortam se o conjunto de
   números de uma peça diferir do PT.
3. **Texto desenhado é fonte de verdade.** Prompt de imagem é gerado de `.py`/`.json`; corrigir é
   editar a fonte e rodar de novo, nunca editar o `.txt`.
4. **A página não promete em espanhol o que mostra em português.** Toda imagem com texto da página
   entra no manifesto e sai em ES antes de subir tráfego.
5. **Sem travessão** em texto desenhado; **R$** nunca aparece; termos de Espanha são risco.

## O que a skill NÃO faz

- Não decide o ticket, a moeda, nem o gateway: o manifesto guarda a decisão do usuário.
- Não regera depoimentos: lista como pendência (nome e print em PT não passam).
- Não é revisão de nativo: o LEIA-ME-ES lista as 4 ou 5 palavras que mais marcam a oferta como local.

## Erros comuns

- Traduzir a página antes do glossário e depois "ajustar" no entregável: gera duas versões do mesmo termo.
- Mandar o mockup PT para o Codex "traduzir": o modelo reescreve o texto. O prompt precisa dos pares
  PT→ES explícitos (por região), lidos do motor do mockup ou da imagem com dupla conferência.
- Mockup completo gerado antes dos bônus ES: ele redesenha os bônus. Ordem é dependência, não sugestão.
- Esquecer as capas 1:1 dos bumps e o carrossel: aparecem no checkout e na página, em PT.
