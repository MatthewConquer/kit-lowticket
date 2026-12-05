---
name: "Arsenal de Mockups 3D de Oferta"
description: "Gerencia o acervo de mockups 3D de produto (fundo magenta para recorte de croma) e monta o pacote de geracao de uma oferta. Duas fases: INGESTAO — recebe o link de uma pagina, baixa os mockups, classifica em principal/bonus/completo e escreve a entrada do catalogo; MONTAGEM — conduz a selecao de estilo com o usuario e gera a pasta prompts/ + anexos/ + PROMPT-COLLEX.md pronta para colar no Collex. Use quando o usuario disser 'adiciona esses mockups ao arsenal', 'extrai os mockups dessa pagina', 'achei uma pagina com mockups bons', 'monta os mockups da oferta X', 'estou na fase de mockup', 'quero um mockup de plano completo com N bonus', ou pedir mockup 3D de produto digital com bonus. NAO e para ilustracao chapada de slot de galeria nem para foto UGC de depoimento: isso e a skill lote-imagens-codex."
---

# Arsenal de Mockups 3D de Oferta

Esta skill opera um acervo que vive **fora** dela, em disco:

```
$OFERTAS_DIR/ARSENAL - Mockups\      (no servidor dos agentes: $OFERTAS_DIR/ARSENAL - Mockups)
```

O acervo começa VAZIO: esta skill traz o procedimento, não as peças. As famílias de mockup
prontas ficam no site público do arsenal, https://site-arsenal-three.vercel.app, de onde você
baixa as que quiser para dentro da pasta acima. Depois disso o acervo é seu: versione-o onde
preferir (um repositório git privado seu serve), fazendo `git pull` antes de usar e
`git add` / `commit` / `push` depois de ingerir peça nova.

A skill é o **procedimento**. O arsenal é a **matéria-prima**. Nunca copie o arsenal para
dentro da skill: ele cresce a cada página ingerida e pesa megabytes.

---

## As três categorias, e por que são separadas

Cada uma é escolhida por uma **chave diferente**. É isso que faz a conversa de seleção
funcionar — não adianta oferecer "prancheta" para o mockup do produto principal.

| Categoria | Pasta | Indexada por | Exemplo de item |
|---|---|---|---|
| **Principal** | `01-principal\` | como o produto aparece | leque de cards, pilha, caixa, tela |
| **Bônus** | `02-bonus\` | formato físico do objeto | prancheta, livro de capa dura, caderno espiral |
| **Completo** | `03-completo\` | **contagem de bônus**, depois arranjo | `06-bonus\`, `08-bonus\` |

Dentro de `01-principal` e `02-bonus` há subpastas por **família** — o conjunto de peças que
veio da mesma página de origem e compartilha linguagem visual. Não misture famílias numa
mesma oferta sem o usuário pedir: o resultado fica com cara de colagem.

O nome do arquivo **é** a chave do catálogo (`prancheta-azul.webp`, não `D-REF-bonus-1.webp`).
Ao ingerir material novo, renomeie para a chave antes de arquivar.

---

## A regra que governa a ordem de tudo

**O completo não é desenhado do zero: ele recebe as peças já geradas e as reposiciona.**

Disso decorrem duas coisas que não podem ser invertidas:

1. **Na geração**, a ordem é `01 principal` → `02..N bônus` → `último completo`. O completo
   entra com as peças anteriores como anexo. Descrever por escrito um objeto que já existe
   como imagem faz o modelo inventar uma segunda versão dele.

2. **Na seleção**, a ordem é o contrário do que parece natural: começa pelo **arranjo do
   completo**, porque é ele que restringe quais formatos de bônus cabem. Um arranjo de 8
   slots não sustenta oito objetos volumosos — eles se cobrem e nenhum título fica legível.

**Um arranjo de 4 não vira arranjo de 8 por escala.** Muda a profundidade, a sobreposição, o
que fica atrás e o tamanho mínimo em que um título ainda é lido. Se a oferta tem 8 bônus e o
arsenal só tem referência de 4, **diga isso ao usuário e peça um link com um completo de 8** —
não improvise em cima da referência errada.

---

## FASE A — Ingestão (o usuário manda um link)

1. **Baixe** as imagens de mockup da página com o `baixar.py` do motor do arsenal (ver "O motor do
   arsenal", abaixo). Deduplique por hash — páginas servem o mesmo arquivo em dois
   slots, e é comum um quinto das peças de uma página ser duplicata.
2. **Classifique** nas três categorias. Boa parte sai de graça: as páginas costumam nomear o
   próprio arquivo pelo slot (`planos-basico_mockup`, `bonus-bonus_3_img`,
   `planos-completo_mockup`).
3. **Conte as peças** de cada completo e arquive em `03-completo\<N>-bonus\`.
4. **Meça e descreva cada peça.** É aqui que está o valor da fase. A imagem sozinha não gera
   nada; o que gera é a descrição do objeto físico, do enquadramento, dos objetos 3D de apoio
   e do que vai na capa. Leia na imagem, **nunca de memória**. O padrão de descrição fica no
   `estilos.py` do motor do arsenal: uma função por família, devolvendo o parágrafo de objeto
   físico + enquadramento + apoio + capa.
5. **Grave** o cru em `fontes\<origem>\` e a cópia catalogada, já renomeada para a chave, na
   categoria certa.
6. **Mostre ao usuário** o que entrou e com que chave, para ele aprovar ou renomear. Atualize o
   `references/catalogo.md` **desta skill** (ver "O catálogo", abaixo).

Copia-se **formato físico e composição**. Não se copia texto, marca, logotipo nem fotografia
da peça de origem — isso já está travado no bloco de restrições.

---

## FASE B — Seleção (conversa com o usuário)

Conduza nesta ordem, sempre **recomendando com justificativa e deixando a escolha com ele**:

1. Quantos bônus tem a oferta?
2. Mostre os arranjos de completo disponíveis para essa contagem. Se não houver, pare e peça
   a referência.
3. Dado o arranjo escolhido, diga quantos objetos volumosos e quantos chatos ele comporta.
4. Recomende um formato para cada bônus **por afinidade com o conteúdo**, não por sorteio.
   Tabela de consulta pede prancheta com cartões; ficha que fica pregada na parede pede livro
   de alerta; guia com seções por espécie pede caderno de abas.
5. Escolha do principal — corre solta, sem a amarra do completo.

---

## FASE C — Montagem

Gere em `<oferta>\Mockups\<Vertente>\`:

- `prompts\NN-slug.txt` — um por peça, **fechado e autossuficiente**
- `anexos\` — referências renomeadas `A-REF-`, `B-REF-`, `C-REF-`… na ordem de anexação
- `PROMPT-COLLEX.md` — o bloco de carga para colar de uma vez

**Nome do bloco de carga.** Os fluxos do kit (`construir-oferta`, `refazer-mockups`) mandam gerar o
pacote para o Codex e leem um `PROMPT-CODEX`, pela skill `pacote-codex`. É o MESMO bloco: grave-o
com o nome que o seu caminho de geração usa — `PROMPT-CODEX` se você roda pelos fluxos do kit,
`PROMPT-COLLEX.md` se você cola à mão no Collex, que é onde este padrão foi medido.

O montador é o `build.py` do motor do arsenal. O conteúdo específico da oferta (títulos,
subtítulos, itens, render) é o único arquivo escrito do zero: um módulo por oferta, no
`motor\` do arsenal, com o nome da oferta.

**Regra de entrega inegociável:** cada `.txt` sai completo. Nunca "igual ao anterior trocando
X", nunca placeholder, nunca reticências. Se forem 9 prompts, escreva os 9 por extenso.

---

## FASE D — Pós-geração

- **Recorte do croma**: `motor\_tirar_magenta.py`. Alfa por distância do magenta, com remoção
  da contaminação nas bordas para não deixar franja rosa.
- **Composição local do completo**: `motor\montar_completo.py`. Rota alternativa quando o modelo
  não dá conta do arranjo — recorta as peças e monta o completo em código.

---

## O motor do arsenal

**Nenhum desses scripts vem no kit, e nenhum fica dentro desta skill.** Eles moram no `motor\` do
seu próprio arsenal (`$OFERTAS_DIR/ARSENAL - Mockups/motor/`), ao lado das peças, porque mudam
junto com o acervo. Quem instala escreve os cinco na primeira ingestão — são curtos, e o que cada
um precisa fazer está escrito aqui:

| Script | O que faz |
|---|---|
| `baixar.py` | Recebe a URL de uma página, baixa as imagens de mockup dela, deduplica por hash do conteúdo e grava em `fontes\<origem>\`. |
| `estilos.py` | Uma função por família, devolvendo o parágrafo de descrição da peça (objeto físico, enquadramento, objetos 3D de apoio, o que vai na capa). É o texto que a FASE A escreve lendo a imagem. |
| `build.py` | Monta `prompts\NN-slug.txt`, `anexos\` e `PROMPT-COLLEX.md` a partir do módulo da oferta + da família escolhida + do bloco magenta e das restrições de `references/regras-fixas.md`. |
| `_tirar_magenta.py` | Recorta o croma: alfa por distância de `#FF00FF`, limpando a contaminação de borda. **Este nome é fixo** — os fluxos do kit chamam exatamente `$OFERTAS_DIR/ARSENAL - Mockups/motor/_tirar_magenta.py`. |
| `montar_completo.py` | A rota de composição local: recorta as peças já geradas e monta o arranjo do completo em código, sem passar pelo modelo. |

Mais um arquivo por oferta, com o conteúdo dela (títulos, subtítulos, itens de cada folha), que é o
único escrito do zero a cada vez.

---

## O catálogo

`references/catalogo.md` **não existe num kit recém-instalado**: o acervo começa vazio, e é a FASE A
que cria o arquivo na primeira ingestão e acrescenta uma linha por peça depois disso. Ele é uma
tabela markdown, e o formato não é livre — o painel lê este arquivo para mostrar as famílias na tela
de escolha de estilo, pela chave entre acentos graves na primeira coluna e pela descrição na última:

```
| Chave | Categoria | Família | Descrição |
|---|---|---|---|
| `prancheta-azul` | bônus | familia-<origem> | prancheta A4 de metal azul com cartões soltos |
```

---

## Fronteira com outras skills

- **`lote-imagens-codex`** — ilustração chapada de slot de galeria e foto UGC de depoimento.
  Outro objeto. Se o pedido é imagem de grid ou depoimento, é lá.
- **`ugc-realista`** — prompt de cena fotográfica realista. Não se usa aqui.

---

## Referências

- Catálogo do que existe no seu acervo, com as chaves: `references/catalogo.md` (a FASE A o cria;
  formato em "O catálogo", acima)
- O que nunca muda entre ofertas (bloco magenta, restrições, tetos, armadilhas):
  `references/regras-fixas.md`
