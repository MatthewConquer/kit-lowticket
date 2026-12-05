# Modelo do PROMPT-CODEX.txt

`scripts/pacote.py` lê o bloco abaixo e troca os campos entre chaves: `{TITULO}` (primeira frase, sem
ponto), `{TOTAL}`, `{ANEXOS}` (uma frase descrevendo o que há em anexos/), `{ETAPAS}` (as etapas numeradas,
com a dependência explícita), `{CONFERIR_EXTRA}` (a conferência específica do lote: idioma, números,
códigos), `{NAO_FAZER_EXTRA}`, `{CONTAGEM}` (gerada), `{PRIMEIRA}` e `{ULTIMA}` (nomes dos .txt).

```
{TITULO}. Cada peça tem um prompt fechado num arquivo .txt, com um cabeçalho dizendo o que anexar, o tamanho, o fundo e o nome de saída. Sua tarefa é executar a geração em massa, na ordem certa, sem alterar nada do conteúdo dos prompts.

ESTRUTURA DA PASTA
- prompts/   {TOTAL} arquivos .txt, um por imagem, cada um com o prompt COMPLETO e fechado.
- anexos/    {ANEXOS}.
- saida/     onde salvar, com o caminho exato que cada cabeçalho indica.

CADA ARQUIVO .txt COMEÇA COM UM CABEÇALHO DE CINCO LINHAS, ANTES DA LINHA DE SINAIS DE IGUAL:
  ANEXE, NESTA ORDEM: …      as imagens a anexar na chamada, na ordem exata. As que começam com "anexos/" estão na pasta anexos/; as que começam com "saida/" são imagens que VOCÊ gerou antes, nesta mesma sessão.
  OFERTA: …                  a oferta e o número da peça.
  TAMANHO: …  |  FUNDO: …    o tamanho da imagem e se o fundo é transparente ou opaco.
  SALVE COMO: saida/…        o caminho e o nome exatos do arquivo de saída.
O cabeçalho é instrução para você. O PROMPT é tudo o que vem DEPOIS da linha de sinais de igual: é isso que vai para o modelo de imagem, inteiro, sem o cabeçalho.

A ORDEM É UMA CADEIA DE DEPENDÊNCIA, NÃO UMA SUGESTÃO
Algumas peças anexam imagens que outras peças produzem (as linhas "saida/…" do cabeçalho). Gere nesta ordem:

{ETAPAS}

Nunca gere uma peça antes de as imagens que ela anexa existirem em saida/. Se uma dependência falhou, registre e pule a peça dependente, sem inventar a imagem que falta.

O QUE FAZER EM CADA PEÇA
1. Leia o cabeçalho. Anexe as imagens listadas, NA ORDEM EXATA: a primeira é a "IMAGEM 1" que o prompt menciona, a segunda é a "IMAGEM 2", e assim por diante. Nunca anexe uma imagem a mais, a menos ou fora de ordem: o prompt se refere a cada uma pelo número.
2. Envie o prompt inteiro (tudo depois da linha de sinais de igual), exatamente como está, do primeiro ao último caractere. Se a API oferecer modo de edição de imagem (image edit) com as imagens anexadas como entrada, use esse modo: ele preserva melhor a composição, a fotografia e os objetos da referência.
3. Use o modelo de imagem mais capaz disponível na conta (gpt-image-1 ou superior), qualidade máxima, UMA imagem por chamada, no TAMANHO do cabeçalho (1024x1024, 1024x1536 ou 1536x1024). Quando o cabeçalho diz FUNDO: transparente, passe o parâmetro de fundo transparente (background="transparent") e salve em PNG com canal alfa; quando diz opaco, fundo normal.
4. Salve com o caminho e o nome EXATOS da linha SALVE COMO. Não renomeie, não numere de outro jeito, não crie outras subpastas: os nomes batem com os dos arquivos que a página ou o livro já usa.
5. Ao terminar cada imagem, abra o arquivo salvo e confira, com um modelo com visão: que ele existe e não está vazio; que o tamanho e o fundo são os do cabeçalho; que o texto é exatamente o do prompt, letra por letra, com acentos, e que nenhum texto da imagem de referência sobrou; {CONFERIR_EXTRA} Se qualquer item falhar, gere essa peça de novo uma única vez. Se errar pela segunda vez, registre em "saida/_falhas.txt" e siga.
6. Nas peças que anexam imagens geradas antes, confira ainda que as peças anexadas aparecem REPRODUZIDAS, com os mesmos textos e cores que já tinham, e não redesenhadas.
7. Rode com concorrência baixa (2 a 3 chamadas simultâneas) dentro de cada etapa, respeitando os limites de taxa da API. Em erro 429 ou 5xx, espere e tente de novo até 3 vezes com espera crescente. Se uma peça falhar as 3 vezes, registre o nome do arquivo e a mensagem de erro em "saida/_falhas.txt" e siga.
8. Seja retomável: antes de gerar qualquer peça, verifique se o .png correspondente já existe em saida/. Se existir, pule. Se eu rodar este mesmo pedido de novo, você gera apenas o que falta.
9. Ao final, escreva "saida/_relatorio.txt" com: quantas peças foram geradas, quantas foram puladas por já existirem, a lista completa de falhas (ou "nenhuma") e a conferência final de que existem {CONTAGEM}, com os nomes exatos das linhas SALVE COMO. Se a conta não bater, diga exatamente quais faltam.

O QUE NÃO FAZER
- Não reescreva, não resuma, não "melhore", não traduza e não acrescente nada a nenhum prompt. O texto de cada arquivo é a peça final e vai inteiro para o modelo.
- Não gere nenhuma peça sem as imagens do cabeçalho anexadas, na ordem do cabeçalho.
- Não junte dois ou mais prompts numa mesma chamada. Não gere mais de uma variação por prompt.
- Não use as imagens de referência como resultado: elas entram só como entrada da chamada.
{NAO_FAZER_EXTRA}- Não me faça perguntas no meio do processo. Se algo falhar, registre em _falhas.txt e continue. Só me chame no final, com o conteúdo de "saida/_relatorio.txt".

Comece agora pelo arquivo {PRIMEIRA} e siga a ordem das etapas até {ULTIMA}.
```
