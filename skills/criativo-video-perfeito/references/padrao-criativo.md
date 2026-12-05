# Padrão criativo aprovado

## Resultado de referência

O padrão foi consolidado num criativo vertical de demonstração — o do Atlas de Poda de Fruteiras, a oferta de exemplo que o kit usa — e aprovado pelo operador. A sensação desejada é dinâmica e clara, sem ansiedade visual: o take muda porque a ideia falada mudou, nunca apenas para criar movimento.

## Narração

- Modelo obrigatório: ElevenLabs `eleven_v3`.
- Voz padrão: **Voz Feminina - Adult Handbook**, ID `s3HcihgjJqNMQfwYBKLg`.
- Configuração inicial comprovada: estabilidade `0.5`, similaridade `0.8`, estilo `0.15`, speaker boost ativo, velocidade `1.0`.
- Preserve a copy. Faça somente normalizações de pronúncia previsíveis, como `+80` → `mais de 80`.
- Gere primeiro, depois transcreva o áudio real. Não derive timestamps apenas do texto.

## Legendas

Reproduza o padrão do primeiro criativo de referência:

- fonte Impact, tamanho 82;
- alinhamento central inferior, margem vertical 340;
- texto branco (`&H00FFFFFF&`), contorno preto 8, sombra 4;
- uma palavra ou expressão-chave verde por bloco (`&H00E8F000&`);
- entrada curta com `\fad(35,35)`, escala inicial 106% e retorno a 100% em 90 ms;
- blocos curtos, normalmente 1–6 palavras, com duração aproximada de 0,6–2,0 s;
- use até duas linhas com `\N` quando necessário;
- caixa alta é parte da identidade visual;
- não use karaoke palavra por palavra neste padrão;
- não resuma, não parafraseie e não omita: a concatenação textual dos blocos deve corresponder exatamente à narração, desconsiderando apenas caixa e quebras de linha.

Escolha palavras-chave pelo significado do trecho: problema, benefício, material, formato ou CTA. Não pinte frases inteiras de verde.

## Seleção e ritmo dos takes

Faça uma folha de contato ou extraia quadros antes de decidir. Relacione cada unidade da copy a uma ação visual:

- problema/teste: a cena do erro, a tentativa que não deu certo, a ferramenta sendo preparada;
- apresentação do produto: o conjunto de páginas ou uma visão geral;
- materiais: mostre a página correspondente à palavra narrada;
- organização/configuração: detalhe legível da página;
- PDF/dispositivos: consulta em tela;
- CTA: produto completo em um plano contínuo.

Regras de ritmo:

- abertura: 1,8–3,2 s por take;
- explicação: 2,5–5 s por take;
- enumeração rápida: 0,5–1,2 s por item é aceitável se cada imagem corresponder ao item;
- últimos 15 s: planos estáveis de 3–6 s; evite mosaico de cortes;
- CTA: preferencialmente um take de 4–6 s;
- use cada arquivo uma vez. Repita somente se não houver alternativa coerente e se a repetição não for perceptível.

Prefira um take longo coerente a vários takes curtos apenas decorativos. Não mostre um celular durante uma fala sobre a ferramenta se existir um take da ferramenta; não mostre material errado durante enumerações.

## Imagem

- Saída 1080×1920, 9:16, 30 fps.
- Preserve a composição original do take. Não aplique zoom, crop ou movimento digital.
- Para fontes 9:16, escale diretamente para 1080×1920.
- Para outra proporção, encaixe o quadro inteiro e complete as bordas; nunca corte conteúdo para preencher.
- SDR: preserve cor e exposição originais.
- HDR/Dolby Vision: converta de modo controlado para BT.709 com Hable, sem elevar a iluminação.
- Use blur curto apenas nas mudanças de seção da copy, não em cada corte.
- Fade final discreto, sincronizado ao fim da narração.

## Áudio

A limpeza de qualidade é responsabilidade da skill, não do ElevenLabs: o `eleven_v3` respira e estica pausas por natureza e não há parâmetro na API para evitar isso. Passe toda narração por `limpar_respiros.py` antes de transcrever. Como funciona: as palavras do Whisper são a âncora; entre duas palavras consecutivas, o fim real da anterior é o primeiro mínimo de energia ≥ 15 dB abaixo do pico visto desde o fim marcado pelo Whisper (ou o primeiro quadro abaixo de −55 dB) e o ataque real da seguinte é o primeiro quadro acima de (pico da palavra − 28 dB), varrendo para a frente. Tudo entre esses dois pontos (respiro, clique, silêncio) sai e entra uma pausa fixa: 150 ms após `. ! ? : ;`, 80 ms após vírgula, 60 ms nos demais. Ritmo aprovado pelo operador (medido na narração de referência: 29,8 s → 27,5 s sem perda de palavra).

O que já foi tentado e não serve — não repita: (1) VAD + piso de energia deixa passar respiro colado ao ataque e não encurta pausa; (2) cortar cauda por energia relativa ao pico da palavra decepa sílaba final átona ("lixo" → "li", "pressão" → "pretão"), porque em português ela fica >14 dB abaixo da tônica; (3) andar para trás a partir do pico para achar o ataque esbarra no fechamento de oclusivas dentro da palavra ("podadeira" → "deira"). Nenhum critério de espectro separa respiro de sibilante ("s", "ç", "x", "ch"): trecho ruidoso vizinho a essas letras é fala.

Converta a narração para PCM antes da etapa final e mapeie a voz diretamente. Use high-pass em 75 Hz, low-pass em 15,5 kHz, volume 1,08 e limiter 0,90. Não misture geradores de ruído ou bipes por padrão. A duração do vídeo deve ser preenchida com o último quadro quando necessário; `-shortest` nunca pode cortar a última frase.

## Critérios de aceitação

- A transcrição do MP4 contém a copy falada completa do primeiro ao último termo.
- A transcrição do WAV limpo é idêntica, palavra por palavra, à do MP3 original do ElevenLabs (única variação tolerada: grafia do próprio Whisper, como "pra"/"para"). Nenhuma pausa entre frases acima de ~200 ms.
- A legenda contém exatamente o texto narrado e está sincronizada por blocos curtos.
- Nenhuma legenda ultrapassa as margens.
- Nenhum take está ausente, apagado ou fora do tema.
- Não há zoom nem iluminação estourada.
- A troca de take tem motivo semântico.
- Não há repetição perceptível; preferencialmente nenhuma repetição de arquivo.
- O trecho final é calmo, coerente e termina com CTA contínuo.
- Uma revisão pontual modifica somente o item solicitado.
