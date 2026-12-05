# -*- coding: utf-8 -*-
"""Onde estão ffmpeg, ffprobe e os modelos do Whisper, no Windows (PC do operador) e no Linux (servidor)."""
import os, shutil, subprocess, sys
from pathlib import Path

LOCAL = Path(os.environ.get("LOCALAPPDATA", "")) / "Temp"


def whisper_pronto():
    """Deixa o faster_whisper importável: no PC ele vive no fallback codex_stt_deps; no servidor, no pip do usuário."""
    dep = LOCAL / "codex_stt_deps"
    if os.name == "nt" and dep.exists() and str(dep) not in sys.path: sys.path.insert(0, str(dep))


def modelos_whisper():
    """Pasta dos modelos: WHISPER_MODELOS, ou a do Codex no Windows, ou ~/.cache/whisper no Linux."""
    p = os.environ.get("WHISPER_MODELOS", "")
    if p: return p
    if os.name == "nt": return str(LOCAL / "codex_whisper_models")
    return os.path.join(os.path.expanduser("~"), ".cache", "whisper")


def nucleos_ffmpeg():
    """Quantos nucleos cada ENCODE pede. A maquina tem 4 e o semaforo deixa 3 passos de midia juntos
    (2 foi medido e e pior: a fila so adia o comeco). Medido em 08/11/2026 num lote de 3 renders:
    613s com os nucleos livres, 557s com 2 por encode. O que se ganha e troca de contexto, nao
    trabalho.

    Isto entra como opcao de SAIDA do ffmpeg, entao limita o libx264 e NAO limita o decoder nem o
    grafo de filtros, que num take HDR sao a maior parte do custo (decode mais tonemap sao uns 22 s
    dos 25,8 s de um trecho de 11 s). Limitar aqueles seria -threads antes do -i e
    -filter_complex_threads, e isso ainda nao foi medido. Devolve texto porque vai direto na linha
    do ffmpeg."""
    return os.environ.get("FFMPEG_THREADS", "2")


def nucleos_whisper():
    """O mesmo para o ctranslate2, que e quem roda o faster-whisper."""
    try:
        return max(1, int(os.environ.get("WHISPER_THREADS", "2")))
    except ValueError:
        return 2


def opcoes_whisper(modelo="small"):
    """Como o WhisperModel e construido em todo lugar: CPU, int8, a pasta de modelos desta maquina e
    o numero de nucleos. Num lugar so porque o transcrever_audio.py e o limpar_respiros.py tinham a
    mesma linha copiada, e o numero de nucleos tem de valer para os dois."""
    return {"model_size_or_path": modelo, "device": "cpu", "compute_type": "int8",
            "download_root": modelos_whisper(), "cpu_threads": nucleos_whisper()}


def ffmpeg():
    p = shutil.which("ffmpeg")
    if p: return p
    cand = LOCAL / "codex_video_deps" / "imageio_ffmpeg" / "binaries" / "ffmpeg-win-x86_64-v7.1.exe"
    if cand.exists(): return str(cand)
    try:
        import imageio_ffmpeg; return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception: pass
    sys.exit("ffmpeg não encontrado (PATH, imageio-ffmpeg ou apt install ffmpeg)")


def ffprobe():
    p = shutil.which("ffprobe")
    if p: return p
    sys.exit("ffprobe não encontrado (winget Gyan.FFmpeg no Windows, apt install ffmpeg no Linux)")


def rodar(cmd, erro):
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode: sys.exit("%s\n%s" % (erro, (p.stderr or p.stdout)[-1500:]))
    return p.stdout


def sonda(caminho):
    """Duração, largura, altura, fps, transferência de cor (HDR) e presença de áudio de um vídeo."""
    import json
    out = rodar([ffprobe(), "-v", "error", "-print_format", "json", "-show_format", "-show_streams", caminho], "ffprobe falhou em " + caminho)
    j = json.loads(out); v = next((s for s in j.get("streams", []) if s.get("codec_type") == "video"), {})
    fps = v.get("avg_frame_rate") or "0/1"
    try: n, d = fps.split("/"); fps = round(float(n) / float(d), 2) if float(d) else 0
    except Exception: fps = 0
    rot = 0
    for sd in v.get("side_data_list", []) or []:
        if "rotation" in sd: rot = int(sd["rotation"])
    if (v.get("tags") or {}).get("rotate"): rot = int(v["tags"]["rotate"])
    w, h = int(v.get("width") or 0), int(v.get("height") or 0)
    if rot % 180: w, h = h, w
    return {"duracao": float(j.get("format", {}).get("duration") or v.get("duration") or 0), "largura": w, "altura": h, "fps": fps,
            "hdr": (v.get("color_transfer") or "") in ("smpte2084", "arib-std-b67"),
            "audio": any(s.get("codec_type") == "audio" for s in j.get("streams", []))}
