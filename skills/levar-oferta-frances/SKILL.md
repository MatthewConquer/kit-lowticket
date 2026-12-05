---
name: levar-oferta-frances
description: Use quando o usuário disser "leva a oferta X para o francês", "versão em francês da oferta inteira", "quero rodar X na França/no Québec/na Bélgica", "traduz a oferta para francês", ou pedir a página, os entregáveis, os bônus, os order bumps e os mockups de uma oferta em francês. Também para uma peça isolada em francês (só a página, só um entregável, só os mockups): esta skill tem os próprios scripts de cada fase. Não é a skill LATAM: espanhol continua em levar-oferta-latam.
---

# Levar Oferta para o Francês

Irmã independente da `levar-oferta-latam`: mesma ordem de fases, mesma regra de fonte de verdade e as
mesmas travas, mas com **scripts próprios** nesta pasta e um módulo comum (`scripts/fr_comum.py`) que
sabe o que o pipeline espanhol não sabia: milhar com espaço (`20 000`), tipografia francesa (espaço antes
de `; : ! ?` e de `% €`), `« »` como aspa do idioma, `mais`/`ou`/`dos` como palavras francesas, e o
regionalismo que muda de sinal entre França e Québec. Só reutiliza o `pacote.py` do `pacote-codex`.

País âncora padrão: **França** (`fr-FR`, EUR, `vous`). Québec, Bélgica e Suíça via `--pays QC|BE|CH`
(`references/pays-fr.md`). A decisão fica no manifesto.

## A ordem, e o que trava a passagem

Todos os comandos abaixo rodam a partir de `~/.claude/skills/levar-oferta-frances/scripts/`.

```
0. INVENTÁRIO    python inventariar.py "<pasta PT da página>" "<Oferta>" [--pays FR] [--fr "<pasta FR>"]
                 -> Downloads\FR - <Oferta>\MANIFESTO.json : página, imagens da página (classificadas),
                    entregáveis do catalogue.json, país/moeda/tratamento, etapas com status.
                 TRAVA: nenhuma imagem "outro" sem classificação; peça nova (bump, bônus) entra no
                 references/catalogue.json ANTES; tratamento (tu/vous) e moeda decididos e gravados.

1. VOCABULÁRIO   references/recherche-vocabulaire.md (30 a 60 min, uma vez por oferta): leitura de fontes
                 do país na web, termo a termo; sem Trends, sem scraper.
                 -> references/glossaire-<nicho>-fr.md nesta skill, com fonte por termo.
                 TRAVA: os 15 a 25 termos-chave decididos ANTES de qualquer pt-fr.json.

2. PÁGINA        python extrair.py <pt>/index.html <fr>/pt-fr.json
                 (assistente preenche o JSON: references/prompt-de-traduction.md + glossários)
                 python aplicar.py <pasta_pt> <pasta_fr> <fr>/pt-fr.json [fr-FR] [--numeros-iguais]
                 -> lang trocado, tipografia francesa inserida, lista de risco (tem que dar 0), H1 medido,
                    e a lista "números diferentes do PT", segmento a segmento.
                 TRAVA: risco 0, H1 <= 100, cada número diferente do PT explicado (ticket e parcelamento
                 mudam de propósito; prova social e dose não), LEIA-ME-FR.txt com o que a página promete
                 em imagem.

3. ENTREGÁVEIS   python orquestrar.py status | extrair <id> | pendentes <id> 200 | aplicar <id>
                 Fonte .txt/.py/.vb -> pt-fr.json -> aplicar (números iguais, risco 0) -> pacote -> rodar_codex.py.
                 Peça sem fonte (PDF só imagem): traduzir_pagina.py (rota página própria).
                 TRAVA: catalogue.json com "imagens geradas" em todas as peças do manifesto; 3 páginas de
                 cada conferidas contra o .txt (acentos e cedilhas inclusive); livro FR montado.

4. MOCKUPS       references/mockups-fr.md: pacote "FR - <Oferta>\Mockups FR" pela rota página própria com
                 TIPO="mockup". Ordem: bônus -> principal -> completo. Depoimentos não se traduzem: regeram.
                 python traduzir_pagina.py "FR - <Oferta>\Mockups FR" mk_bonus,mk_principal,mk_completo
                 TRAVA: nenhuma imagem da página FR com texto em português; fundo transparente onde o PT era.

5. CARGA         python carregar_imagens.py "<Oferta>": saida/ -> .webp com o NOME que a página usa, em
                 <pagina-fr>/images/ e <pagina-fr>/imagens-fr/ (sobrevive ao aplicar.py).
                 TRAVA: inventariar.py status sem pendência; página FR servida e olhada em 390 px.
```

> **Dentro do motor (fluxos levar-idioma, completar-entregavel-idioma e produzir-bonus-idioma), quem define o escopo é o prompt do passo, não esta lista.** No levar-idioma a fase 3 é só a PRIMEIRA FASE do entregável principal (as 30 páginas da lista Primeira fase do docs/08-entregavel.md); o resto do entregável é do completar-entregavel-idioma e o miolo dos bônus (src/bonus/, Bonus/) é do produzir-bonus-idioma, que o operador libera pelo painel. As TRAVAS acima (imagens geradas em todas as peças, livro montado) valem para a oferta inteira ao fim dos três fluxos, nunca para um passo: não adiante trabalho de outro passo para fechar uma trava, e não rode o rodar_codex.py dentro de um passo do motor (gerar imagem é passo próprio).

## Quem faz o quê

| Peça | Script / referência | Fonte de verdade |
|---|---|---|
| O que é francês (país, números, tipografia, risco) | `scripts/fr_comum.py` | `references/pays-fr.md` |
| Manifesto e status | `scripts/inventariar.py` | `FR - <Oferta>\MANIFESTO.json` |
| Glossário do nicho | `references/recherche-vocabulaire.md` | `references/glossaire-<nicho>-fr.md` |
| Página | `scripts/extrair.py`, `scripts/aplicar.py` | `<pagina-fr>/pt-fr.json` |
| Entregáveis | `scripts/orquestrar.py` (+ `aplicar_prompts.py`, `aplicar_py.py`, `aplicar_vb.py`) | `pt-fr.json` por peça, `references/catalogue.json`, `rotulos-fr.json` |
| Mockups, capas, PDF sem fonte | `scripts/traduzir_pagina.py` com `TIPO="mockup"` | `Mockups FR/scripts/<mod>.py` (pares PT→FR por região) |
| Conferência de pacote | `scripts/conferir_fr.py <pasta> [--pays]` | (o `pacote.py conferir --idioma es` não serve para FR) |
| Carga na página | `scripts/carregar_imagens.py` | o manifesto |
| Livro FR | `references/livre-fr.md`, builds: `references/builds-fr.md` | manifesto do livro |

## Regras que atravessam tudo

1. **Termo decidido uma vez vale para todas as peças.** Página, card, bônus, bump e mockup usam a mesma
   palavra. O glossário do nicho é a única fonte.
2. **Nenhum número muda.** Só o milhar ganha espaço (`20.000` → `20 000`); a vírgula decimal já é
   francesa. Os scripts dos entregáveis abortam se o conjunto de números de uma peça diferir do PT.
   Na **página**, ticket e parcelamento mudam de propósito: o `aplicar.py` imprime a lista "números
   diferentes do PT" segmento a segmento, e cada linha precisa de explicação. `--numeros-iguais`
   transforma a lista em reprova, depois que o ticket já estiver certo. (Até 22/09/2026 a página não
   conferia número nenhum: `3.000 alunos` podia virar `4.000` calado.)
3. **Texto desenhado é fonte de verdade.** Prompt de imagem é gerado de `.py`/`.json`; corrigir é editar
   a fonte e rodar de novo, nunca editar o `.txt`.
4. **A página não promete em francês o que mostra em português.** Toda imagem com texto entra no
   manifesto e sai em FR antes de subir tráfego.
5. **Tipografia é do script.** Espaços antes de pontuação e de `% €`, e no milhar, são inseridos pelo
   `aplicar`. O que é seu: `« »` no lugar de aspas retas (aspa reta em texto FR reprova), acentos em
   maiúsculas, `œ`.
6. **Um tratamento só.** `vous` (padrão) ou `tu`, decidido no manifesto e igual em todas as peças.
7. **Sem travessão** em texto desenhado; **R$**, **Pix**, **boleto**, **Lei 9.610** nunca aparecem;
   regionalismo do outro país é risco (quebequismo na França, anglicismo no Québec).

## O que a skill NÃO faz

- Não decide o ticket, a moeda, nem o gateway: o manifesto guarda a decisão do usuário.
- Não regera depoimentos: lista como pendência (nome e print em PT não passam).
- Não é revisão de nativo: o LEIA-ME-FR lista as 4 ou 5 palavras que mais marcam a oferta como local.
- Não mexe nas skills LATAM nem no `pacote.py`.

## Erros comuns

- Traduzir a página antes do glossário e depois "ajustar" no entregável: gera duas versões do mesmo termo.
- Aspa reta dentro do texto francês: a conferência lê `"..."` como delimitador do texto desenhado; use « ».
- Mandar o mockup PT para o Codex "traduzir": o modelo reescreve o texto. O prompt precisa dos pares
  PT→FR explícitos (por região).
- Mockup completo gerado antes dos bônus FR: ele redesenha os bônus. Ordem é dependência.
- Esquecer que o francês cresce 15 a 20 %: H1 acima de 100 caracteres, capa 1:1 com título cortado.
- Calco do português no jargão do nicho (`élagage` onde o ofício diz `taille`): o glossário decide.
- Misturar `tu` na página e `vous` no entregável.

## Validação (20/09/2026)

Fixture de página, prompt e mockup em `_fixture/fr` (pasta de rascunho fora da árvore da oferta): os scripts LATAM reprovavam a tradução francesa
correta (`mais` e `ou` acusados como português; `20 000` lido como `20`); os desta skill aceitam a versão
correta e reprovam número trocado, palavra portuguesa, aspa reta e regionalismo do país errado. Ainda não
validada numa oferta real: a primeira oferta em francês preenche `recherche-vocabulaire.md` (fontes) e
confirma os termos marcados "(a confirmar)" nos glossários.
