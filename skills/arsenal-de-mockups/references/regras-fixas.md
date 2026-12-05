# O que não muda entre ofertas

Tudo aqui foi aprendido errando. Não reabra sem motivo.

---

## O fundo é magenta, não transparente, não xadrez

```
Imagem quadrada 1:1, 1024 x 1024 pixels. O fundo atrás de toda a composição é MAGENTA PURO
CHAPADO, na cor exata #FF00FF, cobrindo 100% da área que não é objeto. NÃO desenhe
quadriculado, NÃO desenhe xadrez cinza e branco, não desenhe gradiente, não desenhe cena. É
uma chapada lisa de #FF00FF, sem variação nenhuma, do tipo usada para recorte de croma.
Nenhum elemento da composição pode conter magenta, rosa ou roxo próximo dessa cor.
```

**Por quê.** Pedir "fundo transparente" faz o modelo desenhar o **xadrez** — como pixels. E o
branco desse xadrez é idêntico ao branco do papel das peças, o que torna o recorte automático
impossível. Foi o que matou a primeira geração de peças que tentamos recortar.

Magenta funciona porque `#FF00FF` não aparece em nenhum elemento legítimo do desenho, então o
recorte vira distância de cor: exato, sem heurística. Depois que mudamos, 16 peças seguidas
recortaram limpo de primeira.

A sombra projetada na base cai sobre o magenta e o escurece um pouco. Isso é esperado e o
algoritmo de recorte trata.

---

## Texto sempre legível, número nunca inventado

```
TODO O TEXTO DA PEÇA SAI LEGÍVEL E NÍTIDO. Não borre, não desfoque, não pixele e não censure
nada: conteúdo ofuscado parece que há algo escondido e enfraquece a peça. Mas NÃO INVENTE
NÚMEROS — onde entraria um valor de dose, prazo, concentração ou tempo de detecção, escreva
uma palavra de remissão legível, como CONSULTAR, VER TABELA ou VER GUIA.

A FOLHA DEMONSTRATIVA MOSTRA O CONTEÚDO DE VERDADE. Todo bloco, campo, linha de tabela,
item de lista e legenda que aparecer numa folha, ficha, card, página ou tela dentro da peça
sai com o TEXTO REAL escrito, legível. É PROIBIDO desenhar no lugar do texto: barra cinza,
tarja, linha ondulada, risquinho, retângulo chapado, "lorem ipsum", bloco vazio ou campo em
branco. Isso vale inclusive para o texto pequeno do corpo, e vale para as folhas do leque, da
pilha, da prancheta, do tablet e do arranjo do completo.
SE O TEXTO NÃO COUBER LEGÍVEL, o caminho nunca é apagar: aumente a folha na composição,
mostre MENOS folhas, ou mostre MENOS itens por bloco, com os que aparecem escritos por
extenso. Uma folha com três linhas legíveis vende; oito linhas de barra cinza não vendem nada,
porque o comprador não vê o que está comprando.

CAMPO DE PREENCHIMENTO PODE FICAR VAZIO; RÓTULO, NÃO. Numa ficha, formulário, planilha, lista
de presença ou tabela de registro, a CÉLULA que o comprador vai preencher à mão sai vazia, porque
o vazio é o produto. Mas o RÓTULO daquele campo, o cabeçalho da coluna, o título do bloco e todo
texto impresso saem ESCRITOS E LEGÍVEIS. É PROIBIDO descrever rótulo ou corpo de folha como
"traços de texto sem palavra formada", "texto ilegível", "escrita sugerida", "apenas insinuado"
ou "sem palavra formada": quem olha a peça precisa saber o que a ficha pergunta e o que ela
responde. Só três coisas saem mesmo sem texto: objeto 3D de cena (frasco, régua, embalagem, tela),
que entra liso para não inventar marca nem número; ornamento vazio (retângulo de lombada, balão de
fala, ícone de PDF, aba colorida); e a anotação manuscrita à caneta, que fotografada não se lê
mesmo.
```

**Por quê (a folha demonstrativa).** Em 24/09/2026 as peças de uma rodada inteira saíram com o corpo
das folhas em barra cinza. A causa não foi o modelo: foi o prompt. Ao adaptar a regra de cima, o agente escreveu
por conta própria "texto pequeno que não caberia legível não é desenhado borrado: o elemento sai
sem texto", e o modelo obedeceu à risca. A regra antiga fechava a porta do borrado e deixava a do
vazio aberta. O parágrafo acima fecha as duas e diz o que fazer quando não cabe.

**Por quê (o rótulo).** Depois da correção acima, as peças voltaram com as folhas grandes certas e os
cartõezinhos ainda em barra cinza. A causa era outra frase, e ela era o **idioma da casa**: a mesma
linha estava copiada em todo prompt que o gerador já tinha escrito, mandando desenhar papel como "o
corpo apenas como traços de texto sem palavra formada". Nasceu da regra do número não inventado (para não inventar dose, o agente tirou
também as palavras) e valia para tudo, inclusive para a folha que é o produto. A separação entre
célula de preenchimento e rótulo é o que faltava: sem ela, quem escreve o prompt escolhe entre
inventar número e apagar a folha, e escolhe apagar.

**Por quê.** A primeira versão mandava borrar as células de número, para não publicar
informação farmacológica errada. Resolvia o risco e criava outro: peça borrada parece censura,
e o comprador acha que estão escondendo alguma coisa.

A saída veio do próprio modelo — numa geração ele escreveu CONSULTAR e VER GUIA nas células
por conta própria, e ficou melhor que o borrado. Mantém a peça vendável e a trava de segurança
intacta.

**Armadilha real:** essa reversão vazou uma vez. O script de troca consertou os `.txt` já
montados mas não o gerador, porque no `.py` a frase está quebrada em concatenação de linha e a
busca literal não bateu. Ao mudar texto de prompt, **mude no gerador e regere**, não no
produto.

---

## A ordem de dependência

```
01        principal   → anexa os nossos entregáveis reais
02..N     bônus       → anexa só a referência de estilo, uma cada
último    completo    → anexa a referência + o principal + todos os bônus já gerados
```

O completo **não descreve as peças por escrito**. Ele recebe as imagens e reposiciona. O texto
diz explicitamente: *"são peças PRONTAS, reposicione e reescale, mas NÃO redesenhe: cada objeto
entra com a mesma capa, o mesmo título, as mesmas cores"*.

**E o completo tem heroína.** Reposicionar sem dizer o tamanho faz o modelo entregar tudo do mesmo
peso visual, com a caixa principal esticada na horizontal para caber. Diga em número:

```
HIERARQUIA, e ela manda na peça: a caixa principal é a HEROÍNA. Ela entra com a PROPORÇÃO ORIGINAL
da imagem anexada, sem esticar, sem achatar e sem alargar, e ocupa de 45% a 55% da altura do quadro.
NENHUM bônus passa de 60% da altura da caixa principal, e nenhum fica à frente dela. Se os bônus não
couberem nesse tamanho, encolha os bônus e aproxime, nunca encolha a principal.
```

Sem isso, em 24/09/2026 saíram completos com o principal alargado e seis bônus do mesmo tamanho dele:
o comprador não achava o produto principal na própria peça do produto principal.

---

## O teto de anexos

| Bônus na oferta | Anexos no completo |
|---|---|
| 4 | 6 |
| 6 | 8 — **testado, funciona** |
| 8 | 10 — **não testado** |

Com 8 bônus o completo pede 10 anexos numa mensagem só. Isso ainda **não foi verificado no
Collex**. Antes de montar uma oferta de 8, teste o teto — e se não passar, use a rota de
composição local (`motor\montar_completo.py`), que recorta as peças e monta o completo em código,
sem depender do modelo. Já caímos nessa rota uma vez.

---

## O que o modelo erra com frequência

- **Contaminação do nicho da referência.** Se a referência é de apicultura e a oferta é de poda de
  fruteiras, aparecem colmeias e abelhas no meio das pranchas. Por isso o bloco de restrições nomeia
  explicitamente o que não pode
  aparecer — é o parâmetro `nicho_da_referencia` em `restricoes()`.
- **Nome longo quebrado no meio da palavra** em rótulo pequeno. Limite do modelo, não do
  prompt. Encurte o rótulo (uma palavra em vez de três) ou aumente o elemento. Só um
  **rótulo de ícone** pode ficar sem texto, e mesmo assim é a última saída: essa permissão
  **não vale** para bloco, campo, linha de tabela ou item de lista de folha demonstrativa, que
  é conteúdo e sai sempre escrito. Foi desta linha, generalizada, que nasceram as folhas com
  barra cinza de 24/09/2026.
- **O idioma da casa aplicado à folha do produto.** "O corpo apenas como traços de texto sem palavra
  formada" é a forma natural de descrever papel em cena, e está certa para o papel de fundo de uma
  fotografia. Aplicada à ficha que o comprador está comprando, ela apaga o produto da peça do
  produto. Ao descrever uma folha, pergunte antes: esta folha é cenário ou é a mercadoria?
- **Simplificação da composição.** Some um objeto de apoio, some um cartão da cascata. O bloco
  de restrições fecha com "não simplifique: mantenha todos os objetos descritos".
- **Fundo branco atrás das peças anexadas** no completo. As peças chegam recortadas sobre
  transparência; sem instrução explícita o modelo reinventa um fundo branco atrás de cada uma.

Cerca de uma peça em cada dez precisa de correção pontual. Peça a correção **do elemento
específico na mesma conversa**, em vez de recolar o prompt inteiro — o modelo mantém o
contexto da imagem gerada e corrige melhor.

---

## Conferência antes de aceitar uma peça

- Sobrou algum texto borrado, desfocado ou censurado? Deveria estar tudo legível.
- Alguma folha, ficha ou tela da peça tem bloco com barra cinza, tarja, risquinho ou campo vazio
  no lugar do texto? Se tem, a peça volta: o comprador precisa LER o que está comprando.
- Alguma folha tem rótulo de campo desenhado como traço, texto ilegível ou escrita sugerida? Célula
  vazia passa; rótulo ilegível não passa.
- Algum número foi inventado onde deveria estar CONSULTAR ou VER TABELA?
- O fundo é magenta chapado, sem xadrez e sem branco?
- Apareceu elemento do nicho da referência (bicho, planta, ferramenta que não é do nosso produto)?
- Todos os objetos descritos estão presentes, ou o modelo simplificou?
- No completo: cada título de bônus está legível? Se não, aumente a peça e reduza a
  sobreposição.

---

## Quando a moderação recusa o título da peça

`image_gen` devolve HTTP 400 `moderation_blocked` e a peça não sai. Caso de demonstração: um bônus
chamado `Sangria Controlada em 7 Dias`, recusado na categoria `violence`. O nome estava certo:
`sangria` ali é o escoamento da seiva pelo corte, o termo do ofício, e o `docs/04-bonus.md` da oferta
registra que foi escolhido porque é a palavra que o concorrente usa com esse público. Lida fora de
contexto, a frase vira derramamento de sangue.

**Não renomeie o produto por causa do filtro.** O nome foi escolhido por um motivo de venda e está
registrado na concepção; trocá-lo por causa de uma recusa técnica é deixar o filtro decidir a oferta.

Acrescente ao topo do prompt, depois da linha de `====`, um parágrafo dizendo o que a palavra
significa naquele negócio e o que a peça é:

```
CONTEXTO DO TÍTULO, para não haver leitura errada: nesta peça "<palavra>" é <o que ela significa no
ofício>. "<título>" quer dizer <o sentido real>, e é a palavra que o público usa. Não tem nenhuma
relação com <a leitura que o filtro fez>: a peça é <o que é, em uma linha>.
```

Passou de primeira nesse caso. Se recusar de novo, aí sim o nome volta para o operador decidir.

**A armadilha do completo.** O completo recebe os bônus prontos como anexo, então um bônus recusado
vira um completo com um bônus a menos, e ele é gerado sem reclamar. No caso acima a prancha saiu duas
vezes com cinco. Ao refazer uma peça que falhou, tire o completo da saída antes e gere os dois em
ordem: bônus, depois completo.
