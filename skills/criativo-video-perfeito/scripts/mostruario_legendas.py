# -*- coding: utf-8 -*-
"""Mostruário dos modelos de legenda em movimento: um MP4 curto (mesma frase, ~5 s) por modelo, para o operador escolher.

    python mostruario_legendas.py <pasta de saída> [--estilo padrao] [--fundo take.mp4]

Gera <saida>/<estilo>.mp4 (540x960, sem áudio). Sem --fundo usa um fundo cinza-azulado; com um take, usa os 5 primeiros
segundos dele.
"""
import argparse, io, json, os, shutil, subprocess, sys, tempfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _ferramentas import ffmpeg, rodar
from gerar_legendas import ESTILOS
from renderizar import fonte

if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8")
AQUI = Path(__file__).resolve().parent
COPY = u"Você ainda estuda por apostila solta? Os mais de 100 guias mostram o caminho."
# tempos de fala plausíveis (segundos) para as 13 palavras
TEMPOS = [(0.20, 0.45), (0.50, 0.75), (0.80, 1.15), (1.20, 1.35), (1.40, 1.85), (1.90, 2.35), (2.70, 2.85), (2.90, 3.10), (3.15, 3.30), (3.35, 3.55), (3.60, 3.90), (3.95, 4.15), (4.20, 4.70)]
DURACAO = 5.2


def _transcricao(pasta):
    ws = [{"start": a, "end": b, "word": w, "probability": 1.0} for (a, b), w in zip(TEMPOS, COPY.split())]
    d = {"language": "pt", "duration": DURACAO, "segments": [{"start": TEMPOS[0][0], "end": TEMPOS[-1][1], "text": COPY, "words": ws}]}
    p = os.path.join(pasta, "tr.json"); json.dump(d, io.open(p, "w", encoding="utf-8"), ensure_ascii=False); return p


def gerar(saida, estilo, fundo=None):
    ff = ffmpeg(); saida = os.path.abspath(saida); os.makedirs(saida, exist_ok=True)
    trabalho = tempfile.mkdtemp(prefix="mostr_"); nome_fonte = fonte(os.path.join(trabalho, "fonts"))
    tr = _transcricao(trabalho); cp = os.path.join(trabalho, "copy.txt"); io.open(cp, "w", encoding="utf-8").write(COPY)
    ass = os.path.join(trabalho, "legendas.ass")
    subprocess.run([sys.executable, str(AQUI / "gerar_legendas.py"), tr, cp, ass, "--chaves", "apostila,caminho", "--estilo", estilo], check=True, capture_output=True)
    txt = io.open(ass, encoding="utf-8-sig").read()
    if nome_fonte != "Impact":
        import re; txt = re.sub(r"^(Style: [^,]*,)Impact,", r"\1%s," % nome_fonte, txt, flags=re.M)
    io.open(ass, "w", encoding="utf-8-sig").write(txt)
    alvo = os.path.join(saida, estilo + ".mp4"); antes = os.getcwd(); os.chdir(trabalho)
    try:
        if fundo and os.path.exists(os.path.abspath(fundo)):
            rodar([ff, "-hide_banner", "-loglevel", "error", "-y", "-i", os.path.abspath(fundo), "-t", str(DURACAO), "-an",
                   "-vf", "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,fps=30,subtitles='legendas.ass':fontsdir='fonts',scale=540:960",
                   "-c:v", "libx264", "-preset", "fast", "-crf", "24", "-pix_fmt", "yuv420p", "-movflags", "+faststart", alvo], "mostruário " + estilo)
        else:
            rodar([ff, "-hide_banner", "-loglevel", "error", "-y", "-f", "lavfi", "-i", "color=c=0x2b3038:s=1080x1920:r=30:d=%s" % DURACAO,
                   "-vf", "subtitles='legendas.ass':fontsdir='fonts',scale=540:960", "-c:v", "libx264", "-preset", "fast", "-crf", "24", "-pix_fmt", "yuv420p",
                   "-movflags", "+faststart", alvo], "mostruário " + estilo)
    finally:
        os.chdir(antes); shutil.rmtree(trabalho, ignore_errors=True)
    return alvo


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("saida"); ap.add_argument("--estilo"); ap.add_argument("--fundo")
    a = ap.parse_args()
    for e in ([a.estilo] if a.estilo else list(ESTILOS)): print(gerar(a.saida, e, a.fundo))
