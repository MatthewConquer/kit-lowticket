# -*- coding: utf-8 -*-
"""Recorta a pessoa de um take (matting de vídeo, RobustVideoMatting em ONNX, CPU) para a janela de canto da tela verde.

    python recortar.py <take> --saida <pasta> [--de 0.2] [--duracao 8] [--largura 432] [--modelo rvm_mobilenetv3_fp32.onnx]

Escreve <pasta>/pessoa_rgb.mp4 (cor) e <pasta>/pessoa_alpha.mp4 (máscara em cinza): o compor.py junta os dois com
alphamerge. Se o take foi gravado em tela verde de verdade (fundo verde dominante), usa chroma key do ffmpeg, que é
instantâneo e perfeito; senão roda o modelo, frame a frame, com os estados recorrentes (é isso que segura o cabelo
e evita tremer entre frames). Processa na largura da janela (padrão 432 px = 40% de 1080), o que deixa ~10 fps em
4 vCPU: um trecho de 10 s leva uns 30 s.

Modelo: RVM_MODELO ou ~/modelos/rvm_mobilenetv3_fp32.onnx (Apache 2.0, github.com/PeterL1n/RobustVideoMatting).
"""
import argparse, os, subprocess, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _ferramentas import ffmpeg, rodar

MODELO = os.environ.get("RVM_MODELO") or os.path.join(os.path.expanduser("~"), "modelos", "rvm_mobilenetv3_fp32.onnx")


def _n(v): return ("%.3f" % float(v)).rstrip("0").rstrip(".")


def dimensoes(ff, take):
    probe = os.path.join(os.path.dirname(ff), "ffprobe" + (".exe" if ff.lower().endswith(".exe") else ""))
    if not os.path.exists(probe): probe = "ffprobe"
    out = subprocess.run([probe, "-v", "error", "-select_streams", "v:0", "-show_entries", "stream=width,height,r_frame_rate:stream_tags=rotate:stream_side_data=rotation", "-of", "default=nw=1", take],
                         capture_output=True, text=True).stdout
    d = dict(l.split("=", 1) for l in out.strip().splitlines() if "=" in l)
    w, h = int(d.get("width", 1080)), int(d.get("height", 1920))
    rot = abs(int(float(d.get("TAG:rotate") or d.get("rotation") or 0)))
    if rot in (90, 270): w, h = h, w
    num, den = (d.get("r_frame_rate") or "30/1").split("/"); fps = float(num) / float(den or 1)
    return w, h, fps


def fundo_verde(ff, take, de):
    """Média de cor de um quadro: verde dominante = tela verde real."""
    p = subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-ss", _n(de), "-i", take, "-frames:v", "1", "-vf", "scale=32:32", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True)
    buf = p.stdout
    if len(buf) < 32 * 32 * 3: return False
    import numpy as np
    a = np.frombuffer(buf, dtype=np.uint8).reshape(-1, 3).astype(int)
    verde = (a[:, 1] > 100) & (a[:, 1] > a[:, 0] + 40) & (a[:, 1] > a[:, 2] + 40)
    return verde.mean() > 0.45


def recortar(take, saida, de=0.0, duracao=None, largura=432, modelo=MODELO, fps_saida=30):
    ff = ffmpeg(); os.makedirs(saida, exist_ok=True)
    rgb, alpha = os.path.join(saida, "pessoa_rgb.mp4"), os.path.join(saida, "pessoa_alpha.mp4")
    w0, h0, fps0 = dimensoes(ff, take)
    w = int(largura) // 2 * 2; h = int(round(h0 * w / w0)) // 2 * 2
    corte = ["-ss", _n(de)] + (["-t", _n(duracao)] if duracao else [])
    modo = "chroma" if fundo_verde(ff, take, de) else "rvm"
    if modo == "chroma":
        vf = "scale=%d:%d:flags=lanczos,fps=%d,format=rgba,chromakey=0x00FF00:0.30:0.10,despill=type=green" % (w, h, fps_saida)
        rodar([ff, "-hide_banner", "-loglevel", "error", "-y"] + corte + ["-i", take, "-filter_complex", "[0:v]%s,split[c][m];[c]format=yuv420p[rgb];[m]alphaextract,format=gray[al]" % vf,
               "-map", "[rgb]", "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-an", rgb,
               "-map", "[al]", "-c:v", "libx264", "-preset", "fast", "-crf", "12", "-pix_fmt", "yuv420p", "-an", alpha], "falha no chroma key")
        print("recorte por chroma key (tela verde real):", rgb); return rgb, alpha
    import numpy as np, onnxruntime as ort
    if not os.path.exists(modelo): sys.exit("modelo RVM não encontrado: " + modelo)
    sess = ort.InferenceSession(modelo, providers=["CPUExecutionProvider"])
    # decodifica em rgb24 na resolução da janela; o modelo recebe a imagem inteira (downsample interno pelo ratio)
    dec = subprocess.Popen([ff, "-hide_banner", "-loglevel", "error"] + corte + ["-i", take, "-vf", "scale=%d:%d:flags=lanczos,fps=%d" % (w, h, fps_saida), "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    enc_rgb = subprocess.Popen([ff, "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", "%dx%d" % (w, h), "-r", str(fps_saida), "-i", "-",
                                "-c:v", "libx264", "-preset", "fast", "-crf", "16", "-pix_fmt", "yuv420p", "-an", rgb], stdin=subprocess.PIPE)
    enc_al = subprocess.Popen([ff, "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", "%dx%d" % (w, h), "-r", str(fps_saida), "-i", "-",
                               "-c:v", "libx264", "-preset", "fast", "-crf", "12", "-pix_fmt", "yuv420p", "-an", alpha], stdin=subprocess.PIPE)
    rec = [np.zeros([1, 1, 1, 1], dtype=np.float32)] * 4
    ratio = np.array([min(1.0, 512.0 / max(w, h))], dtype=np.float32)   # regra do RVM: ~512 px no lado maior
    n = 0; tam = w * h * 3
    while True:
        buf = dec.stdout.read(tam)
        if len(buf) < tam: break
        src = np.frombuffer(buf, dtype=np.uint8).reshape(h, w, 3).astype(np.float32) / 255.0
        src = np.transpose(src, (2, 0, 1))[None]
        if n == 0:
            # aquecimento: o modelo é recorrente e os primeiros quadros saem sujos sem contexto; passa o 1º quadro 6 vezes
            for _ in range(6):
                _, _, *rec = sess.run([], {"src": src, "r1i": rec[0], "r2i": rec[1], "r3i": rec[2], "r4i": rec[3], "downsample_ratio": ratio})
        fgr, pha, *rec = sess.run([], {"src": src, "r1i": rec[0], "r2i": rec[1], "r3i": rec[2], "r4i": rec[3], "downsample_ratio": ratio})
        a = np.clip(pha[0, 0], 0, 1)
        # cor: o foreground previsto sobre preto onde o alfa é baixo evita franja da cor de fundo
        cor = np.clip(fgr[0], 0, 1)
        enc_rgb.stdin.write((np.transpose(cor, (1, 2, 0)) * 255).astype(np.uint8).tobytes())
        enc_al.stdin.write((a * 255).astype(np.uint8).tobytes())
        n += 1
    dec.stdout.close(); enc_rgb.stdin.close(); enc_al.stdin.close(); enc_rgb.wait(); enc_al.wait(); dec.wait()
    if n == 0: sys.exit("nenhum quadro decodificado de " + take)
    print("recorte por RVM: %d quadros, %dx%d -> %s" % (n, w, h, rgb)); return rgb, alpha


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("take"); ap.add_argument("--saida", required=True); ap.add_argument("--de", type=float, default=0.0)
    ap.add_argument("--duracao", type=float); ap.add_argument("--largura", type=int, default=432); ap.add_argument("--modelo", default=MODELO)
    a = ap.parse_args()
    recortar(a.take, a.saida, a.de, a.duracao, a.largura, a.modelo)


if __name__ == "__main__":
    main()
