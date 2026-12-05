# O livro (PDF) em francês: o que muda além das páginas

O entregável não é entregue como pasta de imagens: passa por `~/.claude/skills/entregaveis-vault/motor/montar_livro.py`
(manifesto → capa, folha de rosto, copyright + CIP, sumário, numeração, colofão, contracapa, metadados,
texto pesquisável). Para a edição FR, cinco coisas mudam:

## 1. Manifesto (`manifesto-livro.json`) em francês
- `titulo`, `subtitulo`, `texto_contracapa`, `assuntos`, `serie`, `indice_sistematico`
- `secoes[].titulo` e `secoes[].paginas[].titulo`
- `secoes[].paginas[].texto` (texto oculto pesquisável): regenerar a partir dos prompts FR com o
  `gerar_manifesto.py` do projeto apontando para a pasta de prompts FR. **Não** traduzir o
  `textos.json` PT à mão: ele é derivado.
- `pais`: o do titular (segue Brasil se o ISBN for brasileiro); `cidade` idem.
- `idioma` dos metadados do PDF: `fr-FR` (ou `fr-CA`).
- Nome de arquivo de saída com sufixo `-FR`.

## 2. Páginas editoriais (`gerar_paginas_editoriais.py` do projeto)
As strings fixas estão no código. Tabela para a versão FR:

| PT (no código) | FR |
|---|---|
| COLEÇÃO PODA VIVA | COLLECTION PODA VIVA |
| FLASHCARDS VISUAIS | FLASHCARDS VISUELLES |
| ÉPOCA DE PODA | PÉRIODE DE TAILLE |
| BÔNUS PRÁTICOS | BONUS PRATIQUES |
| EDIÇÃO DIGITAL | ÉDITION NUMÉRIQUE |
| DIREITOS AUTORAIS E CIP | DROITS D'AUTEUR ET CIP |
| DIREITOS AUTORAIS | DROITS D'AUTEUR |
| Todos os direitos desta edição reservados a … | Tous droits de la présente édition réservés à … |
| Nenhuma parte desta obra pode ser reproduzida … conforme a Lei nº 9.610/98 | Toute représentation ou reproduction, intégrale ou partielle, faite sans le consentement écrit du titulaire des droits est illicite (Code de la propriété intellectuelle, art. L.122-4). Pour le Québec : Loi sur le droit d'auteur (L.R.C. 1985, ch. C-42). |
| DADOS DA EDIÇÃO | DONNÉES DE L'ÉDITION |
| Autor / Revisão / Edição / Formato: Digital (PDF) | Auteur / Révision / Édition / Format : numérique (PDF) |
| 1ª edição | 1re édition |
| CONTEÚDO / SUMÁRIO | SOMMAIRE |
| COLOFÃO | COLOPHON |
| Este livro foi composto em fonte Georgia, formato digital (PDF), para … | Cet ouvrage a été composé en Georgia, au format numérique (PDF), pour … |
| a ser atribuído (ISBN) | à attribuer |
| Brasil (país) | Brésil (é o país do titular, não muda; escrito em francês) |

Tipografia nas páginas editoriais: espaço insécable antes de `:` e `;`, `1re` com "re" em expoente se a
fonte permitir, guillemets « » para citações.

Recomendação de implementação: um dicionário `STR = {...}` no topo do gerador, escolhido por
`IDIOMA = "fr"`, em vez de duplicar o arquivo (o mesmo mecanismo que a edição ES usa com `"es"`).

## 3. A ficha catalográfica (CIP)
Decisão do usuário, não da skill. Duas saídas válidas:
- **ISBN brasileiro para a edição em francês** (o mais provável, mesma editora): a CIP é emitida pela
  agência brasileira e pode ficar em português; o resto da página em francês. O título registrado é o
  título FR.
- **ISBN do país de venda** (AFNIL na França, BAC/BAnQ no Québec, que exige dépôt légal): aí a ficha
  inteira segue o padrão local e sai da alçada deste motor.
Enquanto não decidir: gerar com `isbn` vazio ("à attribuer") e marcar no LEIA-ME.

## 4. Capa e contracapa
São imagens geradas por prompt (`prompts/capa.txt`, `prompts/contracapa.txt`): passam pelo mesmo
`aplicar_prompts.py --tudo` (a capa tem texto fora do bloco CONTEÚDO). Título e chamadas da capa seguem
o glossário da página de vendas, não o do entregável, porque a capa vende. Atenção ao comprimento: título
FR 15 a 20 % maior, conferir a quebra na capa.

## 5. Auditoria (`auditar_livro.py`)
Roda igual. Acrescentar à busca de placeholders as palavras `bônus`, `você`, `não` e `ção`:
se aparecerem no texto pesquisável, uma página ficou em português. Acrescentar também o calco do
nicho (num produto de poda, `élagage` onde o termo é `taille`): é o que denuncia tradução sem glossário.
