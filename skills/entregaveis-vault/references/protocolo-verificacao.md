# Protocolo de verificação — obrigatório na ingestão

> Lido na ingestão antes de escrever o ESTILO.md, e na Regra 6 quando o usuário traz a peça gerada.
> Texto movido do SKILL.md em 2026-12-04 (skill-pasta), sem alteração de conteúdo.

## Protocolo de verificação — obrigatório na ingestão

Este protocolo não foi escrito de uma vez. Cada regra abaixo é a cicatriz de uma peça que saiu errada, e as falhas foram ficando mais profundas: primeiro atributo errado, depois relação errada, depois leitura errada do conjunto.

### Regra 1 — mínimo de três referências

Nunca escreva um `ESTILO.md` depois de olhar uma imagem só. Leia **no mínimo três** folhas do mesmo estilo. Se o material tiver quinze, olhe pelo menos cinco espalhadas — nunca cinco vizinhas.

### Regra 2 — classificação, nunca adjetivo

A proibição vale para os **campos de especificação visual** — tipografia, ilustração, ícone, traço. Nesses campos, palavras como *limpa, moderna, elegante, realista, bonita, minimalista, sofisticada* estão proibidas: elas não informam o modelo de imagem. Cada campo precisa de um termo da lista fechada abaixo.

As seções **Leitura do material** e **Tom** são exceção — ali adjetivo é o instrumento certo, porque descrevem público e registro, não desenho.

**Classe tipográfica** — escolha e nomeie:
`manuscrita de forma` · `manuscrita caligráfica` · `serif display` · `serif de texto` · `slab serif` · `sans neutra` · `sans geométrica` · `sans humanista` · `sans condensada` · `sans black` · `monoespaçada`

**Técnica de ilustração** — escolha e nomeie:
`fotografia` · `recorte fotográfico sobre branco` · `render fotorrealista` · `render 3D estilizado` · `ilustração naturalista de lápis de cor` · `aquarela` · `guache` · `vetor chapado` · `vetor com sombreado suave` · `line art` · `gravura` · `colagem`

**Estilo de ícone** — escolha e nomeie:
`linha` · `linha com preenchimento parcial` · `sólido` · `sólido sobre círculo de cor` · `duotone` · `ilustrado colorido`

Se um estilo usa mais de uma técnica na mesma folha, liste **todas, com o elemento de cada uma**.

### Regra 3 — medida, não impressão

Traço, espessura e proporção precisam de número. `moldura de traço fino` não é especificação; `fio de cabelo de 1px na cor do bloco, canto de 16px` é. O mesmo vale para o tamanho das pílulas em relação ao bloco e para a escala do corpo em relação ao cabeçalho.

**Meça primeiro o elemento mais visível da peça.** O maior tipo, a maior imagem, o bloco dominante — é o que o olho pega primeiro e o que denuncia a cópia quando sai errado. Eu descrevi o título gigante de um card como "corpo dominante" e a série inteira de 100 cards saiu com o nome pequeno: adjetivo no lugar de medida, justamente no elemento de maior peso visual.

Para cada elemento dominante, registre três números: **a altura em porcentagem da peça, a largura em porcentagem do contêiner que ele ocupa, e a razão contra o segundo maior elemento.** A razão é a mais útil das três, porque sobrevive a qualquer mudança de dimensão de saída.

Quando der para medir por arquivo em vez de olho, meça por arquivo. Amostragem de pixel em Python leva dois minutos e devolve hex exato — a impressão visual erra o tom e não erra sozinha: erra junto com o prompt.

### Regra 4 — descreva a ESTRUTURA antes dos elementos

Antes de listar blocos, cores e fontes, responda: **como os blocos se relacionam entre si?** Mosaico independente, grade colunar, hub-and-spoke com raios, contorno contínuo com cotovelos entre vizinhos, fluxo sequencial com setas, ou empilhamento vertical?

Foi a segunda falha do vault: descrevi os oito blocos do flashcard um a um e não vi o que os liga. Sem isso o card gerado vira mosaico de nove caixas soltas — todos os elementos certos, a peça errada.

E não basta perceber que existe ligação: **descreva a geometria dela.** "Linhas ligam os blocos" produziu raios retos saindo do centro; o material tem cotovelos arredondados de canto a canto entre vizinhos. Ligação é um componente com forma, não uma observação.

### Regra 5 — separe o invariante do rotativo

Um conjunto de referências não é o mesmo desenho repetido. É **um esqueleto fixo vestindo peles diferentes.** Antes de fechar o `ESTILO.md`, monte a tabela de duas colunas:

| Invariante | Rotativo |
|---|---|
| o que é igual em todas as referências | o que muda de uma para outra |

A paleta é quase sempre rotativa, e é o erro mais caro de travar: uma série inteira gerada com a mesma paleta parece a mesma folha reimpressa, que é exatamente o oposto da sensação de coleção que o entregável precisa vender.

Ao registrar uma dimensão rotativa, **catalogue os valores observados** — não descreva "a paleta varia", liste as quinze. O catálogo vira cardápio na emissão, e o `PROMPT-BASE.md` recebe um slot em vez de um valor fixo.

Cuidado com a falsa regra: num estilo de card eu quase escrevi que a cor codifica a categoria do item. Não codifica — a mesma categoria aparece duas vezes em cores diferentes. A cor roda para diferenciar cards vizinhos, e nada mais. **Antes de declarar que uma variação segue uma regra, procure o contraexemplo.**

**Nem toda variação da referência deve ser reproduzida.** Separar invariante de rotativo diz o que *muda* na fonte; não diz o que *deve mudar* no nosso entregável. São duas perguntas, e a segunda é de produto, não de observação.

O critério é **o que a variação comunica ao comprador**:

| Rotacione | Trave |
|---|---|
| O que cria sensação de coleção — paleta do card, foto, ícone do tema | O que carrega a identidade da página — cabeçalho, rodapé, grade, assinatura |
| Variação que o leitor lê como *variedade* | Variação que o leitor lê como *inconsistência* |

**As duas camadas são independentes, e travar uma não autoriza travar a outra.** Errei nos dois sentidos na mesma coleção, com um dia de intervalo: primeiro rotacionei o cabeçalho (identidade) e o usuário disse que as páginas pareciam produtos diferentes; travei tudo, e ele disse que ficou *"muito seco, muito repetitivo"*. As duas queixas estavam certas, porque são camadas diferentes.

Ao auditar uma referência, liste as variações em duas colunas antes de programar qualquer coisa:

| Camada | No estilo de pôster-aula | Decisão |
|---|---|---|
| **Identidade** — moldura da página | Três cabeçalhos, dois rodapés | Travar num só |
| **Corpo** — o que a página mostra | Cinco tipos de âncora ilustrada, quatro arranjos de bloco | Rotacionar |

A camada de corpo é a que o comprador percebe como riqueza do material, e é a mais fácil de deixar passar: numa auditoria a atenção vai para o cabeçalho e a paleta, que estão no topo e saltam à vista, enquanto a âncora e o arranjo exigem comparar páginas inteiras lado a lado. **Se o `ESTILO.md` descreve uma única estrutura de página, ele quase certamente não olhou o suficiente.**

Para rotacionar sem repetir vizinhos, use contagens **coprimas** — 5 âncoras × 4 arranjos dá 20 combinações distintas em 40 páginas, cada uma duas vezes, e nenhuma página vizinha igual à anterior.

E há um efeito colateral a limpar: **as frases genéricas do prompt costumam fixar a camada que você acabou de soltar.** No estilo de pôster-aula, três trechos puxavam toda folha de volta ao mesmo desenho — o `ESTILO` dizia "em mosaico", a `ESTRUTURA` descrevia uma âncora única, e as `RESTRIÇÕES` mandavam *manter a mesma organização espacial da referência*. Os três tiveram de apontar para o bloco de conteúdo, e o fecho passou a dizer que **o arranjo e a âncora vêm do texto, não da imagem anexada**.

Nesse mesmo estilo a referência alterna três cabeçalhos e dois rodapés. Reproduzi a alternância por fidelidade e o usuário apontou o resultado na hora: duas páginas vizinhas pareciam produtos diferentes. Travei em barra escura no topo e no rodapé, nas 40 páginas. **Fidelidade à referência não é fidelidade ao defeito da referência** — o concorrente pode ter montado aquilo sem critério, ou pode estar vendendo páginas avulsas, e nós vendemos uma coleção de 40.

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

### Regra 6 — fechar o ciclo com o resultado

Quando o usuário trouxer a peça gerada, **compare com a referência elemento a elemento** — estrutura, tipografia, ilustração, traço, densidade, paleta — e registre no `ESTILO.md` o que falhou, na tabela "Histórico de correções". O vault só fica confiável depois de algumas rodadas contra resultado real.

**Nunca corrija removendo o elemento.** Este é o erro que mais se repetiu no vault, sempre com a mesma forma: um elemento sai com um atributo errado e a "correção" apaga o elemento inteiro.

| O defeito real | O que eu escrevi | O que se perdeu |
|---|---|---|
| Moldura grossa demais | Troquei a cor para cinza | A moldura colorida |
| Rótulo de pílula pouco legível | Quase proibi texto branco | O padrão da referência |
| Palavra quebrada no rótulo | "deixe o rótulo sem texto" | O rótulo inteiro, nos 100 cards |

Um modelo de imagem sempre aceita a permissão de omitir: omitir é mais fácil que compor. **Toda cláusula de escape no prompt vira o comportamento padrão.** Se um elemento é obrigatório, não ofereça alternativa a ele — dê a regra que resolve o caso difícil.

No rótulo, a regra que resolve é "cada palavra inteira, uma por linha", não "omita se não couber".

Ao corrigir, **mude só o atributo que falhou.** Uma vez o defeito era a espessura da moldura e eu troquei a cor — a correção criou um erro novo. Diagnostique o atributo antes de reescrever a linha.

E antes de escrever qualquer regra nova no `ESTILO.md`, **verifique se a referência não faz o contrário.** Já quase gravei "nunca texto branco sobre pílula clara" olhando um card gerado fraco — o material original faz exatamente isso, e funciona, porque o que sustenta é o peso da fonte. Uma regra que contradiz a referência não corrige a peça: afasta ela do estilo.

O vault descreve o que a referência **é**, não o que eu acho que ela deveria ser.

**Quando um elemento tem variantes, especifique cada uma e proíba a fusão.** Modelo de imagem confrontado com duas descrições parciais produz um híbrido que não existe no material. No estilo de pôster-aula o cabeçalho de bloco tem duas formas — pílula com ícone desenhado acoplado, e faixa de largura total com ícone em círculo contido. Descrevi uma mistura das duas e o modelo devolveu pílula com círculo gigante transbordando: nem uma, nem outra.

A redação que funciona nomeia as variantes, dá a medida de cada uma, e fecha com a frase que impede a fusão: *não misture as duas, esse híbrido não existe neste estilo.*
