# Padrão de livro digital — ISBN / CBL / ABNT

Todo entregável em PDF sai como **livro**, não como pilha de imagens. É o que permite registrar
ISBN na Agência Brasileira do ISBN, cadastrar na CBL e distribuir como publicação. O montador é
`motor/montar_livro.py`; o input é um manifesto JSON.

Fonte: *Checklist para Formatação de Livros Digitais — padrão ABNT* (Downloads, set/2026), aplicado
pela **Abordagem A**: as páginas do entregável ficam como estão e o montador acrescenta o resto.

---

## O que o PDF antigo não tinha, e o montador resolve

| Exigência | Como sai |
|---|---|
| Capa como página separada | página 1, arte própria (`capa`) ou capa gerada com título, subtítulo, autor e editora |
| Folha de rosto | autor no topo, título no centro, edição, editora, cidade/país, ano — centralizado, fonte serifada |
| Página de copyright | © ano titular · todos os direitos reservados · cláusula de proibição · Lei 9.610/1998 · ISBN em destaque · autor, revisão, edição, formato |
| Ficha catalográfica (CIP) | caixa com borda: cabeçalho CIP, SOBRENOME, Nome; título : subtítulo / autor. — 1. ed. — Cidade : Editora, ano.; série; formato; ISBN; assuntos numerados; I. Título. II. Série.; **CDD no canto inferior direito**; índice para catálogo sistemático abaixo |
| Sumário funcional | TODAS as páginas listadas, em dois níveis (seção em negrito, página com recuo), pontilhado, número à direita; paginado automaticamente |
| Numeração ABNT | capa NÃO conta; pré-textuais CONTAM mas não mostram número; o primeiro número visível é o acumulado (nunca 1); centralizado no rodapé |
| Cabeçalho | título do livro em itálico, centralizado, com fio cinza abaixo; só nas páginas de conteúdo |
| Colofão | última página antes da contracapa: fonte, formato, editora, edição, ano, local — itálico, centralizado, fio abaixo |
| Contracapa | arte própria (`contracapa`) ou gerada com o texto de contracapa e o ISBN |
| Metadados do PDF | Title, Author, Subject, Keywords (assuntos + ISBN + editora), Creator |
| Texto pesquisável | camada de texto **invisível** (render mode 3) sobre cada página de imagem, com o texto do prompt — a busca do leitor de PDF passa a funcionar |
| Tamanho | JPEG q92 sem subamostragem, sem ASCII85; teto de 3000 px no maior lado |

---

## O manifesto

```json
{
 "titulo": "Título do Livro",
 "subtitulo": "100 cards de consulta sobre <assunto>, com <diferencial>",
 "autor": "Nome Sobrenome",
 "titular": "Nome da empresa ou do autor",
 "revisao": "Nome do revisor",
 "editora": "Nome da editora",
 "cidade": "Cidade", "pais": "Brasil", "ano": 2026,
 "edicao": "1ª edição", "edicao_cip": "1. ed",
 "isbn": "978-65-00000-00-0",
 "cdd": "000.000",
 "indice_sistematico": "Assunto : Área 000.000",
 "assuntos": ["Assunto principal", "Assunto secundário - Subdivisão"],
 "serie": "Coleção <Nome da linha>",
 "pagina": "3:2L",
 "fonte": "Georgia",
 "capa": "capa.png", "contracapa": "contracapa.png",
 "texto_contracapa": "Uma frase para a contracapa, se não houver arte.",
 "cor_capa_rgb": [0.0, 0.376, 0.47],
 "jpeg": 92, "max_lado_px": 3000,
 "saida": "Livro.pdf",
 "secoes": [
  {"titulo": "Primeira seção do sumário (um bloco do entregável)",
   "paginas": [{"arquivo": "001-primeiro-item.png", "titulo": "Primeiro item", "texto": "texto oculto pesquisável"}]}
 ]
}
```

- `pagina`: `A4`, `A4L`, `A5`, `3:2L` (flashcards 30,48 × 20,32 cm) ou `[largura_cm, altura_cm]`.
  A página do livro é a proporção da imagem do entregável; a imagem entra a ~94% para abrir
  espaço ao cabeçalho e ao número.
- `fonte`: `Georgia` (padrão — boa legibilidade em tela), `Garamond` ou `Times`, lidas de
  `C:\Windows\Fonts`.
- `secoes`: a hierarquia do sumário. Use os **blocos do entregável** (8 a 12 seções), nunca a
  subclasse de cada página — 59 seções para 100 páginas vira um sumário ilegível.
- `texto`: o conteúdo do prompt daquela página (título, rótulos, frases). É o que torna o PDF
  pesquisável; sem ele a busca do leitor devolve vazio.
- `isbn` vazio: o livro sai com "ISBN a ser atribuído" e um AVISO no console. Quando o número
  chegar, preencha e rode de novo — é um comando, e só a folha de copyright, a CIP e a
  contracapa mudam.

## CDD por nicho

Um código por nicho, decidido uma vez e reusado em todos os livros da linha. Formato da linha:

| Nicho | CDD | Índice sistemático |
|---|---|---|
| Língua espanhola (exemplo) | 460 | Língua espanhola 460 |
| Finanças pessoais (exemplo) | 332.024 | Finanças pessoais : Economia 332.024 |

Confirme na tabela da Biblioteca Nacional antes de registrar; a ficha CIP oficial pode (e para
obra comercializada, deve) ser feita por bibliotecário credenciado — o montador entrega a ficha
estruturada no padrão, que é o que o bibliotecário revisa.

## Auditoria antes de entregar (Fase 11 do checklist)

1. Ordem: capa → rosto → copyright/CIP → sumário → conteúdo → colofão → contracapa.
2. Numeração: pré-textuais sem número; primeiro número visível = acumulado; sequencial.
3. Sumário: abrir 5 entradas aleatórias e conferir que a página tem o número e o título ditos.
   Automatizado: extrair o texto do PDF e cruzar sumário × número impresso × texto oculto.
4. Dados editoriais: título, subtítulo, autor, ano, edição, ISBN, CDD conferidos na folha de rosto
   e na CIP — sem colchetes de placeholder.
5. Metadados: Title/Author/Subject/Keywords preenchidos (`pypdf` lê).
6. Busca de texto funciona: procurar um termo do meio do livro.
7. Abrir em dois leitores; tamanho final abaixo de ~80 MB.

## O que ainda depende do usuário

O montador não inventa dados editoriais. Antes de publicar, o manifesto precisa de: **autor,
titular dos direitos, revisor, editora, cidade** — e o **ISBN**, que vem de isbn.bn.gov.br (um
por obra e por formato; nova edição pede novo número). Enquanto faltarem, o livro sai com
placeholders entre colchetes, visíveis de propósito.
