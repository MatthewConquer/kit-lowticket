# -*- coding: utf-8 -*-
"""Remove o fundo magenta de uma pasta de mockups gerados.

Uso:
    python tirar_magenta.py <pasta com os .png de saida>

Quando o modelo desenha um xadrez cinza no lugar de alfa de verdade, pedir
fundo magenta chapado e recortar depois e o caminho certo: #FF00FF nao aparece
em nenhum elemento do desenho, entao o recorte e por distancia de cor, exato e
sem heuristica.

A borda anti-serrilhada entre o objeto e o magenta ganha alfa proporcional a
"quanto de magenta" o pixel ainda tem, e o resquicio de cor magenta que
sobraria nesses pixels e descontado — senao fica uma franja rosa em volta.
"""
import io, os, glob, sys
from PIL import Image

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

if len(sys.argv) < 2:
    sys.exit(__doc__.strip())
D = sys.argv[1]
FOLGA = 12


def tira_magenta(im):
    im = im.convert("RGB")
    w, h = im.size
    px = im.load()
    alfa = bytearray(w * h)
    dados = bytearray(w * h * 3)
    for y in range(h):
        b = y * w
        for x in range(w):
            r, g, bl = px[x, y]
            # magenta = R e B altos, G baixo. "quanto de magenta" = quao baixo o verde
            # esta em relacao ao menor dos outros dois canais.
            mn = r if r < bl else bl
            verde = g
            if mn > 120 and verde < mn:
                m = (mn - verde) / float(mn)      # 1 = magenta puro, 0 = sem magenta
            else:
                m = 0.0
            i = b + x
            if m >= 0.92:
                alfa[i] = 0
            elif m <= 0.06:
                alfa[i] = 255
                dados[i*3:i*3+3] = bytes((r, g, bl))
            else:
                a = int(round(255 * (1 - m)))
                alfa[i] = a
                # tira a contaminacao magenta do pixel de borda
                nr = int(round(r - (r - verde) * m))
                nb = int(round(bl - (bl - verde) * m))
                dados[i*3:i*3+3] = bytes((max(0, nr), g, max(0, nb)))
            if alfa[i] == 255 and m > 0.06:
                dados[i*3:i*3+3] = bytes((r, g, bl))
    out = Image.frombytes("RGB", (w, h), bytes(dados)).convert("RGBA")
    out.putalpha(Image.frombytes("L", (w, h), bytes(alfa)))
    return out


tot_a = tot_d = 0
for f in sorted(glob.glob(os.path.join(D, "*.png"))):
    if f.endswith("-alfa.png"):
        continue
    im = Image.open(f)
    rec = tira_magenta(im)
    bb = rec.getbbox()
    W, H = rec.size
    rec = rec.crop((max(0, bb[0]-FOLGA), max(0, bb[1]-FOLGA),
                    min(W, bb[2]+FOLGA), min(H, bb[3]+FOLGA)))
    d = f[:-4] + "-alfa.png"
    rec.save(d, "PNG", optimize=True)
    a = list(rec.getchannel("A").get_flattened_data())
    tr = sum(1 for v in a if v == 0) * 100.0 / len(a)
    meio = sum(1 for v in a if 0 < v < 255) * 100.0 / len(a)
    tot_a += os.path.getsize(f); tot_d += os.path.getsize(d)
    print("%-42s %dx%-4d  %2.0f%% transp, %.1f%% borda  %5.0f KB"
          % (os.path.basename(d), rec.size[0], rec.size[1], tr, meio,
             os.path.getsize(d)/1024))
print("\n%.1f MB -> %.1f MB" % (tot_a/1024/1024, tot_d/1024/1024))
