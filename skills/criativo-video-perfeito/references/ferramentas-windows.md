# Ferramentas e execução (Windows e Linux)

Os scripts Python em `scripts/` resolvem sozinhos onde estão ffmpeg, ffprobe e os modelos do Whisper
(`scripts/_ferramentas.py`). O que muda por sistema:

| | Windows (PC do operador) | Linux (servidor dos agentes) |
|---|---|---|
| ffmpeg | PATH (winget Gyan.FFmpeg) ou o binário do imageio-ffmpeg | `apt install ffmpeg` |
| faster-whisper | `%LOCALAPPDATA%\Temp\codex_stt_deps` | `pip install --user faster-whisper` |
| modelos do Whisper | `%LOCALAPPDATA%\Temp\codex_whisper_models` | `~/.cache/whisper` (ou `WHISPER_MODELOS`) |
| chave do ElevenLabs | segredo DPAPI (abaixo) | variável `ELEVENLABS_API_KEY` (agentes.env) |
| fonte das legendas | Impact (`%WINDIR%\Fonts\impact.ttf`) | Anton, o desenho condensado equivalente; o Fontname do .ass é trocado na cópia do render |

**A fonte não vem no kit** (é arquivo de mídia, com licença própria). No Linux, baixe a Anton
(OFL, Google Fonts) e ponha o `Anton-Regular.ttf` em `assets/fonts/` desta skill: o
`renderizar.py` procura `assets/fonts/*.ttf`, copia o que achar para a pasta do render e só então
troca o `Impact` do `.ass` por `Anton`. Sem o arquivo ali, ele deixa o Fontname como `Impact` e o
ffmpeg cai na fonte padrão do sistema — a legenda sai, mas fora do padrão visual.


## Dependências locais

Procure `ffmpeg` no PATH. Neste computador, o fallback conhecido é:

`%LOCALAPPDATA%\Temp\codex_video_deps\imageio_ffmpeg\binaries\ffmpeg-win-x86_64-v7.1.exe`

(É o binário do pacote `imageio-ffmpeg` copiado para lá. Se sumir, `python -c "import imageio_ffmpeg;print(imageio_ffmpeg.get_ffmpeg_exe())"` dá o caminho de origem.) Para `ffprobe` (duração das fontes e QA do MP4), use o ffmpeg instalado pelo winget (`Gyan.FFmpeg`), que está no PATH.

A chave do ElevenLabs está protegida por DPAPI em:

`%USERPROFILE%\.codex\secrets\elevenlabs_api_key.dpapi`

Nunca imprima, registre ou devolva a chave. O script de narração descriptografa apenas em memória e limpa o ponteiro BSTR no bloco `finally`.

O transcritor procura `faster_whisper` no ambiente ativo e no fallback `%LOCALAPPDATA%\Temp\codex_stt_deps`. O modelo fica em `%LOCALAPPDATA%\Temp\codex_whisper_models`.

## Timeline JSON

O renderizador recebe um JSON como este:

```json
{
  "transition_times": [4.8, 14.9, 22.2, 30.9, 40.4],
  "fade_start": 45.45,
  "fade_duration": 0.39,
  "allow_repeats": false,
  "segments": [
    {"path": "take-01.mp4", "start": 0.2, "duration": 2.32, "hdr": false},
    {"path": "subpasta/take-02.MOV", "start": 0.4, "duration": 3.18, "hdr": true}
  ]
}
```

`path` é relativo à pasta de takes. `start` e `duration` estão em segundos. A soma das durações deve cobrir a narração; o renderizador adiciona dois segundos de último quadro como proteção e encerra junto com o áudio.

`transition_times` contém somente mudanças de seção narrativa. Não liste todos os cortes.

## Processo recomendado

1. Use `rg --files <pasta>` para inventariar os vídeos.
2. Extraia um quadro representativo de cada arquivo e monte uma folha de contato.
3. Consulte a duração das fontes antes de escolher `start` e `duration`.
4. Gere a narração V3.
5. Limpe os respiros: `python limpar_respiros.py narracao.mp3 narracao_limpa.wav --relatorio respiros.json`. Transcreva o original e o limpo e confirme que as palavras batem.
6. Transcreva a narração limpa e crie os blocos ASS nas fronteiras das palavras.
7. Grave a timeline JSON.
8. Execute `renderizar_criativo.ps1`.
9. Transcreva o MP4 final e compare com a narração de origem.
10. Extraia uma folha geral e outra somente dos últimos 15 segundos.
11. Abra o MP4 final no Codex.

Mantenha arquivos temporários em uma subpasta específica de `%LOCALAPPDATA%\Temp`. Grave o resultado em uma pasta autorizada pelo usuário ou no diretório de artefatos da tarefa.
