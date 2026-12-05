# -*- coding: utf-8 -*-
"""Pasta de captação: as primeiras N páginas do entregável organizadas em <oferta>/Captacao/, para o operador gravar
os takes dos criativos enquanto o resto do entregável ainda está sendo gerado. A capa entra sempre.

    python3 captacao.py <pasta da oferta> [--n 30]
"""
import io, os, re, shutil, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from construcao.gerar_pdfs import _paginas

N_PADRAO = 30


def paginas_disponiveis(pasta):
    return _paginas(os.path.join(pasta, "Entregavel", "saida"))


def estado(pasta, n=N_PADRAO):
    """{disponiveis, n, montada, na_pasta, tem_capa}"""
    cap = os.path.join(pasta, "Captacao")
    na = sorted(f for f in os.listdir(cap) if f.lower().endswith((".png", ".webp", ".jpg"))) if os.path.isdir(cap) else []
    pags = paginas_disponiveis(pasta)
    return {"disponiveis": len(pags), "n": n, "montada": bool(na), "na_pasta": len(na), "tem_capa": any(_eh_capa(p) for p in pags)}


def _eh_capa(p):
    nome = os.path.basename(p).lower()
    return "capa" in nome or "portada" in nome or nome.startswith(("001", "01-", "001-"))


def montar(pasta, n=N_PADRAO):
    """Copia as primeiras n páginas (ordem numérica) para Captacao/ com nome sequencial. A capa entra sempre, mesmo que
    esteja fora das n primeiras. Rodar de novo completa o que faltava sem duplicar. Devolve (páginas na pasta, tem capa)."""
    todas = paginas_disponiveis(pasta)
    capas = [p for p in todas if _eh_capa(p)]
    pags = todas[:n]
    for c in capas:
        if c not in pags: pags = [c] + pags[:n - 1]
    cap = os.path.join(pasta, "Captacao"); os.makedirs(cap, exist_ok=True)
    shutil.rmtree(os.path.join(cap, "mockups"), ignore_errors=True)   # versão antiga da pasta trazia mockups; não fazem parte
    for i, p in enumerate(pags, 1):
        m = re.match(r"^((?:B\d+-)?\d+)(?:-(.*))?\.(png|webp|jpe?g)$", os.path.basename(p), re.I)
        slug = (m.group(2) or "pagina") if m else "pagina"
        dest = os.path.join(cap, "%02d-%s.%s" % (i, slug[:50], p.rsplit(".", 1)[1].lower()))
        if not os.path.exists(dest) or os.path.getmtime(dest) < os.path.getmtime(p): shutil.copy(p, dest)
    io.open(os.path.join(cap, "LEIA-ME.txt"), "w", encoding="utf-8").write(
        u"PASTA DE CAPTAÇÃO\n\nAs %d primeiras páginas do entregável (na ordem do produto), com a capa sempre em primeiro, para gravar os takes dos criativos.\n"
        u"Os nomes seguem a ordem de gravação sugerida: 01, 02, 03... Mostre a página inteira em quadro, sem cortar o título.\n"
        u"Esta pasta é uma cópia: editar aqui não muda o entregável. Se o entregável ganhar páginas novas, 'Atualizar pasta' no painel completa até %d.\n" % (len(pags), n))
    return len(pags), bool(capas)


if __name__ == "__main__":
    a = sys.argv[1:]; n = N_PADRAO
    if "--n" in a: i = a.index("--n"); n = int(a[i + 1]); del a[i:i + 2]
    print(montar(a[0], n))
