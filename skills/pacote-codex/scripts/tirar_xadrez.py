# -*- coding: utf-8 -*-
"""Remove o "xadrez de transparencia" que o modelo de imagem desenhou como pixel opaco.

Detecta o xadrez pela PERIODICIDADE, nao so pela cor: um pixel e xadrez quando e cinza sem saturacao
num dos dois niveis do padrao (~128 e ~195) E a vizinhanca (janela de 24 px) tem os dois niveis em
proporcao parecida. Ilustracoes cinza (corpo humano, rosto) sao gradientes suaves e nao passam.
Depois, inundacao a partir das bordas por pixels xadrez ou ja transparentes; os alcancados viram alfa 0.
Uso: python tirar_xadrez.py <entrada.png> <saida.png>"""
import sys
import numpy as np
from PIL import Image
from collections import deque

def box(mask, k):
    """Media local numa janela k x k (soma acumulada)."""
    m = mask.astype(np.float32)
    p = np.pad(m, ((k, k), (k, k)))
    c = p.cumsum(0).cumsum(1)
    h, w = m.shape
    r = k // 2
    s = (c[k + r + 1:k + r + 1 + h, k + r + 1:k + r + 1 + w] - c[k - r:k - r + h, k + r + 1:k + r + 1 + w]
         - c[k + r + 1:k + r + 1 + h, k - r:k - r + w] + c[k - r:k - r + h, k - r:k - r + w])
    return s / float((2 * r + 1) ** 2)

def limpar(src, dst, n1=128, n2=195, tol=16, sat=22, janela=24, minimo=0.28, alcance=14):
    im = Image.open(src).convert("RGBA"); a = np.array(im).astype(np.int16)
    r, g, b, al = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    L = (r + g + b) // 3
    S = np.maximum(np.maximum(abs(r - g), abs(g - b)), abs(r - b))
    cinza = S <= sat
    m1 = cinza & (abs(L - n1) <= tol); m2 = cinza & (abs(L - n2) <= tol)
    f1, f2 = box(m1, janela), box(m2, janela)
    xadrez = (m1 | m2) & (f1 >= minimo) & (f2 >= minimo)
    passavel = xadrez | (al <= 12)
    h, w = passavel.shape
    visto = np.zeros((h, w), dtype=bool); q = deque()
    for x in range(w):
        for y in (0, h - 1):
            if passavel[y, x] and not visto[y, x]: visto[y, x] = True; q.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if passavel[y, x] and not visto[y, x]: visto[y, x] = True; q.append((y, x))
    while q:
        y, x = q.popleft()
        for ny, nx in ((y-1, x), (y+1, x), (y, x-1), (y, x+1)):
            if 0 <= ny < h and 0 <= nx < w and not visto[ny, nx] and passavel[ny, nx]:
                visto[ny, nx] = True; q.append((ny, nx))
    # 2a passagem: a partir do que foi removido, avanca por cinza de qualquer nivel (xadrez escurecido
    # pela sombra dos objetos); para em branco (papel), em cor e em escuro
    # limitada a ALCANCE px de distancia do xadrez ja removido, para nao entrar em ilustracao cinza
    solto = cinza & (L >= 88) & (L <= 228) & ~visto
    dist = np.full((h, w), -1, dtype=np.int16); dist[visto] = 0
    q = deque(zip(*np.nonzero(visto)))
    while q:
        y, x = q.popleft()
        if dist[y, x] >= alcance: continue
        for ny, nx in ((y-1, x), (y+1, x), (y, x-1), (y, x+1)):
            if 0 <= ny < h and 0 <= nx < w and not visto[ny, nx] and solto[ny, nx]:
                visto[ny, nx] = True; dist[ny, nx] = dist[y, x] + 1; q.append((ny, nx))
    # 3a passagem: bolsoes de xadrez FECHADOS entre objetos (a inundacao nao chega). Componente conexo de
    # pixels-xadrez nao visitados, com tamanho minimo e alta densidade de transicoes (periodicidade real):
    # gradiente de ilustracao nao tem transicoes bruscas a cada poucos pixels.
    trans = np.zeros((h, w), dtype=bool)
    trans[:, :-1] |= abs(L[:, 1:] - L[:, :-1]) > 30
    trans[:-1, :] |= abs(L[1:, :] - L[:-1, :]) > 30
    resto = xadrez & ~visto
    rotulo = np.zeros((h, w), dtype=bool)
    for sy, sx in zip(*np.nonzero(resto)):
        if rotulo[sy, sx]: continue
        comp = [(sy, sx)]; rotulo[sy, sx] = True; q = deque(comp)
        while q:
            y, x = q.popleft()
            for ny, nx in ((y-1, x), (y+1, x), (y, x-1), (y, x+1)):
                if 0 <= ny < h and 0 <= nx < w and resto[ny, nx] and not rotulo[ny, nx]:
                    rotulo[ny, nx] = True; comp.append((ny, nx)); q.append((ny, nx))
        if len(comp) >= 200:
            ys = np.array([c[0] for c in comp]); xs = np.array([c[1] for c in comp])
            if trans[ys, xs].mean() >= 0.10:
                visto[ys, xs] = True
                # e o cinza solto colado nesse bolsao (mesmo alcance da 2a passagem)
                q = deque(zip(ys.tolist(), xs.tolist())); dist2 = {}
                while q:
                    y, x = q.popleft(); d0 = dist2.get((y, x), 0)
                    if d0 >= alcance: continue
                    for ny, nx in ((y-1, x), (y+1, x), (y, x-1), (y, x+1)):
                        if 0 <= ny < h and 0 <= nx < w and not visto[ny, nx] and solto[ny, nx]:
                            visto[ny, nx] = True; dist2[(ny, nx)] = d0 + 1; q.append((ny, nx))
    # dilata 1 px para comer a franja antisserrilhada do xadrez
    d = visto.copy()
    d[1:, :] |= visto[:-1, :]; d[:-1, :] |= visto[1:, :]; d[:, 1:] |= visto[:, :-1]; d[:, :-1] |= visto[:, 1:]
    franja = d & ~visto & cinza & (L >= 100) & (L <= 225)
    out = np.array(im); out[..., 3][visto | franja] = 0
    Image.fromarray(out).save(dst)
    print("%s: %.1f%% removido" % (dst, 100.0 * (visto | franja).sum() / visto.size))

if __name__ == "__main__":
    limpar(sys.argv[1], sys.argv[2])
