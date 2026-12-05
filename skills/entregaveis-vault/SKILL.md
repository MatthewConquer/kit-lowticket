---
name: entregaveis-vault
description: 'Cofre de estilos de entregável: destila o estilo de uma referência e devolve prompt de imagem fechado para outro nicho; monta o PDF final como livro com ISBN. Use em "prompt de entregável no estilo X para Y", "quais estilos eu tenho no vault?", "adiciona esse entregável ao vault", "que estilo serve para essa oferta?".'
---

# Entregáveis Vault — Cofre de Estilo de Entregável

Fábrica de **prompts de imagem**. A skill não gera imagem nem layout: ela lê as imagens de referência de um entregável, destila o estilo em texto, e devolve um **prompt fechado** para você colar num modelo de imagem junto com a referência anexada.

O resultado é uma folha nova, de qualquer nicho, com a cara idêntica ao entregável de referência.

## Quando usar

- "**gera um prompt de entregável no estilo {nome-do-estilo} para {nicho}**"
- "**quais estilos eu tenho no vault?**"
- "**quero uma folha no estilo {nome-do-estilo} com {conteúdo}**"
- "**adiciona esse entregável novo ao vault**" (com imagens de referência)
- "**analisa esse material e me diz para quem ele fala**"
- "**que estilo do vault serve para essa oferta?**" / "**esse entregável encaixa em que tipo de oferta?**"

## Estrutura

```
entregaveis-vault/                 ← repositório "vault-motor": compartilhado, só método e código
├── SKILL.md                       ← este arquivo
├── LEIA-ME-COLABORADOR.md         ← como uma pessoa nova entra no vault
├── motor/montar_livro.py          ← monta o PDF final como livro ABNT/CBL (ISBN)
├── motor/sincronizar.py           ← sincroniza o motor e cada cofre com o GitHub
├── references/padrao-livro.md     ← o padrão editorial, o manifesto e o CDD por nicho
├── references/sincronizacao.md    ← puxar, publicar, status, entrar, criar; conflito
├── references/ingestao.md         ← modo INGESTÃO: do link às peças, ESTILO.md, pré-recomendação
├── references/protocolo-verificacao.md ← Regras 1 a 6 e o checklist de fechamento
├── references/emissao.md          ← modo EMISSÃO: regime de layout, anatomia do prompt, ChatGPT
├── references/modo-livro.md       ← modo LIVRO: do manifesto ao PDF com ISBN
└── estilos/                       ← NÃO versionado pelo motor: cada pasta é um repositório próprio
    └── {dono}/                    ← o cofre de UMA pessoa (repositório privado dela)
        ├── INDEX.md               ← catálogo dos estilos desse cofre
        └── {nome-do-estilo}/
            ├── ESTILO.md          ← a receita destilada + leitura do material
            ├── PROMPT-BASE.md     ← o molde do prompt, com lacunas
            └── refs/
                ├── paginas/       ← folhas do entregável (a referência principal)
                ├── capas-bonus/   ← capas de bônus
                ├── mockups/       ← mockups 3D de caixa/tablet
                └── icones/        ← ícones soltos, quando houver
```

**Um cofre por pessoa.** O motor é de todos; os estilos são de quem os ingeriu. Cada pessoa vê o próprio
cofre e os cofres a que recebeu acesso no GitHub, e mais ninguém vê o dela. Os estilos disponíveis numa
máquina são a união de todos os `estilos/*/INDEX.md` presentes. Para citar um estilo, o nome basta; se o
mesmo nome existir em dois cofres, use `{dono}/{nome}`.

O **seu cofre** é a pasta de `estilos/` em que você tem escrita (normalmente a única com o seu nome).
Ingestão sempre grava nele; nunca grave no cofre de outra pessoa.

## Sincronização (sempre, sem o usuário pedir)

- **Antes de qualquer uso** (listar estilos, gerar prompt, ingerir): `python motor/sincronizar.py puxar`.
- **Depois de ingerir ou alterar um estilo**: `python motor/sincronizar.py publicar "ingere estilo {nome}"`.
- Status, entrar no cofre de outra pessoa, criar o seu, conflito: `references/sincronizacao.md`.

## Os três modos

### Modo INGESTÃO — criar ou atualizar um estilo

Leia `references/ingestao.md` e `references/protocolo-verificacao.md` antes de começar.

1. **Passo 0, do link às peças:** renderize a página (não baixe o HTML cru), separe o entregável por
   proporção, tente o original antes do derivado, confirme o grupo com o usuário antes de gravar.
2. Salve em `estilos/{seu-cofre}/{nome}/refs/` e **leia todas as imagens** (mínimo três, espalhadas).
3. Escreva o `ESTILO.md` na ordem fixa da referência (pré-recomendação de oferta por último na escrita,
   primeira no arquivo), aplicando as Regras 1 a 5 do protocolo.
4. Escreva o `PROMPT-BASE.md` com as lacunas do nicho e registre no `INDEX.md` do seu cofre (coluna
   **Encaixe de oferta**).
5. Passe o **checklist de fechamento** abaixo; depois `publicar`.

### Modo EMISSÃO — gerar o prompt

Leia `references/emissao.md` neste passo.

1. Leia o `ESTILO.md` e o `PROMPT-BASE.md` do estilo pedido. Chegou com a oferta e não com o estilo:
   escolha pela **Pré-recomendação de oferta** (ou pela coluna *Encaixe de oferta* do `INDEX.md`) e diga por quê.
2. **Pergunte ao usuário o regime de layout da série** (layout único × rotativo). É decisão dele, não sua.
3. Escolha os valores das dimensões rotativas, paleta antes de tudo (série: uma por peça, com tabela de controle).
4. Preencha as lacunas com o nicho e o conteúdo, na anatomia fixa: âncora → estilo → conteúdo → restrições.
5. Entregue o prompt **fechado, pronto para colar**, e diga qual imagem de `refs/paginas/` anexar
   (a que carrega a paleta escolhida).

### Modo LIVRO — o PDF final sai como publicação, não como pilha de imagens

Leia `references/modo-livro.md` e `references/padrao-livro.md` neste passo: manifesto JSON →
`python motor/montar_livro.py manifesto.json` → auditoria da Fase 11 → ISBN quando houver.

### Regra 6 — quando o usuário traz a peça gerada

Compare com a referência elemento a elemento e registre no "Histórico de correções" do `ESTILO.md`
(detalhe em `references/protocolo-verificacao.md`). Nunca corrija removendo o elemento; mude só o
atributo que falhou; confira se a referência não faz o contrário antes de gravar regra nova.

### Checklist de fechamento

Antes de dar um `ESTILO.md` por pronto, responda em voz alta:

1. Li três referências ou mais, espalhadas pelo conjunto?
2. Montei a tabela invariante × rotativo?
3. Catalogar os valores de cada dimensão rotativa — fiz, com hex medido?
4. Declarei a **relação estrutural** entre os blocos, com a geometria da ligação?
5. Nomeei a classe tipográfica do corpo e do título, da lista fechada?
6. Nomeei a técnica de cada ilustração da folha, da lista fechada?
7. Declarei espessura de traço em px e proporções em porcentagem?
8. Toda regra que declarei sobreviveu à busca por contraexemplo?
9. Alguma palavra da lista de proibidas sobrou nos campos de especificação visual?
10. A pré-recomendação de oferta tem os seis itens, cada "transporta para" passa no teste da unidade, e o "não encaixa" aponta para outro estilo do vault quando existe um?

## Regras

- **Nunca escreva um ESTILO.md sem ter lido as imagens.** Descrição de memória gera prompt genérico.
- **O texto do entregável vai literal, entre aspas, no bloco de conteúdo.** Modelo de imagem erra texto solto: dar a string exata reduz muito o erro. Avise o usuário para conferir números e nomes técnicos na imagem gerada — em material de saúde isso não é opcional.
- **Um estilo serve vários nichos.** um estilo de pôster de varejo atende qualquer loja física; um estilo de card de consulta atende qualquer conteúdo que caiba em campos fixos. Não crie estilo novo por nicho, só por linguagem visual diferente.
- **As referências são material de terceiros.** Servem para extrair linguagem visual — grade, paleta, tipografia, estrutura. Não reproduza logotipo, marca, nome de produto nem texto do concorrente na peça gerada.
- **Escolha a referência anexa pela paleta, não só pela densidade.** A imagem anexada ancora a cor com mais força que o texto do prompt. Entre duas folhas de paleta certa, prefira a mais densa.
- **Numa série, rode a paleta.** Oito peças na mesma cor parecem a mesma peça reimpressa — é o oposto da sensação de coleção que o entregável precisa vender.

## Gotchas

- **Carrossel carrega imagem sob demanda:** um fetch simples pega as duas ou três primeiras e perde o resto.
- **CDN serve versão redimensionada** e guarda a original atrás de um parâmetro de tamanho (às vezes 1536 ou 2048 em vez de 900).
- **A página serve ~900px no lado maior:** hex, proporções e estrutura sobrevivem; espessura de traço em px
  não (é sub-pixel). Registre razão, e escreva no `ESTILO.md` quando a resolução não permitiu medir.
- **O carrossel é vitrine, não amostra:** dimensões rotativas ficam subrepresentadas (ressalva obrigatória).
- **A paleta é quase sempre rotativa;** travá-la faz a série parecer a mesma folha reimpressa.
- **Variação que parece regra não é:** a cor parecia codificar a categoria e não codificava. Procure o contraexemplo.
- **Modelo de imagem sempre aceita a permissão de omitir:** toda cláusula de escape vira o comportamento padrão.
- **Duas descrições parciais de um elemento viram um híbrido** que não existe no material: nomeie as
  variantes e proíba a fusão.
- **Frases genéricas do prompt fixam a camada que você soltou** ("mesma organização espacial da referência").
- **"1024x1536" em prompt de papel entrega 0,667**, 6% mais alto que A4: use cm + proporção + pixels.
- **O ChatGPT "melhora" o layout e enxuga blocos:** toda restrição fecha com a ordem anti-reinterpretação.
- **`sincronizar.py puxar` publica primeiro qualquer alteração local não publicada,** inclusive deste
  SKILL.md e de `references/`: mudar o motor é publicar para todos os colaboradores no próximo uso.
