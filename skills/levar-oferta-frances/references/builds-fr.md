# Motores em Python (`_xx_build.py`): o que traduzir para a versão FR

Bônus (`_bq_build`, `_bb_build`), mapas mentais (`_bf_build`) e fichas têm dois
lugares com texto: as PAGINAS (conteúdo, um `.py` por bônus) e o build (molde do prompt, com textos fixos
que aparecem desenhados). O `aplicar_py.py` traduz as PAGINAS pelo `pt-fr.json`; o build FR é uma cópia do
build PT, `_xx_build_fr.py`, gravada **na pasta do motor do projeto** (ao lado do `_xx_build.py` e, se
existir, do `_xx_build_es.py`), com estes textos fixos traduzidos:

| Onde | O que | FR |
|---|---|---|
| `ACENTOS` | nomes dos status na paleta | `rouge #C0392B pour NE PAS TAILLER en floraison et alerte, ambre #D4A017 pour FENÊTRE COURTE et vigilance, bleu #1F4E79 pour TAILLE DE FORMATION (selon l'âge de l'arbre), vert #1E7A46 pour FENÊTRE OUVERTE et libéré.` |
| `_corpo("legenda")` | a régua dos quatro status | traduzir as quatro linhas inteiras (é texto desenhado) |
| `_corpo("tabela")` | "bolinha vermelha" etc. são instruções ao modelo | podem ficar em PT |
| `_corpo("checklist"/"campos"/…)` | só instruções | ficam em PT |
| `MOLDE` | `Nenhum texto em inglês.` | `Nenhum texto em inglês nem em português. Todo o texto em francês (França), com acentos, cedilhas e tipografia francesa (espaço antes de ; : ! ? e de %/€).` |
| `MOLDE` | `poda de fruteiras em pomar doméstico` (contexto) | pode ficar em PT |
| `MOLDE` | `RODAPÉ … "%(rodape)s"` | o rodapé vem das PAGINAS, já traduzido |
| `FORMATO` | descrições de folha | instruções, ficam em PT |

Regra: **texto que vai aparecer desenhado na página é traduzido; texto que instrui o modelo de imagem
fica em português.** O modelo entende os dois; o que importa é a linha de idioma no fim do CONTEÚDO dizer
que a saída é em francês.

Diferença para o ES: o francês é mais comprido. Se o build tiver limite de caracteres por bloco (título
de 2 linhas, pílula de 18 caracteres), abra 15 a 20 % ou avise no MOLDE: "se o texto não couber, reduza o
corpo, nunca abrevie".

Depois do build FR, o `_xx_run.py` não precisa de versão FR: o `aplicar_py.py` chama `build.gravar()`
direto e grava em `<destino>/prompts`. O `PROMPT-CODEX.txt` é o mesmo (ele fala com o Codex, não com a
persona); só trocar a pasta.
