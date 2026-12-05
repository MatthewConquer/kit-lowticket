# Modo LIVRO

> Lida quando as páginas foram aprovadas e o PDF final vai virar livro. O padrão editorial e o manifesto estão em references/padrao-livro.md.
> Texto movido do SKILL.md em 2026-12-04 (skill-pasta), sem alteração de conteúdo.

### Modo LIVRO — o PDF final sai como publicação, não como pilha de imagens

Depois que as páginas foram geradas e aprovadas, o entregável **não é entregue como PDF de
imagens**. Ele passa por `motor/montar_livro.py`, que o transforma em livro digital no padrão
ABNT/CBL, pronto para registro de ISBN: capa, folha de rosto, copyright com ficha CIP, sumário
funcional de todas as páginas, numeração ABNT (capa não conta, pré-textuais contam sem mostrar,
primeiro número visível é o acumulado), cabeçalho, colofão, contracapa, metadados do PDF e uma
camada de texto invisível que torna as páginas de imagem pesquisáveis.

1. Escreva o manifesto JSON — formato e CDD por nicho em `references/padrao-livro.md`. As
   seções do sumário são os **blocos do entregável**, e o campo `texto` de cada página vem do
   prompt dela.
2. `python motor/montar_livro.py manifesto.json`
3. Rode a auditoria da Fase 11 (ordem, numeração, 5 entradas do sumário, metadados, busca).
4. Sem ISBN o livro sai com "a ser atribuído" e placeholders entre colchetes — é para chamar
   atenção. Com o número em mãos, preencha e regere: um comando.

Precedente: um `manifesto-livro.json` de 100 cards
→ livro de 109 páginas, 57 MB, sumário conferido contra os números
impressos).
