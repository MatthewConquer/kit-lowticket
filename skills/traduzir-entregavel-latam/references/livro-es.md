# O livro (PDF) em espanhol: o que muda além das páginas

O entregável não é entregue como pasta de imagens: passa por `~/.claude/skills/entregaveis-vault/motor/montar_livro.py`
(manifesto → capa, folha de rosto, copyright + CIP, sumário, numeração, colofão, contracapa,
metadados, texto pesquisável). Para a edição ES, cinco coisas mudam:

## 1. Manifesto (`manifesto-livro.json`) em espanhol
- `titulo`, `subtitulo`, `texto_contracapa`, `assuntos`, `serie`, `indice_sistematico`
- `secoes[].titulo` e `secoes[].paginas[].titulo`
- `secoes[].paginas[].texto` (texto oculto pesquisável): regenerar a partir dos prompts ES com o
  `gerar_manifesto.py` do projeto apontando para a pasta de prompts ES. **Não** traduzir o
  `textos.json` PT à mão: ele é derivado.
- `pais`: o do titular (segue Brasil se o ISBN for brasileiro); `cidade` idem.
- Nome de arquivo de saída com sufixo `-ES`.

## 2. Páginas editoriais (`gerar_paginas_editoriais.py` do projeto)
As strings fixas estão no código. Tabela para a versão ES:

| PT (no código) | ES |
|---|---|
| COLEÇÃO PODA VIVA | COLECCIÓN PODA VIVA |
| FLASHCARDS VISUAIS | FLASHCARDS VISUALES |
| ÉPOCA DE PODA | ÉPOCA DE PODA |
| BÔNUS PRÁTICOS | BONOS PRÁCTICOS |
| EDIÇÃO DIGITAL | EDICIÓN DIGITAL |
| DIREITOS AUTORAIS E CIP | DERECHOS DE AUTOR Y CIP |
| DIREITOS AUTORAIS | DERECHOS DE AUTOR |
| Todos os direitos desta edição reservados a … | Todos los derechos de esta edición reservados a … |
| Nenhuma parte desta obra pode ser reproduzida … conforme a Lei nº 9.610/98 | Ninguna parte de esta obra puede ser reproducida, almacenada o transmitida por ningún medio sin autorización previa y por escrito del titular de los derechos, conforme a la legislación de derechos de autor aplicable. |
| DADOS DA EDIÇÃO | DATOS DE LA EDICIÓN |
| Autor / Revisão / Edição / Formato: Digital (PDF) | Autor / Revisión / Edición / Formato: Digital (PDF) |
| 1ª edição | 1.ª edición |
| CONTEÚDO / SUMÁRIO | CONTENIDO / ÍNDICE |
| COLOFÃO | COLOFÓN |
| Este livro foi composto em fonte Georgia, formato digital (PDF), para … | Este libro fue compuesto en fuente Georgia, en formato digital (PDF), para … |
| a ser atribuído (ISBN) | por asignar |
| Brasil (país) | Brasil (é o país do titular, não muda) |

Recomendação de implementação: um dicionário `STR = {...}` no topo do gerador, escolhido por
`IDIOMA = "es"`, em vez de duplicar o arquivo.

## 3. A ficha catalográfica (CIP)
Decisão do usuário, não da skill. Duas saídas válidas:
- **ISBN brasileiro para a edição em espanhol** (o mais provável, mesma editora): a CIP é emitida
  pela agência brasileira e pode ficar em português; o resto da página em espanhol. O bloco
  "Dados Internacionais de Catalogação na Publicação" mantém o nome, e o título registrado é o
  título ES.
- **ISBN do país de venda**: aí a ficha inteira segue o padrão local e sai da alçada deste motor.
Enquanto não decidir: gerar com `isbn` vazio ("por asignar") e marcar no LEIA-ME.

## 4. Capa e contracapa
São imagens geradas por prompt (`prompts/capa.txt`, `prompts/contracapa.txt`): passam pelo mesmo
`aplicar_prompts.py --tudo` (a capa tem texto fora do bloco CONTEÚDO). Título e chamadas da capa
seguem o glossário da página de vendas, não o do entregável, porque a capa vende.

## 5. Auditoria (`auditar_livro.py`)
Roda igual. Acrescentar à busca de placeholders as palavras `bônus`, `você`, `não` e `época`:
se aparecerem no texto pesquisável, uma página ficou em português.
