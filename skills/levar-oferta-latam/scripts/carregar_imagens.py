# -*- coding: utf-8 -*-
"""Carrega as imagens ES geradas (Mockups ES/saida/**) na pagina ES, com o NOME que a pagina usa.

    python carregar_imagens.py "<Oferta>"

Para cada imagem do MANIFESTO com tipo principal/bonus/completo/bump/carrossel: procura em
<mockups_es>/saida/ um .png cujo nome (sem extensao) seja igual ao da imagem da pagina; converte para o
formato da pagina (.webp/.png/.jpg, preservando alfa), redimensiona para a largura do PT se a proporcao
for igual, e grava em <pagina-es>/<src> e em <pagina-es>/imagens-es/<nome> (a copia que sobrevive ao
aplicar.py da traduzir-oferta-latam). Imprime o que faltou.
"""
import io, json, os, sys
from PIL import Image
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
_DL = os.environ.get("OFERTAS_DIR", os.path.join(os.path.expanduser("~"), "Downloads"))  # raiz das pastas de oferta (no servidor: OFERTAS_DIR)
DL = _DL

def ajustar(im, alvo, modo, cor=None):
    r = im.width / im.height
    if modo == "preencher":
        if cor is None:
            cor = im.convert("RGBA").getpixel((3, 3))
        if r < alvo:
            W = int(round(im.height * alvo)); fundo = Image.new("RGBA", (W, im.height), cor); fundo.paste(im.convert("RGBA"), ((W - im.width) // 2, 0))
        else:
            H = int(round(im.width / alvo)); fundo = Image.new("RGBA", (im.width, H), cor); fundo.paste(im.convert("RGBA"), (0, (H - im.height) // 2))
        return fundo
    if r > alvo:
        W = int(round(im.height * alvo)); x = (im.width - W) // 2; return im.crop((x, 0, x + W, im.height))
    H = int(round(im.width / alvo)); y = (im.height - H) // 2; return im.crop((0, y, im.width, y + H))


oferta = sys.argv[1]
base = os.path.join(DL, "LATAM - " + oferta)
man = json.load(io.open(os.path.join(base, "MANIFESTO.json"), encoding="utf-8"))
saida = os.path.join(man["mockups_es"], "saida")
gerados = {}
for raiz, dirs, fs in os.walk(saida):
    dirs[:] = [d for d in dirs if not d.startswith("_")]   # _reprovadas etc. nao entram
    for f in fs:
        if f.endswith(".png") and not f.startswith("_"):
            gerados[os.path.splitext(f)[0]] = os.path.join(raiz, f)

ok, faltam = [], []
for i in man["imagens"]:
    if i["tipo"] not in ("principal", "bonus", "completo", "bump", "carrossel"):
        continue
    stem, ext = os.path.splitext(i["nome"])
    src = gerados.get(stem)
    if not src:
        faltam.append(i["nome"]); continue
    im = Image.open(src)
    pt = os.path.join(man["pagina_pt"], i["src"])
    if os.path.exists(pt):
        w, h = Image.open(pt).size
        if abs(im.width / im.height - w / h) >= 0.02:
            # proporcao diferente da PT (o Codex so gera 1:1, 2:3 e 3:2): "cortar" (padrao) recorta o centro na
            # proporcao PT; "preencher" acrescenta margem na cor do canto (paginas de entregavel, para nao cortar texto)
            im = ajustar(im, w / h, i.get("ajuste", "cortar"), i.get("cor_fundo"))
        if im.width != w:
            im = im.resize((w, h), Image.LANCZOS)
    dest = os.path.join(man["pagina_es"], i["src"])
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    fmt = {".webp": "WEBP", ".png": "PNG", ".jpg": "JPEG", ".jpeg": "JPEG"}[ext.lower()]
    if fmt == "JPEG":
        im = im.convert("RGB")
    elif "A" in im.getbands():
        im = im.convert("RGBA")
    kw = {"quality": 85, "method": 6} if fmt == "WEBP" else ({"quality": 88, "optimize": True} if fmt == "JPEG" else {"optimize": True})
    im.save(dest, fmt, **kw)
    copia = os.path.join(man["pagina_es"], "imagens-es"); os.makedirs(copia, exist_ok=True)
    im.save(os.path.join(copia, i["nome"]), fmt, **kw)
    i["status"] = "carregada"
    ok.append(u"%s <- %s (%dx%d, %d KB)" % (i["src"], os.path.relpath(src, saida), im.width, im.height, os.path.getsize(dest) // 1024))
io.open(os.path.join(base, "MANIFESTO.json"), "w", encoding="utf-8").write(json.dumps(man, ensure_ascii=False, indent=1))
for l in ok: print(u"  ok  " + l)
for f in faltam: print(u"  FALTA em saida/: " + f)
print(u"%d carregadas, %d faltando" % (len(ok), len(faltam)))
