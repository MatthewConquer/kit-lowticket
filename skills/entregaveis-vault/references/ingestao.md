# Modo INGESTÃO — criar ou atualizar um estilo

> Lida no modo INGESTÃO, do passo 0 à pré-recomendação de oferta.
> Texto movido do SKILL.md em 2026-12-04 (skill-pasta), sem alteração de conteúdo.

### Modo INGESTÃO — criar ou atualizar um estilo

Quando o usuário traz um entregável novo. **Na prática ele traz um link**, não arquivos: as
primeiras referências do vault vieram todas do carrossel de uma página de vendas.

#### Passo 0 — extrair as peças do link

1. **Renderize a página, não baixe o HTML cru.** Carrossel carrega imagem sob demanda; um
   fetch simples pega as duas ou três primeiras e perde o resto. Abra no navegador interno,
   deixe o JS montar o carrossel e leia o DOM com a lista completa.
2. **Separe o entregável do resto por proporção** — é o sinal mais forte e funciona sozinho.
   As peças do entregável têm todas o mesmo formato; mockup é 1:1, depoimento é 4:5, ícone é
   pequeno e quadrado. Agrupe por proporção antes de olhar qualquer imagem.
   Reforços, quando existirem: a posição no DOM (o contêiner do carrossel é distinto do grid
   de bônus e do hero) e o nome do arquivo, que em muitas páginas carrega o rótulo do slot —
   `bonus-bonus_3_img`, `planos-basico_mockup`.
3. **Tente o original antes de aceitar o derivado.** CDN costuma servir uma versão
   redimensionada e manter a original atrás de um parâmetro de tamanho. Às vezes volta 1536 ou
   2048 em vez de 900.
4. **Confirme o grupo com o usuário** antes de gravar, mostrando quantas peças e em que
   proporção.

#### O teto de resolução, e o que ele custa

O que a página serve costuma ser 900px no lado maior. Foi o que veio nas primeiras ingestões
(`900×600` num estilo paisagem 3:2, `900×1273` num A4 retrato). Deu para construir os
estilos, mas com limite conhecido:

| Medida | Sobrevive a 900px? |
|---|---|
| Hex das cores | sim, com desvio pequeno da compressão webp |
| Proporções e razões entre elementos | sim |
| Relação estrutural entre blocos | sim |
| **Espessura de traço em px** | **não** — é sub-pixel nessa escala |

Os cotovelos de 1px que ligam os blocos do flashcard são justamente o elemento que o
`ESTILO.md` registra como *o mais fácil de perder na reprodução*. Não é coincidência: a
referência não tinha resolução para ele. É por isso que a **Regra 3 exige razão, e não só
medida absoluta** — a razão contra o segundo maior elemento sobrevive a qualquer
redimensionamento; o "1px" não.

Onde a resolução não permitiu medir, **escreva no `ESTILO.md` que não permitiu**, em vez de
chutar um número.

#### O carrossel é vitrine, não amostra

A página escolhe as peças mais bonitas, não as mais representativas. Isso morde direto na
Regra 5: se o vendedor pôs cinco páginas com a mesma âncora ilustrada, a auditoria conclui que
a âncora é invariante — e ela pode ter cinco formas no material completo. Foi o que aconteceu
num estilo de pôster-aula.

Todo `ESTILO.md` nascido de link fecha com a ressalva: *observado a partir de N peças do
carrossel; dimensões rotativas podem estar subrepresentadas.* Se depois aparecer o PDF ou mais
páginas, a segunda passada corrige.

#### Passo 1 em diante

1. Salve as imagens em `estilos/{seu-cofre}/{nome}/refs/paginas/` (e nas outras pastas conforme o tipo)
2. **Leia todas as imagens** com a ferramenta Read — nunca escreva o ESTILO.md sem olhar
3. Escreva `ESTILO.md` cobrindo, nesta ordem:
   - **Pré-recomendação de oferta** — a primeira seção do arquivo, antes da leitura do material. Seis itens fixos, ver "A pré-recomendação de oferta" abaixo
   - **Leitura do material** — que tipo de peça é (flashcard, infográfico-aula, ficha, mapa mental, checklist), para quem fala (estudante, profissional de campo, dono de varejo, organizador), qual o tom, qual a função de uso (consulta rápida, estudo, aplicação passo a passo)
   - **Invariante × rotativo** — a tabela de duas colunas da Regra 5, com o catálogo dos valores de cada dimensão que roda
   - **Estrutura** — como os blocos se relacionam entre si, e a geometria da ligação entre eles
   - **Formato e grade** — proporção, orientação, margens, número de blocos por página, densidade
   - **Anatomia da página** — cabeçalho, corpo, rodapé, numeração, faixa lateral
   - **Tipografia** — família por nível, peso, caixa, espaçamento
   - **Paleta** — hex de cada cor com a função dela
   - **Componentes recorrentes** — pílulas, tabelas, badges, caixas de alerta, callouts
   - **Tratamento de imagem** — fotografia, ilustração, render, iluminação
   - **Ornamentos e assinatura visual** — o detalhe que identifica a linha
   - **O que NÃO fazer** — os desvios que quebram o estilo
4. Escreva `PROMPT-BASE.md` com as lacunas do nicho
5. Registre o estilo no `INDEX.md` do seu cofre (`estilos/{seu-cofre}/INDEX.md`)

#### A pré-recomendação de oferta

Todo `ESTILO.md` abre com a seção **`## Pré-recomendação de oferta`**, antes da leitura do
material. Ela responde à pergunta que vem antes de qualquer prompt: *este estilo serve para a
oferta que eu estou montando?* É um resumo de produto, não de desenho — e é o que a fase de
modelagem consulta para escolher o estilo do entregável sem abrir as referências.

Seis itens, sempre nesta ordem e com estes rótulos em negrito:

| Item | O que responde |
|---|---|
| **Formato de oferta em que encaixa** | Como a oferta se chama e se conta: "banco de N fichas por item", "pack de N diagramas por modelo", "coleção de N mapas-aula por tema". A unidade (item, modelo, sintoma, tema) e o que o volume vende. |
| **Promessa que o estilo sustenta** | A headline que o entregável consegue provar visualmente, e **qual elemento da folha é o argumento** — a régua de tensões, a caixa de erro × ação, o nome gigante no centro. |
| **Persona de origem + transporta bem para** | Quem comprou o original, e a lista de nichos em que o mesmo esqueleto funciona. O critério é a **unidade de conteúdo** (peça com código, sintoma com sequência, insumo com combinações), não o tema. |
| **O que o carrossel vende** | O que o comprador lê nas 6 imagens da página de vendas antes de ler qualquer texto: densidade, calor, autoridade de bancada, "coleção". |
| **Onde NÃO encaixa** | Os tipos de oferta e de público em que o estilo perde força — com o nome do estilo do vault que serve no lugar, quando houver. |
| **Sinal de oferta** | O padrão da oferta de origem: faixa de ticket, volume no nome, número de bônus, básico × completo, o que a página promete como formato (A4 imprimível, tela). E os avisos: marca registrada, lixo tipográfico, resolução. |

Regras:

- **Escreva a pré-recomendação depois do resto do `ESTILO.md`, não antes.** Ela resume o que a
  auditoria descobriu; escrita primeiro, vira chute.
- Cada "transporta bem para" precisa passar no teste da unidade: se o nicho não tem a mesma
  unidade de conteúdo (uma placa, um sintoma, um insumo), não entra na lista.
- O "onde NÃO encaixa" aponta para outro estilo do vault sempre que existir um. É o que faz o
  vault funcionar como cardápio: o usuário chega com a oferta, e a seção diz *este não, aquele*.
- A `INDEX.md` de cada cofre leva uma coluna **Encaixe de oferta** com o formato em uma linha
  (o primeiro item, resumido), para dar para escolher sem abrir o `ESTILO.md`.
