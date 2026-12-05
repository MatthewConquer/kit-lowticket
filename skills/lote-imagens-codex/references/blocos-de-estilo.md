# Blocos de Estilo — Grid / Depoimento / Mockup

São 3 blocos reutilizáveis. Os 2 primeiros (Grid e Depoimento) são **cenas realistas** →
delegue a redação de cada prompt à skill **`ugc-realista`**, injetando a REGRA DE OURO + formato
+ anexo + nome de saída. O 3º (Mockup) é **ilustração sketchnote** → escreva direto com o bloco
abaixo (não usa ugc-realista).

---

## REGRA DE OURO (entra em TODOS os prompts)
> A folha/print que aparece na cena **reproduz EXATAMENTE a imagem anexada** — mesmo título,
> cores, ilustrações e textos. É a página real impressa, nítida e legível. **Não redesenhar,
> não trocar as cores, não inventar outro conteúdo.**

Mais: sem marca d'água, sem logos de marcas reais, sem texto inventado/embaralhado na cena além
da folha. Pessoas **fictícias e não identificáveis**. Formato definido **no gerador**.

---

## 🟦 BLOCO A — GRID / GALERIA DE AMBIENTES (produto em uso)
**Formato 1:1 (quadrado) · sugestão 1024×1024.** 4 cenas lifestyle, foto realista, luz natural,
escritório brasileiro. As 4 cenas canônicas (do template original):

- **Cena 1 — Flat lay (vista de cima):** 2 folhas A4 impressas na mesa de madeira (a **capa** +
  uma **ficha de conteúdo**), com óculos, marca-texto, xícara de café, caneta, celular ao redor.
- **Cena 2 — Na tela do notebook:** a ficha aberta como **PDF em tela cheia** num notebook, café +
  caderno ao lado, escritório desfocado (bokeh).
- **Cena 3 — Nas mãos (1ª pessoa):** duas mãos segurando uma folha A4 impressa acima da mesa
  (teclado, calculadora, café, papéis levemente desfocados).
- **Cena 4 — Capa em pé:** a **capa** apoiada num pequeno suporte de acrílico, mesa arrumada,
  monitor com planilha + plantinha + caneca ao fundo.

→ Passe cada cena pra `ugc-realista` e anexe a(s) imagem(ns) do entregável indicada(s).

---

## 🟩 BLOCO B — DEPOIMENTOS (UGC)
**Formato 4:5 (retrato) · sugestão 1024×1280.** Foto **estilo depoimento real (UGC), como de
celular**: pessoa brasileira sozinha, do peito para cima, olhando pra câmera, **segurando à frente
uma folha A4 impressa virada pra câmera** (levemente inclinada, legível). Iluminação interna
natural, leve imperfeição realista, ambiente coerente com a persona, desfocado ao fundo.

Regras do bloco: 1 pessoa por foto; a persona define idade/roupa/ambiente; a folha = o anexo
(REGRA DE OURO); expressão genuína (sorriso/alívio/confiança).

**Casar persona ↔ ambiente ↔ anexo:**
- RH / Departamento Pessoal → escritório de RH; segura a ficha do tema-RH.
- Contador(a) → escritório de contabilidade (pastas AZ, Excel, certificado); segura a capa.
- Dono de PME → escritório simples de PME; segura a ficha do tema que vive a dor dele.

→ Passe cada persona/cena pra `ugc-realista` e anexe a imagem indicada.

---

## 🟨 BLOCO C — MOCKUP DE BÔNUS (sketchnote — NÃO usa ugc-realista)
**Formato 1:1 · fundo branco · mesmo traço à mão das fichas.** Estrutura invisível, de cima p/ baixo:
1. **Pincelada (brush) no topo** com **"Bônus N"** em branco, caligrafia manual.
2. **Título em lettering manual (brush script), 2 linhas** — a 2ª linha sobre uma **pincelada colorida** (highlight).
3. **Subheadline** curta, 1 linha, **preta**.
4. **Ilustração central**: objetos/ícones desenhados à mão (cards rotulados, escudo-check, calendário, prancheta…) + **setas pontilhadas** conectando.
5. **Rodapé com 3 selos** em linha: ícone circular + rótulo em **2 linhas MAIÚSCULAS**, com divisórias finas.

Regras: cor de destaque por bônus (navy/verde/dourado/vinho/laranja/roxo); **texto escrito exatamente**
(português correto, sem letras embaralhadas); sem numeração de página, sem rodapé "educativo".
**Anexe um mockup de bônus já existente** como referência de estilo, se houver.

---

## Template do PROMPT-MESTRE (topo do .md, pro Codex)
> Você vai gerar **N imagens** seguindo o arquivo `PROMPTS-<tema>.md` (anexo). As referências do
> produto estão na pasta `anexos/`. Para **cada item**: (1) use o(s) arquivo(s) de **"Anexar:"**
> como referência da folha/print da cena e **reproduza o design FIELMENTE** (título, cores,
> ilustrações, textos), como a página real, nítida; (2) gere no **formato indicado** (1:1 nos
> blocos de grid/mockup; 4:5 retrato nos depoimentos), definindo no gerador; (3) salve com o
> **nome indicado** (`GRID-01…`, `D01…`, `BONUS-N`). Regras: fotorrealista nas cenas de grid e
> depoimento; **sem marca d'água, sem logos reais, sem texto inventado na cena** além da folha
> anexada; **pessoas fictícias e não identificáveis**. Gere todas as imagens.

## Estrutura de cada item no .md
```
### <NOME-DE-SAÍDA> — <título curto da cena>
- Anexar: `anexos/<arquivo>.png`  (+ um 2º arquivo se a cena tiver 2 folhas)
- Salvar como: <NOME-DE-SAÍDA>
- Prompt: > [bloco de estilo] <descrição da cena> ... [REGRA DE OURO] ... Formato <1:1 | 4:5>.
```

## Tabela final (sempre incluir no fim do .md)
| Saída | Slot na página |
|-------|----------------|
| `GRID-01…` | Galeria de Ambientes |
| `D01…` | Depoimento N (persona) |
| `BONUS-N` | Card do Bônus #N |
