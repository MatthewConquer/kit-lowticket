# Quanto custa um criativo, antes e depois de 08/11/2026

Medido na VPS: 4 núcleos, sem GPU utilizável, ffmpeg 6.1.1 (libx264, libass, zscale, tonemap),
faster-whisper `small` em CPU int8. Os takes são de iPhone: HEVC 10 bits, 1920x1080, 60 quadros por
segundo, em HLG.

As tarefas citadas são as de `superpowers/plans/2026-11-08-tempo-do-criativo.md`. Os tempos do render
saem do relatório de fases que a Tarefa 1 pôs no `renderizar.py`; os do fluxo, do histórico dos
tickets.

## O fluxo inteiro, o mesmo criativo antes e depois

**Mapas de Diagnóstico, produto.** 74,3 s de vídeo, 217 palavras. O de antes rodou dentro de um lote
de 3 e o de depois rodou sozinho, então parte da queda é a máquina livre.

| passo | 07/11, lote de 3, código velho | 08/11, sozinho, código novo |
|---|---|---|
| ler takes | 14s | 10s |
| narração | 23s | 22s |
| limpar respiros | 601s | 148s |
| timeline | 1076s | 567s |
| legendas | 0s | 0s |
| renderizar | 844s | 583s |
| validar | 48s | 55s |
| **total** | **2607s, 43,5 min** | **1385s, 23,1 min** |

**Vidro Automotivo, produto.** 41,1 s de vídeo, 121 palavras. No de depois a narração, a limpeza e a
transcrição foram reaproveitadas da rodada anterior, para medir sem gastar cota do ElevenLabs: os
passos que rodaram de verdade foram `timeline`, `legendas`, `renderizar` e `validar`.

| passo | 07/11, lote de 10, código velho | 08/11, sozinho, código novo |
|---|---|---|
| ler takes | 128s | 11s |
| narração | 12s | reaproveitada |
| limpar respiros | 174s | reaproveitada |
| timeline | 621s | 253s |
| legendas | 1s | 0s |
| renderizar | 1477s | 301s |
| validar | 342s | 33s |
| **total** | **2755s, 45,9 min** | **599s, 10,0 min** |

Com o passe final em `veryfast`, adotado no fim do dia, o render desse criativo cai para 168s e o
total para uns **466s, 7,8 min**.

## O render, fase por fase

Máquina livre nas duas pontas, `renderizar.py` chamado direto, fora do semáforo.

| | antes | Tarefa 2 | Tarefas 2 e 3 | ganho |
|---|---|---|---|---|
| HDR, 42,2 s, 6 trechos: soma dos trechos | 221,0s | 155,0s | **107,3s** | 2,06x |
| HDR: encode final | 136,1s | 147,2s | 145,9s | 0,93x |
| HDR: total | 358,2s | 303,5s | **254,5s** | 1,41x |
| sem HDR, 23,7 s, 7 trechos: soma dos trechos | 94,4s | 32,5s | **31,0s** | 3,05x |
| sem HDR: encode final | 87,3s | 91,8s | 84,8s | 1,03x |
| sem HDR: total | 182,6s | 125,3s | **116,7s** | 1,56x |

O encode final subiu 8% com a Tarefa 2 e voltou com a Tarefa 3: o intermediário em `crf 12` é um
arquivo maior e o passe final paga para ler. Num trecho de 11 s de take HDR, reler o intermediário
custa 2,04s em `crf 12`, 1,49s em `crf 17` e 2,88s no `crf 17` do `preset fast` antigo.

### Por que a Tarefa 2 não deu 40% sozinha em take HDR

O plano esperava 40% a partir de uma medição de um trecho de 6 s feita com a máquina ocupada, em que
o encode era 52% do custo. Medindo um trecho de 11 s de take HDR de verdade, filtro por filtro:

| variante | encode | tamanho | reler |
|---|---|---|---|
| `fast crf 17` (o de antes) | 56,5s | 21,5 MB | 2,88s |
| `ultrafast crf 12` (o de agora) | 25,8s | 68,3 MB | 2,04s |
| `ultrafast crf 15` | 27,4s | 50,7 MB | 1,65s |
| `ultrafast crf 17` | 24,1s | 41,3 MB | 1,49s |
| `veryfast crf 17` | 34,3s | 20,4 MB | 2,57s |

O piso de decode mais tonemap é de uns 22 s nesse trecho: o encode em si caiu de 32 s para 2 s e não
há mais nada para tirar dali. `crf 12` custa 1,7 s a mais que `crf 17` e devolve ao passe final um
intermediário menos degradado, então ficou `crf 12`. Os 40% chegam com a Tarefa 3 junto: 51%.

### A Tarefa 3 não muda o vídeo

Mesmo trecho pelos dois caminhos, encodado sem perda nos dois: PSNR infinito, 180 quadros e
6,000000 s em ambos. O `fps=30` só escolhe quais quadros passam, e escolhe os mesmos em qualquer
posição da cadeia. O que muda é que o tonemap deixa de processar os 30 que seriam descartados.

## O passe final: `medium` contra `veryfast`

Depois das Tarefas 2 e 3, o passe final virou a maior fatia do render. Num criativo de 41 s: os sete
trechos somam 84,7s e o passe final leva 228,8s, 72% do total.

| | passe final | render inteiro | arquivo |
|---|---|---|---|
| `medium` | 228,8s | 321,1s | 69,8 MB |
| `veryfast` | **73,3s** | **168,1s** | **67,5 MB** |

PSNR 44,6 dB e SSIM 0,9917 entre as duas saídas. O QA aprovou as duas com os mesmos números: 41,10 s,
1080x1920, 30 fps, 120 de 121 palavras, 98,8% de semelhança. Um quadro com as legendas queimadas, que
é a parte mais sensível a artefato de encode, não se distingue de um para o outro. O arquivo ficou
menor, não maior, que era o preço esperado.

`veryfast` é o padrão desde 08/11/2026. `PRESET_FINAL` volta a `medium` sem mexer em código. O
`crf 17` não é botão: é o alvo de qualidade do entregável.

## O lote: concorrência

Três renders ao mesmo tempo, o mesmo trabalho em três arranjos, mais a fila:

| arranjo | parede do lote | primeiro pronto |
|---|---|---|
| 3 por vez, núcleos livres (como era) | 613s | 613s |
| 2 por vez, 2 núcleos cada | 658s | 413s |
| **3 por vez, 2 núcleos cada (o de agora)** | **557s** | 557s |
| um de cada vez (fila) | uns 616s, soma dos solos | **254s** |

Numa máquina de 4 núcleos saturada, rearranjar não cria throughput: o trabalho total é o mesmo e só
muda quem espera. Limitar os núcleos de cada encode ganha 10%, porque a CPU para de trocar de
contexto. Limitar as VAGAS do semáforo perde 18%, porque a fila só adia o começo.

Fila não encurta o lote. Encurta a espera pelo PRIMEIRO criativo, de 557s para 254s, e alonga o
último. `MAX_MIDIA=1` faz isso sem mexer em código.

O passo `timeline` fica fora do semáforo de propósito: ele espera a API, não a CPU. Medido no
histórico, o fator de disputa por passo:

| passo | sozinho | disputando | fator |
|---|---|---|---|
| timeline | 1235s | 1114s | 0,9x |
| renderizar | 521s | 1489s | 2,9x |
| validar | 60s | 246s | 4,1x |
| limpar respiros | 59s | 601s | 10,2x |

## O chat contra o sistema

O mesmo criativo de Vidro Automotivo, 41,1 s, editado à mão numa conversa e produzido pelo sistema:

| | escolher os takes | render | QA | total |
|---|---|---|---|---|
| sistema | 253s | 301s | 33s | **599s, 10,0 min** |
| à mão, no chat | 486s | 100s | não rodou | **686s, 11,4 min** |

Por segundo de vídeo entregue: 14,6 s no sistema, 16,7 s à mão. O sistema ganha, e ainda entrega o
MP4 em SDR h264 aprovado no QA e a `timeline.md` escrita, que à mão foi redigida depois.

Os 100s do render à mão não vêm de montagem mais esperta. Vêm de pular o tonemap de HDR para SDR e
encodar em `libx265 ultrafast` em vez de `libx264`: as duas coisas mudam o entregável. Montar em uma
passada só, sem mudar o formato, vale uns 30 a 40 s de 301.

## O que foi medido e rejeitado

**Proxy por take.** Cerca de 5 s de CPU por segundo de take (decode 1,8 + tonemap 2,1 + escala 0,73 +
encode ultrafast 0,38). Uma oferta tem 8 a 12 takes e uns 360 s de material, do qual um criativo usa
60 s: converter tudo custa mais do que economiza enquanto cada oferta rende duas ou três peças. A
Tarefa 2 resolveu o mesmo desperdício tocando só no que entra no vídeo.

**Passe único com `filter_complex`.** Economiza o encode intermediário e a releitura dele: uns 30 a
40 s de 301, cerca de 12%. Em troca reescreve o render inteiro e tira o encaixe do `compor.aplicar`,
que é por onde entram os formatos (caixinha, tela verde, tela dividida, chip). Não vale.

**Semáforo em 2 vagas.** Medido e desfeito: perde 18% do lote.

**Cortar a `timeline.md`.** É a maior parte do que o agente escreve no passo mais caro, e é também a
única coisa que mostra o raciocínio do encaixe, com a citação literal do que se lê em cada take. Fica
como está. Se um dia virar decisão do operador, o lugar dela é esta linha, não uma otimização
silenciosa.

## A composição dos formatos

Um criativo com `formato` diferente de `inteiro` passa pelo `compor.py` entre o concat e as legendas.
Ele aplicava **uma passada inteira de ffmpeg por camada**, cada uma decodificando e reencodando o
vídeo todo em `preset fast crf 17`. O relatório de fases mostrou o preço disso pela primeira vez: num
criativo de 41 s com `caixinha` e `chip`, a composição era 226,0s de 413,0s, 55% do render, mais que
os sete trechos (106,2s) e o passe final (79,5s) somados.

Esse arquivo é intermediário: o passe final reencoda tudo de novo, então a qualidade dele não chega
no entregável. É o mesmo desperdício que a Tarefa 2 tirou dos trechos.

Medido sobre a entrada de verdade, que é o concat dos trechos com 277 MB:

| variante | tempo |
|---|---|
| 2 passadas, `fast crf 17` (como era) | 207,4s |
| 2 passadas, `ultrafast crf 12` | 54,2s |
| **1 passada com os dois overlays, `ultrafast crf 12`** | **30,9s** |

No criativo de verdade, render inteiro:

| | composição | render |
|---|---|---|
| como era | 226,0s | 413,0s |
| encode barato | 62,6s | 235,1s |
| **mais a passada única** | **31,1s** | **198,0s** |

SSIM 0,9886 contra a versão entregue, mesmo formato, e o quadro com o sticker e o chip não se
distingue. Um criativo com formato deixou de custar o dobro de um inteiro: 198s contra 168s.

Só PNGs **consecutivos** entram na mesma passada. As camadas `fundo`, `pip`, `dividida`, `moldura` e
`noticia` continuam uma por passada, porque cada uma tem filtro próprio e outro vídeo de entrada, e
pular por cima de uma delas mudaria o que fica na frente de quê.

## Onde o tempo está agora

Criativo de 41 s, sozinho na máquina, com tudo aplicado:

| passo | formato inteiro | com caixinha e chip |
|---|---|---|
| timeline | 253s | 368s |
| renderizar | 168s | 198s |
| limpar respiros | 63s | 63s |
| validar | 33s | 36s |
| ler takes | 11s | 8s |
| **total** | **528s, 8,8 min** | **673s, 11,2 min** |

Era 45,9 min no mesmo criativo em 07/11, dentro de um lote de dez.

O render está a uns 25% do piso do software em 4 núcleos sem GPU: o que corta mais ali é máquina,
não código. A timeline é o agente escolhendo qual take sustenta qual frase e escrevendo a prova
disso, e escolher take por frase não é conta.
