# -*- coding: utf-8 -*-
"""Junta as páginas geradas em PDF: o entregável principal e cada bônus (e bumps, quando tiverem páginas).

    python3 gerar_pdfs.py <pasta da construção>          gera/atualiza os PDFs (pula os que já estão em dia)
Sai 1 e diz quais, se alguma pasta tem imagem em saida/ e nenhuma página reconhecida (mudas).
    gerar(pasta) -> [caminhos dos PDFs]

Entregavel/saida/NNN-*.png (ordem numérica) -> Entregavel/<titulo>.pdf; Bonus/<n>/saida/*.png -> Bonus/<n>/<n>.pdf.
Página numerada direto (001-x.png), de bônus (B1-01-x.png) ou de order bump (OB1-01-x.png): as três valem.
Pasta com _ em Bonus/ e Bumps/ não vira PDF (Bumps/_capas é o pacote das capas dos bumps, construcao/capas_bumps.py).
As cópias do carrossel (a-*, b-*), pranchas e arquivos com _ ficam de fora. Só refaz quando alguma página é mais nova que o PDF.
"""
import io, os, re, sys

# O?B: B1-01 e pagina de BONUS, OB1-01 e pagina de ORDER BUMP (o build.py de cada oferta usa OBN-PP-slug).
RX_PAGINA = re.compile(r"^(\d{2,3}|O?B\d+-\d{2,3})(-.*)?\.(png|webp|jpe?g)$", re.I)


def _slug(s):
    return re.sub(r"[^a-z0-9]+", "-", (s or "").lower().encode("ascii", "ignore").decode()).strip("-")[:60] or "entregavel"


def _paginas(pasta_saida):
    """Páginas numeradas em saida/ e em subpastas (saida/libro/012.png também vale); pastas _ (reprovadas) ficam de fora.
    Se o mesmo número aparecer em duas pastas, vale o arquivo mais novo."""
    if not os.path.isdir(pasta_saida): return []
    por_num = {}
    for raiz, ds, fs in os.walk(pasta_saida):
        ds[:] = [d for d in ds if not d.startswith("_")]
        for f in fs:
            if not RX_PAGINA.match(f) or f.startswith("_"): continue
            m = re.match(r"^((?:O?B\d+-)?\d+)", f); k = m.group(1) if m else f; p = os.path.join(raiz, f)
            if k not in por_num or os.path.getmtime(p) > os.path.getmtime(por_num[k]): por_num[k] = p
    def chave(k):
        m = re.match(r"^(?:O?B\d+-)?(\d+)", k); return (int(m.group(1)) if m else 9999, k)
    return [por_num[k] for k in sorted(por_num, key=chave)]


def _montar(paginas, destino):
    from PIL import Image
    if not paginas: return False
    if os.path.exists(destino) and os.path.getmtime(destino) >= max(os.path.getmtime(p) for p in paginas): return True
    imgs = []
    for p in paginas:
        im = Image.open(p); im.load()
        if im.mode in ("RGBA", "LA", "P"):
            fundo = Image.new("RGB", im.size, (255, 255, 255)); fundo.paste(im.convert("RGBA"), mask=im.convert("RGBA").split()[-1]); im = fundo
        else: im = im.convert("RGB")
        imgs.append(im)
    imgs[0].save(destino, "PDF", save_all=True, append_images=imgs[1:], resolution=150.0, quality=88)
    return True


def _titulo(pasta):
    p = os.path.join(pasta, "docs", "02-oferta.md")
    if os.path.exists(p):
        with io.open(p, encoding="utf-8", errors="replace") as f: md = f.read()
        m = re.search(r"(?i)nome principal recomendado\*{0,2}\s*\n+\s*([^\n]+)", md) or re.search(r"(?i)nome do produto principal\*{0,2}\s*:?\s*\n+\s*([^\n]+)", md)
        if m: return re.sub(r"[*_`#]", "", m.group(1)).split("(")[0].strip()[:70]
    return os.path.basename(pasta.rstrip("/\\"))


def gerar(pasta):
    feitos = []
    ent = _paginas(os.path.join(pasta, "Entregavel", "saida"))
    if ent:
        dest = os.path.join(pasta, "Entregavel", _slug(_titulo(pasta)) + ".pdf")
        if _montar(ent, dest): feitos.append(dest)
    for grupo in ("Bonus", "Bumps"):
        raiz = os.path.join(pasta, grupo)
        if not os.path.isdir(raiz): continue
        for d in sorted(os.listdir(raiz)):
            if d.startswith("_"): continue          # Bumps/_capas: as capas dos bumps, que não são páginas de nenhum PDF
            pags = _paginas(os.path.join(raiz, d, "saida"))
            if not pags: continue
            dest = os.path.join(raiz, d, _slug(d) + ".pdf")
            if _montar(pags, dest): feitos.append(dest)
    return feitos


EXT_IMG = (".png", ".webp", ".jpg", ".jpeg")


def mudas(pasta):
    """As pastas que tem imagem em saida/ e nenhuma pagina reconhecida: [(caminho relativo, n de imagens)], na ordem
    em que gerar() visita (Entregavel, Bonus, Bumps).

    Imagem gerada que nao vira pagina e sempre defeito: ou o nome saiu fora da convencao, ou a convencao mudou e o
    leitor nao sabe. Sem esta funcao a perda e silenciosa, porque gerar() so devolve o que conseguiu montar: em
    24/10/2026 quatro ofertas acumularam dez order bumps com 166 imagens e nenhum PDF, com o passo dizendo ok em zero
    segundo, porque as paginas vinham OB1-01-x.png e o RX_PAGINA so conhecia o B1-01-x.png dos bonus.

    As mesmas regras de caminhada do _paginas: pasta com _ (saida/_reprovadas, o que a conferencia recusou) e arquivo
    com _ ficam de fora, senao uma pasta onde tudo foi reprovado viraria alarme falso. Bumps/_capas tambem fica de
    fora, porque o pacote das capas nunca vira PDF, de proposito."""
    out = []

    def olhar(rel, saida):
        if not os.path.isdir(saida): return
        n = 0
        for raiz, ds, fs in os.walk(saida):
            ds[:] = [d for d in ds if not d.startswith("_")]
            n += len([f for f in fs if f.lower().endswith(EXT_IMG) and not f.startswith("_")])
        if n and not _paginas(saida): out.append((rel, n))

    olhar("Entregavel", os.path.join(pasta, "Entregavel", "saida"))
    for grupo in ("Bonus", "Bumps"):
        raiz = os.path.join(pasta, grupo)
        if not os.path.isdir(raiz): continue
        for d in sorted(os.listdir(raiz)):
            if d.startswith("_") or not os.path.isdir(os.path.join(raiz, d)): continue
            olhar(os.path.join(grupo, d), os.path.join(raiz, d, "saida"))
    return out


if __name__ == "__main__":
    for f in gerar(sys.argv[1]): print(f)
    _mudas = mudas(sys.argv[1])
    if _mudas:
        print(u"")
        print(u"NENHUM PDF saiu destas pastas, que tem imagem em saida/ e nenhuma pagina reconhecida:")
        for _rel, _n in _mudas: print(u"   %s: %d imagem(ns), 0 pagina" % (_rel, _n))
        print(u"Pagina e 001-x.png (direto), B1-01-x.png (bonus) ou OB1-01-x.png (order bump), em .png, .webp ou .jpg.")
        print(u"Corrija o nome em saida/, ou o script que gerou os nomes, e rode de novo.")
        sys.exit(1)
