---
name: levar-oferta-portugues
description: Use quando o usuário disser "traz essa oferta pro português", "achei uma oferta gringa e quero rodar no Brasil", "traduz essa página pro BR", "versão brasileira dessa oferta", "importa essa oferta", ou colar o link de uma página de vendas em inglês, espanhol ou francês pedindo a versão em português. Também para uma peça isolada em português (só a página, só um entregável, só os mockups): esta skill tem os próprios scripts de cada fase. É a direção inversa das irmãs: aqui o português é o destino. Para levar a SUA oferta brasileira para fora, são levar-oferta-latam (espanhol), levar-oferta-frances e levar-oferta-ingles.
---

# Levar Oferta para o Português (trazer de fora para o Brasil)

Irmã independente das `levar-oferta-frances` e `levar-oferta-ingles`: **mesma ordem de fases, mesmos
scripts, mesmas travas**, com um módulo comum (`scripts/pt_comum.py`) próprio. A única diferença é a
mão da tradução: as irmãs levam a sua oferta para fora, esta traz uma oferta de fora para o Brasil.
Só reutiliza o `pacote.py` do `pacote-codex`.

O que o `pt_comum.py` sabe e os outros não sabiam:

- **Lê três convenções de número e converte para a brasileira.** `20,000` (EN), `20 000` (FR) e
  `20.000` (ES-ES) são o mesmo valor; `1.1` vira `1,1`. `valores()` compara os três, então a trava de
  "nenhum número muda" continua valendo apesar de a origem variar.
- **A lista de risco inverte.** Não é "sobrou português": é sobrou inglês, espanhol ou francês. Mais
  moeda estrangeira, órgão de fora (FDA, USDA, RCVS, COFEPRIS), pagamento de fora (Klarna, Zelle,
  Bizum, SEPA) e medida imperial.
- **Conhece o estrangeirismo que já é português.** `checkout`, `download`, `link`, `login`, `kit`,
  `case`, `online`, `copy` não são vazamento: são a palavra certa numa página brasileira.
- **Tipografia brasileira:** `R$ 19,90` (símbolo antes, **com** espaço, ao contrário do inglês),
  `20%` colado, aspas retas, sem espaço antes de `; : ! ?`.

Idioma de origem padrão: **inglês** (`--origem EN`). Espanhol e francês via `--origem ES|FR`; o
`capturar.py` detecta e sugere. A decisão fica no manifesto.

> Status: os scripts estão validados em fixture (ver **Validação**), não numa oferta real.

## A ordem, e o que trava a passagem

Todos os comandos abaixo rodam a partir de `~/.claude/skills/levar-oferta-portugues/scripts/`.

```
0. INVENTÁRIO    python capturar.py <url> "<Oferta>" [--origem EN|ES|FR]
                 python capturar.py --local "<pasta já baixada>" "<Oferta>"   (depois de clone-website)
                 -> Downloads\BR - <Oferta>\origem\ + ORIGEM.json + RELATORIO.txt: idioma detectado,
                    H1, TODOS os números da página (título e meta inclusive) e as imagens com texto.

                 python inventariar.py "<pasta origem>" "<Oferta>" [--origem EN] [--br "<pasta BR>"]
                 -> Downloads\BR - <Oferta>\MANIFESTO.json : página, imagens classificadas, entregáveis
                    do catalogo.json, idioma de origem, ticket/moeda, etapas com status.
                 TRAVA: nenhuma imagem "outro" sem classificação; peça nova (bump, bônus) entra no
                 references/catalogo.json ANTES; ticket em BRL e gateway decididos e gravados.

1. VOCABULÁRIO   references/pesquisa-vocabulario-br.md (30 a 60 min, uma vez por oferta): como o
                 brasileiro do nicho FALA, não como o dicionário traduz; leitura de fontes na web,
                 termo a termo; sem Trends, sem scraper.
                 -> references/glossario-<nicho>-br.md nesta skill, com fonte por termo.
                 TRAVA: os 15 a 25 termos-chave decididos ANTES de qualquer origem-pt.json.

2. PÁGINA        python extrair.py <origem>/index.html <br>/origem-pt.json
                 (assistente preenche o JSON: references/prompt-de-traducao-br.md + glossários)
                 python aplicar.py <pasta_origem> <pasta_br> <br>/origem-pt.json [EN|ES|FR] [--numeros-iguais]
                 -> lang="pt-BR", números convertidos, "R$ 19,90", "20%", lista de risco (tem que dar 0),
                    H1 medido, e a lista "números diferentes da origem" segmento a segmento.
                 TRAVA: risco 0, H1 <= 100, cada número diferente da origem explicado (ticket, garantia
                 e unidade mudam de propósito; prova social e dose não), LEIA-ME-BR.txt com o que a
                 página promete em imagem.

3. ENTREGÁVEIS   python orquestrar.py status | extrair <id> | pendentes <id> 200 | aplicar <id>
                 Fonte .txt/.py/.vb -> origem-pt.json -> aplicar (números iguais, risco 0) -> pacote -> rodar_codex.py.
                 Peça sem fonte (PDF só imagem, que aqui é o caso mais comum): traduzir_pagina.py.
                 TRAVA: catalogo.json com "imagens geradas" em todas as peças do manifesto; 3 páginas de
                 cada conferidas contra o .txt (acentos e cedilhas inclusive); livro BR montado.
                 TRAVA extra desta skill: todo dado técnico (prazo, dose, norma, registro) conferido
                 na fonte BRASILEIRA. O número certo lá pode estar errado aqui.

4. MOCKUPS       references/mockups-br.md: pacote "BR - <Oferta>\Mockups BR" pela rota página própria com
                 TIPO="mockup". Ordem: bônus -> principal -> completo. Depoimentos não se traduzem: regeram.
                 python traduzir_pagina.py "BR - <Oferta>\Mockups BR" mk_bonus,mk_principal,mk_completo
                 TRAVA: nenhuma imagem da página BR com texto estrangeiro; fundo transparente onde a
                 origem era; acentos desenhados em CAIXA ALTA (Á, Ã, Ç, Õ).

5. CARGA         python carregar_imagens.py "<Oferta>": saida/ -> .webp com o NOME que a página usa, em
                 <pagina-br>/images/ e <pagina-br>/imagens-br/ (sobrevive ao aplicar.py).
                 TRAVA: inventariar.py status sem pendência; página BR servida e olhada em 390 px.
```

> **Dentro do motor (fluxos levar-idioma, completar-entregavel-idioma e produzir-bonus-idioma), quem define o escopo é o prompt do passo, não esta lista.** No levar-idioma a fase 3 é só a PRIMEIRA FASE do entregável principal (as 30 páginas da lista Primeira fase do docs/08-entregavel.md); o resto do entregável é do completar-entregavel-idioma e o miolo dos bônus (src/bonus/, Bonus/) é do produzir-bonus-idioma, que o operador libera pelo painel. As TRAVAS acima (imagens geradas em todas as peças, livro montado) valem para a oferta inteira ao fim dos três fluxos, nunca para um passo: não adiante trabalho de outro passo para fechar uma trava, e não rode o rodar_codex.py dentro de um passo do motor (gerar imagem é passo próprio).

## Quem faz o quê

| Peça | Script / referência | Fonte de verdade |
|---|---|---|
| O que é português-destino (origem, números, tipografia, risco) | `scripts/pt_comum.py` | `references/adaptacao-br.md` |
| Baixar a página de origem e detectar o idioma | `scripts/capturar.py` | `BR - <Oferta>\ORIGEM.json` |
| Manifesto e status | `scripts/inventariar.py` | `BR - <Oferta>\MANIFESTO.json` |
| Glossário do nicho | `references/pesquisa-vocabulario-br.md` | `references/glossario-<nicho>-br.md` |
| Glossário geral e falsos amigos (EN/ES/FR) | — | `references/glossario-br.md` |
| Página | `scripts/extrair.py`, `scripts/aplicar.py` | `<pagina-br>/origem-pt.json` |
| Entregáveis | `scripts/orquestrar.py` (+ `aplicar_prompts.py`, `aplicar_py.py`, `aplicar_vb.py`) | `origem-pt.json` por peça, `references/catalogo.json`, `rotulos-br.json` |
| Mockups, capas, PDF sem fonte | `scripts/traduzir_pagina.py` com `TIPO="mockup"` | `Mockups BR/scripts/<mod>.py` (pares ORIGEM→PT por região) |
| Conferência de pacote | `scripts/conferir_pt.py <pasta> [--origem]` | (o `pacote.py conferir --idioma es` não serve para BR) |
| Carga na página | `scripts/carregar_imagens.py` | o manifesto |
| Unidade imperial -> métrica (utilitário) | `scripts/conversoes.py converter "<texto>"` | — |

## Regras que atravessam tudo

1. **Termo decidido uma vez vale para todas as peças.** Página, card, bônus, bump e mockup usam a mesma
   palavra. O glossário do nicho é a única fonte.
2. **Nenhum número muda.** Só a convenção segue o Brasil (`20,000`→`20.000`, `1.1`→`1,1`,
   `20 000`→`20.000`). Os scripts dos entregáveis abortam se o conjunto diferir da origem. Na
   **página**, ticket, garantia e unidade mudam de propósito: o `aplicar.py` imprime a lista "números
   diferentes da origem" e cada linha precisa de explicação. `--numeros-iguais` transforma a lista em
   reprova, depois que o ticket já estiver certo.
3. **Texto desenhado é fonte de verdade.** Prompt de imagem é gerado de `.py`/`.json`; corrigir é editar
   a fonte e rodar de novo, nunca editar o `.txt`.
4. **A página não promete em português o que mostra em inglês.** Toda imagem com texto entra no
   manifesto e sai em PT antes de subir tráfego.
5. **Tipografia é do script.** `R$ 19,90`, `20%` colado, milhar com ponto, decimal com vírgula, aspas
   retas. O que é seu: a escolha de manter o estrangeirismo consagrado.
6. **O ticket não é câmbio.** É preço do mercado brasileiro, decidido por você e gravado no manifesto.
7. **Dado técnico volta à fonte brasileira.** Prazo, dose, norma e registro mudam de país. O número
   do guia americano não é o do órgão brasileiro.
8. **Trocar o nome do órgão não transfere a aprovação.** "FDA approved" não vira "aprovado pela
   ANVISA" só por estar em português.
9. **Sem `$`, `£`, `€`, FDA, USDA, FTC, RCVS, GDPR, Klarna, Zelle, Bizum** em nenhuma peça — inclusive
   no `<title>` e na meta description, que os scripts leem justamente por isso.
10. **Depoimento e mockup da origem não atravessam.** Nem traduzidos, nem com nome trocado.

## O que a skill NÃO faz

- Não decide o ticket, a moeda, nem o gateway: o manifesto guarda a decisão do usuário.
- Não regera depoimentos: lista como pendência. Nome, rosto e print são de pessoas reais do outro país,
  e depoimento inventado é CDC art. 37 aqui e FTC lá.
- Não clona layout: para uma cópia fiel de CSS/fontes/JS use a skill `clone-website` e depois
  `capturar.py --local`.
- Não é revisão de nativo nem de advogado: o LEIA-ME-BR lista o que precisa de conferência.
- Não mexe nas skills LATAM, francesa e inglesa nem no `pacote.py`.

## Erros comuns

- **Ler `1.1` com régua brasileira**, ou `20,000` com régua americana. `1,1 mg/kg` virando `1.100 mg`
  é o erro mais caro desta skill; o `valores()` lê as três convenções para isso.
- **Converter o ticket pelo câmbio.** $27 não é R$ 150. É preço de mercado, e é a única mudança de
  número que a página aceita sem ser erro — mas precisa estar no manifesto.
- Traduzir a página antes do glossário e depois "ajustar" no entregável: gera duas versões do mesmo termo.
- **Traduzir `checkout` para "finalização da compra".** Soa pior; é português de página de vendas.
- **Copiar o prazo técnico do material de origem.** Norma e registro mudam de país.
- Manter a garantia de 30 dias sem checar o gateway: a promessa vira obrigação.
- Deixar `$` ou `€` no `<title>` ou na meta description, que não aparecem na tela mas vão para o Google.
- Mandar o mockup da origem para o Codex "traduzir": o modelo reescreve o texto. O prompt precisa dos
  pares ORIGEM→PT explícitos (por região).
- Mockup completo gerado antes dos bônus BR: ele redesenha os bônus. Ordem é dependência.
- Esquecer o acento em CAIXA ALTA no texto desenhado (Á, Ã, Ç, Õ): o modelo omite, e é o erro mais
  comum do mockup em português.
- Esquecer as capas 1:1 dos bumps e o carrossel: aparecem no checkout e na página, em inglês.

## Nota sobre modelar

Traduzir a página inteira ao pé da letra é obra derivada, e uma oferta que sobe com a mesma promessa,
o mesmo mecanismo e a mesma cara compete com um anunciante que já tem pixel maduro. A skill **não
bloqueia** isso — a decisão é sua —, mas o caminho que costuma valer é passar a oferta pelo
`anthropic-skills:extrator-tabela-concepcao` e pelo `anthropic-skills:seletor-pilares-modelagem`
antes da fase 2, decidir qual pilar muda (comunicação, mecanismo ou formato) e traduzir só o que a
decisão mandou manter. Os bônus são o caso mais claro: foram desenhados para a objeção do mercado de
lá, e o `gerador-bonus-mvt` costuma render mais que a tradução.

## Validação (22/09/2026)

Fixture em `C:\tmp\br-fix` (página EN de mentira: `20,000`, `1.1 mg/kg`, `$27.00`, `30-day`, `FDA`,
1 depoimento, um `<script>` com texto).

- `pt_comum.py`: **zero falso-positivo** numa copy brasileira correta cheia de estrangeirismo
  (`checkout`, `download`, `login`, `link`, `kit`, `pack`, `design`, `copy`, `case`, `online`,
  `e-mail`, `base`, `dados reais`, `custo`, `uso`, `usou`, `nota`, `R$ 97,00`, `Pix`). E acusa palavra
  inglesa/espanhola/francesa, acento que o português não tem (`ñ ¿ è œ`), moeda estrangeira, órgão de
  fora, pagamento de fora e medida imperial. `detectar()` acerta EN, ES e FR.
- Números: `20,000` == `20.000` == `20 000`; `1.1` == `1,1`; `1,234.56` == `1.234,56`.
- `capturar.py --local`: detectou `inglês (placar EN 12, ES 0, FR 0)`, listou os números da página
  (título e meta inclusive) e as 3 imagens, separando o depoimento.
- `inventariar.py`: manifesto com as 5 etapas no mesmo formato das irmãs, imagens classificadas
  (principal 1, bonus 1, depoimento 1) e as pendências de ticket, gateway, órgão, garantia e dado técnico.
- `aplicar.py`: `lang="pt-BR"`, `20,000`→`20.000`, `1.1`→`1,1`, `R$ 97,00`, `<script>` intacto,
  risco 0 e saída 0 na tradução correta; risco 3 e saída 1 com inglês sobrando (`already`), `$19.90`
  e `FDA`. A lista "números diferentes da origem" mostrou as duas mudanças de ticket e garantia.
- `conversoes.py converter`: `12 lbs`→`5,4 kg`, `6 ft`→`1,83 m`, `350 °F`→`177 °C`, `8 oz`→`227 g`,
  `5 miles`→`8 km`.

Ainda não validada numa oferta real: a primeira importação preenche `pesquisa-vocabulario-br.md`
(fontes) e confirma os termos do glossário.
