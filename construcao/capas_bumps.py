# -*- coding: utf-8 -*-
"""As capas 1:1 dos order bumps que o operador escolheu.

Regra do operador (28/09/2026): a capa de order bump sai no fluxo produzir-bumps, só dos bumps marcados no painel, e
nunca mais na construção, que agora tem em docs/05-bumps.md a lista inteira de candidatos (os do concorrente mais os 3
nossos). O passo capas-bumps monta o pacote Bumps/_capas/ (uma capa por bump escolhido, SALVE COMO saida/<pasta do
bump>.png), o Codex gera as imagens junto com as páginas dos bumps, e este script leva cada uma para a pasta do bump,
pronta para o checkout:

    Bumps/_capas/saida/01-kit-de-registro.png  ->  Bumps/01-kit-de-registro/capa.jpg   (JPG, até 1080 px, menos de 1 MB)

JPG porque é o formato que todo checkout aceita na imagem do bump; a capa é opaca (fundo de cor), então nada se perde.

    python3 capas_bumps.py <oferta_dir>   otimiza e lista o que faltou; sai 0 (a entrega lista as faltas), 1 sem Bumps/
    otimizar(oferta_dir) -> {"feitas": [caminhos], "sem_capa": [pastas de bump sem capa], "sem_pasta": [capas sem bump]}
    capa(oferta_dir, pasta) -> a capa de um bump: Bumps/<pasta>/capa.*; senão a da construção antiga em
                               Mockups/otimizadas/NN-bump-N-<slug>.*, pelo nome do bump (nunca só pelo número); ou None
    pastas(oferta_dir)      -> as subpastas de bump em Bumps/ (as que começam com _ ou ., como o pacote _capas, não são bump)

As capas de rodadas antigas (Mockups/saida e Mockups/otimizadas, feitas na construção) nunca são apagadas nem movidas.
"""
import os, re, sys

PACOTE = os.path.join("Bumps", "_capas")
NOME = "capa.jpg"
LADO = 1080                      # o maior lado da capa otimizada
LIMITE = 1000 * 1000             # "menos de 1 MB", com folga para qualquer contagem de MB
EXTS = (".png", ".jpg", ".jpeg", ".webp")
# a capa feita na construção antiga: '09-bump-1-kit-de-registro.webp' (09 era o slot depois do completo, 1 o número do bump)
_RX_LEGADO = re.compile(r"^\d+-bump-\d+-(.+)\.(?:webp|jpe?g|png)$", re.I)


def pastas(oferta_dir):
    """As subpastas de bump em Bumps/, na ordem do nome (NN-<slug>). _capas e qualquer pasta com _ ou . ficam de fora."""
    d = os.path.join(oferta_dir, "Bumps")
    if not os.path.isdir(d): return []
    return sorted(n for n in os.listdir(d) if not n.startswith(("_", ".")) and os.path.isdir(os.path.join(d, n)))


def _slug(pasta):
    """'01-kit-de-registro' -> 'kit-de-registro' (o número é a posição no 05-bumps.md, que muda quando ele é refeito)."""
    return re.sub(r"^\d+[-_ ]*", "", pasta)


def produzida(oferta_dir, pasta):
    """Só a capa que o produzir-bumps já fez para o bump: Bumps/<pasta>/capa.*; refeito o 05-bumps.md e mudado o
    número, vale a pasta de MESMO nome (única). Nunca a da construção antiga nem a de candidato; sem ela, None."""
    def em(p):
        for ext in (".jpg", ".jpeg", ".webp", ".png"):
            c = os.path.join(oferta_dir, "Bumps", p, "capa" + ext)
            if os.path.isfile(c): return c
        return None
    if not pasta: return None
    achada = em(pasta)
    if achada: return achada
    mesmas = [p for p in pastas(oferta_dir) if p != pasta and _slug(p).lower() == _slug(pasta).lower()]
    return em(mesmas[0]) if len(mesmas) == 1 else None


def capa(oferta_dir, pasta):
    """A capa do bump da pasta Bumps/<pasta>: a do produzir-bumps; senão a que a construção antiga fez para o bump de
    MESMO NOME. Só o número não basta: refeito o 05-bumps.md, o bump 1 de hoje não é o bump 1 da capa antiga."""
    b = os.path.join(oferta_dir, "Bumps", pasta)
    for ext in (".jpg", ".jpeg", ".webp", ".png"):
        p = os.path.join(b, "capa" + ext)
        if os.path.isfile(p): return p
    slug = _slug(pasta)
    od = os.path.join(oferta_dir, "Mockups", "otimizadas")
    if slug and os.path.isdir(od):
        for f in sorted(os.listdir(od)):
            m = _RX_LEGADO.match(f)
            if m and m.group(1).lower() == slug.lower(): return os.path.join(od, f)
    return None


def _geradas(oferta_dir):
    """{nome sem extensão: caminho} das capas que o Codex gerou em Bumps/_capas/saida/ (as com _ são reprovadas)."""
    saida = os.path.join(oferta_dir, PACOTE, "saida")
    out = {}
    if not os.path.isdir(saida): return out
    for f in sorted(os.listdir(saida)):
        base, ext = os.path.splitext(f)
        if ext.lower() in EXTS and not f.startswith(("_", ".")) and os.path.isfile(os.path.join(saida, f)):
            out.setdefault(base, os.path.join(saida, f))
    return out


def _jpg(origem, destino):
    """A capa em JPG, no máximo LADO px no maior lado e abaixo de LIMITE bytes; transparência vira fundo branco."""
    from PIL import Image
    with Image.open(origem) as aberta:
        aberta.load(); im = aberta.copy()
    if im.mode in ("RGBA", "LA", "P"):
        rgba = im.convert("RGBA")
        fundo = Image.new("RGB", rgba.size, (255, 255, 255)); fundo.paste(rgba, mask=rgba.split()[-1]); im = fundo
    else:
        im = im.convert("RGB")
    if max(im.size) > LADO: im.thumbnail((LADO, LADO), Image.LANCZOS)
    tmp = destino + ".tmp"
    while True:
        for q in (90, 85, 80, 70, 60, 50):
            im.save(tmp, "JPEG", quality=q, optimize=True, progressive=True)
            if os.path.getsize(tmp) < LIMITE: break
        if os.path.getsize(tmp) < LIMITE or max(im.size) <= 256: break
        im = im.resize((max(1, int(im.size[0] * 0.8)), max(1, int(im.size[1] * 0.8))), Image.LANCZOS)
    os.replace(tmp, destino)


def otimizar(oferta_dir):
    """Leva cada capa gerada para Bumps/<pasta>/capa.jpg. A capa casa com o bump pelo nome da pasta (o SALVE COMO que o
    passo capas-bumps pede); se o agente usou outro nome, vale a única capa cujo nome termina no slug do bump
    ('09-bump-1-kit-de-registro.png' serve para Bumps/01-kit-de-registro). Refazer não reprocessa capa já em dia."""
    geradas = _geradas(oferta_dir)
    bumps = pastas(oferta_dir)
    usadas, feitas = set(), []
    for b in bumps:
        origem = geradas.get(b)
        if origem is None:
            slug = _slug(b).lower()
            cands = [k for k in geradas if k not in bumps and geradas[k] not in usadas and slug and k.lower().endswith(slug)]
            origem = geradas[cands[0]] if len(cands) == 1 else None
        if origem is None: continue
        usadas.add(origem)
        destino = os.path.join(oferta_dir, "Bumps", b, NOME)
        if not (os.path.exists(destino) and os.path.getmtime(destino) >= os.path.getmtime(origem)):
            _jpg(origem, destino)
        feitas.append(destino)
    sem_capa = [b for b in bumps if not os.path.exists(os.path.join(oferta_dir, "Bumps", b, NOME))]
    sem_pasta = sorted(os.path.basename(p) for p in geradas.values() if p not in usadas)
    return {"feitas": feitas, "sem_capa": sem_capa, "sem_pasta": sem_pasta}


def principal(args):
    if len(args) != 1:
        print(u"uso: python3 capas_bumps.py <oferta_dir>")
        return 2
    od = args[0]
    if not os.path.isdir(os.path.join(od, "Bumps")):
        print(u"sem a pasta Bumps/ em %s: o material dos bumps ainda não foi produzido" % od)
        return 1
    r = otimizar(od)
    for p in r["feitas"]:
        print(u"capa: %s (%d KB)" % (os.path.relpath(p, od), os.path.getsize(p) // 1024))
    for b in r["sem_capa"]:
        print(u"bump sem capa: Bumps/%s (nenhuma imagem em %s/saida/ com esse nome)" % (b, PACOTE))
    for f in r["sem_pasta"]:
        print(u"capa sem pasta de bump: %s/saida/%s" % (PACOTE, f))
    if not r["feitas"] and not r["sem_capa"]: print(u"nenhum bump em Bumps/")
    return 0


if __name__ == "__main__":
    sys.exit(principal(sys.argv[1:]))
