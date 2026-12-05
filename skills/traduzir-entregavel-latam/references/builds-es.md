# Motores em Python (`_xx_build.py`): o que traduzir para a versão ES

Bônus (`_bq_build`, `_bb_build`), mapas mentais (`_bf_build`) e fichas têm
dois lugares com texto: as PAGINAS (conteúdo, um `.py` por bônus) e o build (molde do prompt, com
textos fixos que aparecem desenhados). O `aplicar_py.py` traduz as PAGINAS pelo JSON; o build ES
é uma cópia do build PT, `_xx_build_es.py`, com estes textos fixos traduzidos:

| Onde | O que | ES |
|---|---|---|
| `ACENTOS` | nomes dos status na paleta | `rojo #C0392B para NO PODAR en floración y alerta, ámbar #D4A017 para VENTANA CORTA y atención, azul #1F4E79 para PODA DE FORMACIÓN (según la edad del árbol), verde #1E7A46 para VENTANA ABIERTA y liberado.` |
| `_corpo("legenda")` | a régua dos quatro status | traduzir as quatro linhas inteiras (é texto desenhado) |
| `_corpo("tabela")` | "bolinha vermelha" etc. são instruções ao modelo | podem ficar em PT |
| `_corpo("checklist"/"campos"/…)` | só instruções | ficam em PT |
| `MOLDE` | `Nenhum texto em inglês.` | `Ningún texto en inglés ni en portugués. Todo el texto en español (México).` |
| `MOLDE` | `poda de fruteiras em pomar doméstico` (contexto) | pode ficar em PT |
| `MOLDE` | `RODAPÉ … "%(rodape)s"` | o rodapé vem das PAGINAS, já traduzido |
| `FORMATO` | descrições de folha | instruções, ficam em PT |

Regra: **texto que vai aparecer desenhado na página é traduzido; texto que instrui o modelo de
imagem fica em português.** O modelo entende os dois; o que importa é a linha de idioma no fim do
CONTEÚDO dizer que a saída é em espanhol.

Depois do build ES, o `_xx_run.py` não precisa de versão ES: o `aplicar_py.py` chama
`build.gravar()` direto e grava em `<destino>/prompts`. O `PROMPT-CODEX.txt` é o
mesmo (ele fala com o Codex, não com a persona); só trocar a pasta.
