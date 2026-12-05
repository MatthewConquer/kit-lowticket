# Exemplo preenchido (fictício) — Atlas de Poda de Fruteiras

Caso **inventado**, só para mostrar o molde preenchido de ponta a ponta. Nicho: Agro, manejo de
pomar. Nenhum nome, pasta ou imagem daqui existe: ao montar o seu lote, troque tudo.

## Entradas
- **Pasta de origem** (entregável): `<pasta da oferta>/outputs/Atlas-de-Poda-de-Fruteiras/` — capa,
  índice e 30 cartilhas (`00-capa.png`, `01-o-corte-certo.png`, …, `24-a-figueira.png`).
- **Slots:** Galeria (4 = grid) · Depoimentos (3) · Mockups de bônus (2 novos).
- **Template modelo:** "Calendário do Pomar" (imagens originais `GRID-01..04` e `D01..03` na pasta
  do template) — modeladas antes de escrever os prompts.
- **Personas dos depoimentos:** Dalva Pirani (dona de pomar de quintal), Teobaldo Ferrez (agrônomo
  de cooperativa), Marluce Antunes (produtora de figo). *Pessoas fictícias e não identificáveis.*

## Saída montada
`<projeto>/geracao-imagens/`
├── `PROMPTS-grid-depoimentos.md`  (🟦 Grid + 🟩 Depoimento + prompt-mestre)
├── `PROMPTS-bonus-3-4.md`         (🟨 Mockups de bônus)
└── `anexos/`  (só o subconjunto usado, nomes originais)

## Mapeamento anexo ↔ cena (o coração do trabalho)
| Saída | Cena | Anexo(s) |
|-------|------|----------|
| `GRID-01` | Flat lay na bancada, 2 folhas | `00-capa.png` + `01-o-corte-certo.png` |
| `GRID-02` | Tela do tablet apoiado no caixote | `12-a-poda-de-inverno.png` |
| `GRID-03` | Nas mãos (1ª pessoa), ao lado da árvore | `03-do-corte-a-brotacao.png` |
| `GRID-04` | Capa em pé no suporte, pomar ao fundo | `00-capa.png` |
| `D01` | Dalva · dona de pomar de quintal | `07-a-laranjeira.png` (a espécie dela casa com a persona) |
| `D02` | Teobaldo · agrônomo de cooperativa | `00-capa.png` (segura a capa, como no template) |
| `D03` | Marluce · produtora de figo | `24-a-figueira.png` (casa com a dor dela) |
| `BONUS-3` | Mockup "Calendário de Poda por Espécie" | referência de estilo = um bônus existente |
| `BONUS-4` | Mockup "Guia de Ferramentas e Desinfecção do Corte" | referência de estilo = um bônus existente |

## Lições que viraram regra
- **Casar tema:** o anexo do depoimento/card tem de bater com a persona/dor (quem fala de figo segura
  a cartilha da figueira; quem fala de citros segura a da laranjeira).
- **Variedade no grid:** capa + 3 cartilhas diferentes nas 4 cenas (não repetir a mesma folha em tudo).
- **Depoimento espelha o template:** se no template a pessoa segurava a capa, replique (aqui, D02).
- **Mockup ≠ foto:** os mockups de bônus usam o bloco sketchnote, não a `ugc-realista`.
- **webp → PNG:** as originais do template vinham em webp; converter para PNG para conseguir
  visualizar e modelar o estilo.
