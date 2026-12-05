---
name: levar-oferta-ingles
description: Use quando o usuário disser "leva a oferta X para o inglês", "versão em inglês da oferta inteira", "quero rodar X nos EUA/no Reino Unido/na Austrália", "traduz a oferta para inglês", "vou escalar essa oferta gringa", ou pedir a página, os entregáveis, os bônus, os order bumps e os mockups de uma oferta em inglês. Também para uma peça isolada em inglês (só a página, só um entregável, só os mockups): esta skill tem os próprios scripts de cada fase. Não é a skill LATAM nem a de francês: espanhol continua em levar-oferta-latam e francês em levar-oferta-frances. Para trazer uma oferta gringa PARA o português, é levar-oferta-portugues.
---

# Levar Oferta para o Inglês

Irmã independente da `levar-oferta-frances`: mesma ordem de fases, mesma regra de fonte de verdade e as
mesmas travas, mas com **scripts próprios** nesta pasta e um módulo comum (`scripts/en_comum.py`) que
sabe o que nem o pipeline espanhol nem o francês sabiam: o inglês **inverte os dois separadores de
número**, cola a moeda antes do valor, cola a pontuação (o oposto do francês), encolhe o texto em vez
de esticá-lo, e tem um órgão que fiscaliza o anúncio. Só reutiliza o `pacote.py` do `pacote-codex`.

País âncora padrão: **Estados Unidos** (`en-US`, USD, grafia americana). Reino Unido, Austrália e
Canadá via `--pais GB|AU|CA` (`references/paises-en.md`). A decisão fica no manifesto.

> Status: os scripts estão validados em fixture (ver **Validação**), não numa oferta real. A primeira
> oferta em inglês preenche `pesquisa-vocabulario-en.md` e confirma os termos do glossário.

## A ordem, e o que trava a passagem

Todos os comandos abaixo rodam a partir de `~/.claude/skills/levar-oferta-ingles/scripts/`.

```
0. INVENTÁRIO    python inventariar.py "<pasta PT da página>" "<Oferta>" [--pais US] [--en "<pasta EN>"]
                 -> Downloads\EN - <Oferta>\MANIFESTO.json : página, imagens da página (classificadas),
                    entregáveis do catalogo.json, país/moeda/grafia, etapas com status.
                 TRAVA: nenhuma imagem "outro" sem classificação; peça nova (bump, bônus) entra no
                 references/catalogo.json ANTES; país, moeda e GRAFIA (US x UK) decididos e gravados.

1. VOCABULÁRIO   references/pesquisa-vocabulario-en.md (30 a 60 min, uma vez por oferta): leitura de
                 fontes do país na web, termo a termo; sem Trends, sem scraper.
                 -> references/glossario-<nicho>-en.md nesta skill, com fonte por termo.
                 TRAVA: os 15 a 25 termos-chave decididos ANTES de qualquer pt-en.json, mais as três
                 decisões que só o inglês pede: grafia, Title Case x sentence case, métrico x imperial.

2. PÁGINA        python extrair.py <pt>/index.html <en>/pt-en.json
                 (assistente preenche o JSON: references/prompt-de-traducao-en.md + glossários)
                 python aplicar.py <pasta_pt> <pasta_en> <en>/pt-en.json [en-US] [--numeros-iguais]
                 -> lang trocado, tipografia inglesa inserida, lista de risco (tem que dar 0), H1 medido,
                    e a lista "números diferentes do PT", segmento a segmento.
                 TRAVA: risco 0, cada número diferente do PT explicado (ticket e unidade mudam de
                 propósito; prova social e dose não), LEIA-ME-EN.txt com o que a página promete em imagem.

3. ENTREGÁVEIS   python orquestrar.py status | extrair <id> | pendentes <id> 200 | aplicar <id>
                 Fonte .txt/.py/.vb -> pt-en.json -> aplicar (números iguais, risco 0) -> pacote -> rodar_codex.py.
                 Peça sem fonte (PDF só imagem): traduzir_pagina.py (rota página própria).
                 TRAVA: catalogo.json com "imagens geradas" em todas as peças do manifesto; 3 páginas de
                 cada conferidas contra o .txt (nenhum acento sobrando); livro EN montado.

4. MOCKUPS       references/mockups-en.md: pacote "EN - <Oferta>\Mockups EN" pela rota página própria com
                 TIPO="mockup". Ordem: bônus -> principal -> completo. Depoimentos não se traduzem: regeram.
                 python traduzir_pagina.py "EN - <Oferta>\Mockups EN" mk_bonus,mk_principal,mk_completo
                 TRAVA: nenhuma imagem da página EN com texto em português; fundo transparente onde o PT
                 era; composição conferida (o inglês encolhe e deixa faixa morta).

5. CARGA         python carregar_imagens.py "<Oferta>": saida/ -> .webp com o NOME que a página usa, em
                 <pagina-en>/images/ e <pagina-en>/imagens-en/ (sobrevive ao aplicar.py).
                 TRAVA: inventariar.py status sem pendência; página EN servida e olhada em 390 px.

6. COMPLIANCE    references/paises-en.md, seção "Compliance": disclaimer de resultado, depoimento real,
                 promessa de cura, earnings claim, garantia que o checkout honra.
                 TRAVA: o LEIA-ME-EN.txt lista o que falta; nada disso sobe em tráfego sem decisão sua.
                 A skill marca, não escreve o disclaimer e não substitui advogado do país.
```

> **Dentro do motor (fluxos levar-idioma, completar-entregavel-idioma e produzir-bonus-idioma), quem define o escopo é o prompt do passo, não esta lista.** No levar-idioma a fase 3 é só a PRIMEIRA FASE do entregável principal (as 30 páginas da lista Primeira fase do docs/08-entregavel.md); o resto do entregável é do completar-entregavel-idioma e o miolo dos bônus (src/bonus/, Bonus/) é do produzir-bonus-idioma, que o operador libera pelo painel. As TRAVAS acima (imagens geradas em todas as peças, livro montado) valem para a oferta inteira ao fim dos três fluxos, nunca para um passo: não adiante trabalho de outro passo para fechar uma trava, e não rode o rodar_codex.py dentro de um passo do motor (gerar imagem é passo próprio).

## Quem faz o quê

| Peça | Script / referência | Fonte de verdade |
|---|---|---|
| O que é inglês (país, números, tipografia, risco) | `scripts/en_comum.py` | `references/paises-en.md` |
| Manifesto e status | `scripts/inventariar.py` | `EN - <Oferta>\MANIFESTO.json` |
| Glossário do nicho | `references/pesquisa-vocabulario-en.md` | `references/glossario-<nicho>-en.md` |
| Glossário geral e falsos amigos | — | `references/glossario-en.md` |
| Página | `scripts/extrair.py`, `scripts/aplicar.py` | `<pagina-en>/pt-en.json` |
| Entregáveis | `scripts/orquestrar.py` (+ `aplicar_prompts.py`, `aplicar_py.py`, `aplicar_vb.py`) | `pt-en.json` por peça, `references/catalogo.json`, `rotulos-en.json` |
| Mockups, capas, PDF sem fonte | `scripts/traduzir_pagina.py` com `TIPO="mockup"` | `Mockups EN/scripts/<mod>.py` (pares PT→EN por região) |
| Conferência de pacote | `scripts/conferir_en.py <pasta> [--pais]` | (o `pacote.py conferir --idioma es` não serve para EN) |
| Carga na página | `scripts/carregar_imagens.py` | o manifesto |

## Regras que atravessam tudo

1. **Termo decidido uma vez vale para todas as peças.** Página, card, bônus, bump e mockup usam a mesma
   palavra. O glossário do nicho é a única fonte.
2. **Nenhum número muda — com uma exceção nomeada.** Os separadores invertem (`20.000` → `20,000`,
   `1,1` → `1.1`) mas o valor é o mesmo, e os scripts dos entregáveis abortam se o conjunto diferir do
   PT. Na **página**, ticket e unidade mudam de propósito: o `aplicar.py` imprime a lista "números
   diferentes do PT" segmento a segmento, e cada linha precisa de explicação. `--numeros-iguais`
   transforma a lista em reprova, depois que o ticket já estiver certo.
3. **Texto desenhado é fonte de verdade.** Prompt de imagem é gerado de `.py`/`.json`; corrigir é editar
   a fonte e rodar de novo, nunca editar o `.txt`.
4. **A página não promete em inglês o que mostra em português.** Toda imagem com texto entra no
   manifesto e sai em EN antes de subir tráfego.
5. **Tipografia é do script.** Moeda antes e colada (`$19.90`), `20%` colado, pontuação colada, aspas
   curvas e apóstrofo tipográfico são inseridos pelo `aplicar`. O que é seu: Title Case x sentence case,
   e a grafia do país.
6. **Uma grafia só.** US (padrão) ou UK/AU/CA, decidida no manifesto e igual em todas as peças. O
   `aplicar` reprova a outra.
7. **Contração sempre.** `you'll`, `don't`, `it's`. A ausência é o tell número 1 de tradução; o
   `avisos()` marca, e é você que corrige.
8. **Sem travessão.** Em copy de venda americana de 2026, `—` lê como texto de IA. É risco, não aviso.
9. **Acento é risco.** O inglês praticamente não tem: um acento é português sobrando. As exceções
   legítimas (café, résumé, nome próprio) estão em `en_comum.ACENTO_OK`; nome da oferta entra lá.
10. **R$, Pix, boleto, Lei 9.610, ANVISA** nunca aparecem; nem moeda de outro país
    (`£` numa página americana, `$` numa britânica).

## O que a skill NÃO faz

- Não decide o ticket, a moeda, nem o gateway: o manifesto guarda a decisão do usuário. Ticket
  americano não é ticket brasileiro convertido pelo câmbio; é ticket de mercado, decidido por você.
- Não regera depoimentos: lista como pendência (nome e print em PT não passam, e nos EUA depoimento
  precisa ser real e verificável).
- Não escreve os disclaimers de compliance nem substitui advogado do país: marca o que falta.
- Não é revisão de nativo: o LEIA-ME-EN lista as 4 ou 5 palavras que mais marcam a oferta como local.
- Não mexe nas skills LATAM e francesa nem no `pacote.py`.

## Erros comuns

- Traduzir a página antes do glossário e depois "ajustar" no entregável: gera duas versões do mesmo termo.
- **Ler `1,1` com régua inglesa.** `1,1 mg/kg` virando `1,100 mg/kg` é o erro mais caro desta skill; o
  `valores()` existe para isso e confere as duas convenções.
- **Converter o ticket pelo câmbio.** R$ 97 não é $19. O preço americano é decisão de posicionamento,
  e é a única mudança de número que a página aceita sem ser erro — mas precisa estar no manifesto.
- Misturar grafia: `color` na página e `colour` no bônus. O `aplicar` pega na página; no entregável só
  pega se você rodar com o mesmo `--pais`.
- Traduzir o depoimento brasileiro com nome americano: além de não converter, é infração de FTC.
- Deixar `—` porque "em inglês pode": pode na gramática, não na regra desta skill.
- Manter a headline do tamanho da portuguesa: o inglês encolhe, e headline curta demais perde peso.
  Reescreva com número e especificidade, não encurte.
- Esquecer que o britânico espera **preço com VAT** e o americano **preço sem sales tax**.
- Mandar o mockup PT para o Codex "traduzir": o modelo reescreve o texto. O prompt precisa dos pares
  PT→EN explícitos (por região).
- Mockup completo gerado antes dos bônus EN: ele redesenha os bônus. Ordem é dependência.

## Validação (22/09/2026)

Fixture em `_fixture/en` (pasta de rascunho fora da árvore da oferta). `en_comum.py` foi testado contra as armadilhas do inglês e **não acusa**
copy inglesa correta que contém `data`, `real`, `tempo`, `no`, `do`, `via`, `so`, `ate`, `bonus`,
`item`, `.com`, `4.2`, `1.3`, `café` e `résumé` — zero falso-positivo. E **acusa**: palavra portuguesa,
acento fora da lista, `R$`, Pix/boleto/Lei, travessão, moeda do país errado, grafia britânica numa
página americana e vice-versa.

O ciclo da página roda ponta a ponta: `extrair.py` → `pt-en.json` → `aplicar.py` devolve
`lang="en-US"`, `20.000`→`20,000`, `1,1`→`1.1`, `19,90 $`→`$19.90`, `20 %`→`20%`, `<script>` intacto,
risco 0 e saída 0 na tradução correta; risco 3 e saída 1 na tradução com português e grafia britânica.

O `aplicar.py` desta skill tem uma conferência que **o francês não tem**: números segmento a segmento
na página. No francês, `3.000 alunos` podia virar `4.000` sem reclamação — só os entregáveis conferiam.
Vale a pena portar para a `levar-oferta-frances` e para a LATAM.
