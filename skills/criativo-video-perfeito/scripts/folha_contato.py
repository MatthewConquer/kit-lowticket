# -*- coding: utf-8 -*-
"""Inventário dos takes + folha de contato: o que se olha antes de montar a timeline.

    python folha_contato.py <pasta dos takes> [--saida <pasta>] [--quadros 3]

Grava em --saida (padrão: <takes>/_inventario):
  takes.json            um item por vídeo: path (relativo à pasta), duracao, largura, altura, fps, hdr, audio, quadros
  quadros/<take>-N.jpg  N quadros por take (início, meio, fim), 360 px de largura
  folha-contato.jpg     todos os takes numa grade, com nome e duração (várias folhas se passar de 30 takes)
Só vídeo (.mp4 .mov .m4v .mkv .webm .avi); pastas que começam com _ são ignoradas.
"""
import argparse, io, json, os, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _ferramentas import ffmpeg, rodar, sonda

if hasattr(sys.stdout, "reconfigure"): sys.stdout.reconfigure(encoding="utf-8")
EXT = (".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi")


def listar(takes):
    out = []
    for raiz, dirs, fs in os.walk(takes):
        dirs[:] = sorted(d for d in dirs if not d.startswith("_") and not d.startswith("."))
        for f in sorted(fs):
            if f.lower().endswith(EXT) and not f.startswith("."): out.append(os.path.relpath(os.path.join(raiz, f), takes).replace("\\", "/"))
    return out


def quadro(ff, video, t, saida, largura=360):
    rodar([ff, "-hide_banner", "-loglevel", "error", "-y", "-ss", "%.2f" % max(0, t), "-i", video, "-frames:v", "1",
           "-vf", "scale=%d:-2" % largura, "-q:v", "4", saida], "não consegui extrair quadro de " + video)


def inventariar(takes, saida=None, n_quadros=3):
    ff = ffmpeg(); saida = saida or os.path.join(takes, "_inventario"); qdir = os.path.join(saida, "quadros"); os.makedirs(qdir, exist_ok=True)
    itens = []
    for rel in listar(takes):
        p = os.path.join(takes, rel); info = sonda(p); d = info["duracao"]
        base = rel.replace("/", "__").rsplit(".", 1)[0]
        tempos = [min(d * 0.1, 1.0)] if n_quadros <= 1 else [d * (0.08 + 0.84 * k / (n_quadros - 1)) for k in range(n_quadros)]
        qs = []
        for k, t in enumerate(tempos, 1):
            q = os.path.join(qdir, "%s-%d.jpg" % (base, k))
            try: quadro(ff, p, t, q); qs.append(os.path.relpath(q, saida).replace("\\", "/"))
            except SystemExit as ex: print("aviso:", ex)
        info.update({"path": rel, "quadros": qs}); itens.append(info)
        print("%-50s %6.2f s  %dx%d  %s fps%s" % (rel, d, info["largura"], info["altura"], info["fps"], "  HDR" if info["hdr"] else ""))
    json.dump({"takes": itens, "pasta": os.path.abspath(takes)}, io.open(os.path.join(saida, "takes.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    folhas = folha(itens, saida)
    print("%d takes; folha(s): %s" % (len(itens), ", ".join(folhas)))
    return itens


def folha(itens, saida, por_folha=30, colunas=5):
    """Grade com o quadro do meio de cada take, rótulo com número, nome e duração."""
    try: from PIL import Image, ImageDraw, ImageFont
    except ImportError: print("aviso: sem Pillow, folha de contato não gerada"); return []
    W, H, R = 360, 640, 46; folhas = []
    fonte = None
    for cand in ("DejaVuSans-Bold.ttf", "arialbd.ttf", "C:/Windows/Fonts/arialbd.ttf", "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"):
        try: fonte = ImageFont.truetype(cand, 20); break
        except Exception: continue
    fonte = fonte or ImageFont.load_default()
    for f in range(0, max(1, len(itens)), por_folha):
        lote = itens[f:f + por_folha]; linhas = (len(lote) + colunas - 1) // colunas
        img = Image.new("RGB", (colunas * W, max(1, linhas) * (H + R)), (18, 18, 20)); dr = ImageDraw.Draw(img)
        for k, it in enumerate(lote):
            x, y = (k % colunas) * W, (k // colunas) * (H + R)
            q = it["quadros"][len(it["quadros"]) // 2] if it["quadros"] else None
            if q:
                try:
                    im = Image.open(os.path.join(saida, q)).convert("RGB"); im.thumbnail((W, H)); img.paste(im, (x + (W - im.width) // 2, y + (H - im.height) // 2))
                except Exception: pass
            rot = "%d  %s  %.1fs%s" % (f + k + 1, it["path"][-34:], it["duracao"], "  HDR" if it["hdr"] else "")
            dr.rectangle([x, y + H, x + W, y + H + R], fill=(36, 36, 40)); dr.text((x + 8, y + H + 12), rot, fill=(255, 255, 255), font=fonte)
        nome = os.path.join(saida, "folha-contato%s.jpg" % ("" if f == 0 else "-%d" % (f // por_folha + 1)))
        img.save(nome, quality=82); folhas.append(os.path.basename(nome))
    return folhas


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("takes"); ap.add_argument("--saida"); ap.add_argument("--quadros", type=int, default=3)
    a = ap.parse_args()
    if not os.path.isdir(a.takes): sys.exit("pasta de takes não existe: " + a.takes)
    inventariar(a.takes, a.saida, a.quadros)


if __name__ == "__main__":
    main()
