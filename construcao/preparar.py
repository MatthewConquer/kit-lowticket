# -*- coding: utf-8 -*-
"""Primeiro passo do fluxo construir-oferta: monta a pasta da oferta nova com tudo que veio do garimpo.

    python3 preparar.py <id do ticket de construção>

Cria em <oferta_dir>:
    00-origem/   cópia de 01-tabelas.md, 02-triagem.md, 03-modelagens.md, pagina.txt, imagens.txt do concorrente,
                 anuncios.json e anuncios/ (o texto inteiro e a imagem de cada criativo dele)
    persona.json a persona aprovada (do painel)  ·  persona.md  a mesma, legível
    docs/ src/ pagina/ Entregavel/ Bonus/ Mockups/ Depoimentos/   vazias
    ORIGEM.md    URL do concorrente, status na fonte do garimpo, os anúncios um a um (texto inteiro) e a persona escolhida
"""
import io, json, os, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor import config
from construcao import anuncios


def secao_anuncios(dest, en):
    """A seção do ORIGEM.md: do anuncios.json quando existe; do anuncios_txt antigo, achatado, quando não."""
    ads = anuncios.ler(os.path.join(dest, "00-origem"))
    if ads: return anuncios.markdown(ads)
    txt = en.get("anuncios_txt") or anuncios.SEM_ANUNCIO
    if txt.lstrip().startswith(u"#"): return txt.rstrip() + u"\n\n"     # ticket já gravado com o markdown novo
    return u"%s\n\n%s\n\n" % (anuncios.CABECALHO, txt.replace(u" ||| ", u"\n\n").strip())


def main(id_):
    with io.open(os.path.join(config.FILA_DIR, id_ + ".json"), encoding="utf-8") as f: t = json.load(f)
    en = t["entrada"]
    dest = os.path.join(config.OFERTAS_DIR, t["oferta"])
    for d in ("00-origem", "docs", "src", "pagina", "Entregavel", "Bonus", "Mockups", "Depoimentos"):
        os.makedirs(os.path.join(dest, d), exist_ok=True)
    origem = en.get("concepcao_dir", "")
    copiados = []
    for f in ("01-tabelas.md", "02-triagem.md", "03-modelagens.md", "pagina.txt", "imagens.txt", "anuncios.json", "triagem.json", "modelagens.json", "estilos_recomendados.json", "estilos_recomendados-latam.json"):
        p = os.path.join(origem, f)
        if os.path.exists(p): shutil.copy(p, os.path.join(dest, "00-origem", f)); copiados.append(f)
    for sub in ("imagens", "anuncios"):                              # anuncios/: as imagens dos criativos dele
        if os.path.isdir(os.path.join(origem, sub)) and not os.path.isdir(os.path.join(dest, "00-origem", sub)):
            shutil.copytree(os.path.join(origem, sub), os.path.join(dest, "00-origem", sub))
    m = en.get("modelagem", {})
    with io.open(os.path.join(dest, "persona.json"), "w", encoding="utf-8") as f:
        f.write(json.dumps(m, ensure_ascii=False, indent=1))
    linhas = [u"# Persona aprovada (Tier A, %s)\n" % (m.get("rank") or m.get("n"))]
    for k in ("nome", "headline", "quem_compra", "volume", "dor", "traducao_mecanismo", "bonus_natural", "ajuste_linguagem", "ponto_fraco", "vantagem"):
        if m.get(k): linhas.append(u"**%s**: %s\n" % (k, m[k] if isinstance(m[k], str) else json.dumps(m[k], ensure_ascii=False)))
    with io.open(os.path.join(dest, "persona.md"), "w", encoding="utf-8") as f:
        f.write(u"\n".join(linhas))
    with io.open(os.path.join(dest, "ORIGEM.md"), "w", encoding="utf-8") as f:
        f.write(u"# Origem\n\nConcorrente: %s\nTítulo: %s\nModo: %s\nStatus na fonte do garimpo: %s (score %s, %s dias)\n\n%s\n## Persona aprovada\n%s\n"
                % (en.get("url_concorrente"), en.get("titulo", ""), en.get("modo", "persona"), en.get("status", "?"), en.get("score", "?"), en.get("dias", "?"),
                   secao_anuncios(dest, en), m.get("headline", "")))
    print(u"pasta pronta: %s (%d arquivos de origem copiados)" % (dest, len(copiados)))
    return 0 if "01-tabelas.md" in copiados else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
