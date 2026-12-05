# -*- coding: utf-8 -*-
"""Primeiro passo do fluxo levar-idioma: monta a pasta da oferta traduzida a partir da oferta pronta.

    python3 traduzir.py <id do ticket de tradução>

Lê fila/<id>.json (entrada.origem_dir, entrada.idioma, entrada.origem_idioma) e copia para <oferta_dir>:
    docs/ src/ 00-origem/ pagina/ persona.json persona.md ORIGEM.md   inteiros, fora docs/05-bumps-conferencia.txt e
                                      docs/05-bumps-rodada-anterior.md (os bumps da origem: o passo bumps desta
                                      oferta leria a conferência dela como se fosse a da tentativa anterior)
    Entregavel/ Bonus/<b>/ Mockups/   sem saida/ e sem anexos/ (as imagens saem no novo idioma), e Mockups/ sem
                                      otimizadas/ (as capas de order bump da origem, no idioma dela: a capa de bump
                                      desta oferta sai no produzir-bumps dela, só dos bumps que o operador marcar)
Cria:
    Depoimentos/  vazia: depoimento não se traduz, é regerado no país âncora do idioma novo
    IDIOMA.md     origem, idioma de destino, país, moeda e o que ainda está no idioma antigo
    ORIGEM.md     ganha a linha "Traduzida de: <slug de origem> (<idioma de origem>)"

Idempotente: arquivo que já existe no destino não é sobrescrito e nada é apagado, então rodar de novo
depois que a tradução já começou não desfaz trabalho nem duplica linha no ORIGEM.md.
"""
import io, json, os, shutil, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor import config
from construcao import idiomas as I

PASTAS_INTEIRAS = ("docs", "src", "00-origem", "pagina")
ARQUIVOS_RAIZ = ("persona.json", "persona.md", "ORIGEM.md")
PASTAS_DE_PACOTE = ("Entregavel", "Mockups")     # e cada Bonus/<b>
NAO_COPIA = ("saida", "anexos", "otimizadas")    # imagem gerada e anexo de pacote saem de novo no idioma novo; as capas
                                                 # de bump otimizadas da origem não vêm (a capa de bump é do produzir-bumps)
# a conferência e a rodada antiga dos bumps são da origem: o passo bumps do levar-idioma refaz o 05-bumps.md, e a
# conferência copiada seria lida como a da tentativa anterior dele (o prompt manda corrigir o que ela lista)
NAO_COPIA_DOCS = ("05-bumps-conferencia.txt", "05-bumps-rodada-anterior.md")


def _gravar(caminho, texto):
    """Escrita atômica: tmp ao lado e os.replace, para nunca deixar arquivo pela metade."""
    tmp = caminho + ".tmp"
    with io.open(tmp, "w", encoding="utf-8") as f: f.write(texto)
    os.replace(tmp, caminho)


def _copiar_arquivo(orig, dest):
    """Copia só o que ainda não existe no destino: rodar de novo não apaga o que já foi traduzido."""
    if os.path.exists(dest): return 0
    os.makedirs(os.path.dirname(dest), exist_ok=True)
    shutil.copy2(orig, dest)
    return 1


def _copiar_pasta(orig, dest, pular=(), pular_arq=()):
    """Copia a árvore inteira, pulando as subpastas de nome em `pular` (em qualquer profundidade) e os arquivos de
    nome em `pular_arq` que estão na raiz dela."""
    if not os.path.isdir(orig): return 0
    n = 0
    for raiz, dirs, arqs in os.walk(orig):
        dirs[:] = sorted(d for d in dirs if d not in pular)
        rel = os.path.relpath(raiz, orig)
        alvo = dest if rel == "." else os.path.join(dest, rel)
        os.makedirs(alvo, exist_ok=True)
        for a in sorted(arqs):
            if rel == "." and a in pular_arq: continue
            n += _copiar_arquivo(os.path.join(raiz, a), os.path.join(alvo, a))
    return n


def _copiar_bonus(orig, dest):
    """Cada Bonus/<b>/ vem sem saida/ e sem anexos/; devolve a lista dos bônus copiados."""
    if not os.path.isdir(orig): return [], 0
    nomes, n = [], 0
    os.makedirs(dest, exist_ok=True)
    for b in sorted(os.listdir(orig)):
        p = os.path.join(orig, b)
        if os.path.isdir(p): nomes.append(b); n += _copiar_pasta(p, os.path.join(dest, b), pular=NAO_COPIA)
        else: n += _copiar_arquivo(p, os.path.join(dest, b))
    return nomes, n


def _texto_idioma(slug, origem, o, d, bonus):
    """IDIOMA.md: de onde veio, para onde vai e o que ainda está no idioma antigo. Separa o que o levar-idioma traduz
    do que espera o operador liberar: lida como lista de pendências, a versão que punha src/ e Bonus/ inteiros
    como "precisa ser traduzido" levou o pacote-depoimentos a traduzir os bônus e as 124 páginas (trad-en-02)."""
    return u"""# Idioma desta oferta

Traduzida de: %s (%s)
Pasta de origem: %s
Idioma de destino: %s (%s), locale %s, tag %s
País âncora: %s · Mercado: %s
Moeda: %s (%s), decimal por %s
Ticket padrão do idioma: básico %s, completo %s
Skill do idioma: %s (página: %s; entregável: %s; rótulos: %s)

## O que ainda está em %s e sai no idioma novo neste fluxo (levar-idioma), cada peça no passo dela
- pagina/index.html e o resto de pagina/: a fase da página, com lista de risco 0.
- src/entregavel/ e Entregavel/prompts/: só as 30 páginas da primeira fase (lista 'Primeira fase' de
  docs/08-entregavel.md); a fonte é que se traduz e os prompts se regeram.
- src/mockups/ e Mockups/: texto desenhado das capas dos bônus, do principal e do completo; a fonte
  é que se traduz e os prompts se regeram. Peça de order bump que veio da origem sai da fonte e do build.
- A lista de order bumps candidatos em docs/05-bumps.md (os do concorrente e os 3 nossos), reescrita no
  passo bumps no idioma novo, com os preços na moeda e no ticket desta oferta.

## O que continua em %s até o operador liberar pelo painel (não é deste fluxo, nenhum passo dele traduz)
- As demais páginas do entregável principal, em src/entregavel/: fluxo completar-entregavel-idioma.
- O miolo dos bônus, src/bonus/ e Bonus/: fluxo produzir-bonus-idioma.
- O material e a capa de cada order bump, só dos que o operador marcar nesta oferta: fluxo produzir-bumps.
- Bônus copiados: %s

## O que fica em %s de propósito
- docs/ e ENTREGA.md: documentos internos (fora o docs/05-bumps.md, que o passo bumps reescreve).
- 00-origem/ e ORIGEM.md: registro do concorrente, ficam como estão.

## O que não veio de propósito
- saida/ de Entregavel, Bonus e Mockups: as imagens são geradas de novo no idioma novo.
- anexos/ dos pacotes: o build monta de novo, com as referências do idioma novo.
- Mockups/otimizadas/: as capas de order bump da origem, no idioma dela. A capa de bump desta oferta sai no
  produzir-bumps, só dos bumps que o operador marcar.
- docs/05-bumps-conferencia.txt e docs/05-bumps-rodada-anterior.md: a conferência e a rodada antiga dos bumps da
  origem. Os desta oferta saem no passo bumps.
- Depoimentos/: vazia. Depoimento não se traduz, é regerado em %s com gente do país.

## Nenhum número muda
Preço, dose, prazo e quantidade são os mesmos da origem. Só o separador decimal segue o país
(decimal por %s). Número diferente do da origem é erro, não tradução. A exceção é o preço dos order
bumps, que segue a moeda e o ticket desta oferta (passo bumps).
""" % (slug, o["idioma_nome"], origem, d["idioma_nome"], d["idioma_nativo"], d["locale"], d["tag"],
       d["pais"], d["mercado"], d["moeda"], d["simbolo"], d["decimal"], d["preco_basico"], d["preco_completo"],
       d["skill"], d["skill_pagina"], d["skill_entregavel"], d["rotulos"], o["idioma_nome"], o["idioma_nome"],
       u", ".join(bonus) if bonus else u"(nenhum)", o["idioma_nome"], d["pais"], d["decimal"])


def preparar(id_):
    """Monta a pasta da oferta traduzida. Devolve 0 quando a página da origem chegou, 1 quando não."""
    with io.open(os.path.join(config.FILA_DIR, id_ + ".json"), encoding="utf-8") as f: t = json.load(f)
    en = t.get("entrada") or {}
    origem = en.get("origem_dir") or ""
    dest = os.path.join(config.OFERTAS_DIR, t["oferta"])
    if not origem or not os.path.isdir(origem):
        print(u"origem não encontrada: %s" % (origem or u"(entrada sem origem_dir)"))
        return 1
    d = I.dados(I.de_entrada(en))
    o = I.dados(en.get("origem_idioma") or "pt")
    slug = os.path.basename(os.path.normpath(origem))

    n = 0
    for f in ARQUIVOS_RAIZ:
        p = os.path.join(origem, f)
        if os.path.exists(p): n += _copiar_arquivo(p, os.path.join(dest, f))
    for p in PASTAS_INTEIRAS:
        n += _copiar_pasta(os.path.join(origem, p), os.path.join(dest, p), pular_arq=NAO_COPIA_DOCS if p == "docs" else ())
    for p in PASTAS_DE_PACOTE: n += _copiar_pasta(os.path.join(origem, p), os.path.join(dest, p), pular=NAO_COPIA)
    bonus, nb = _copiar_bonus(os.path.join(origem, "Bonus"), os.path.join(dest, "Bonus"))
    n += nb
    os.makedirs(os.path.join(dest, "Depoimentos"), exist_ok=True)

    _gravar(os.path.join(dest, "IDIOMA.md"), _texto_idioma(slug, origem, o, d, bonus))
    linha = u"Traduzida de: %s (%s)" % (slug, o["idioma_nome"])
    po = os.path.join(dest, "ORIGEM.md")
    atual = u"# Origem\n"
    if os.path.exists(po):
        with io.open(po, encoding="utf-8") as f: atual = f.read()
    if linha not in atual:
        _gravar(po, atual.rstrip(u"\n") + u"\n\n" + linha + u"\nIdioma desta pasta: %s (ver IDIOMA.md)\n" % d["idioma_nome"])

    pagina = os.path.join(dest, "pagina", "index.html")
    print(u"pasta pronta: %s (%d arquivos copiados de %s, %d bônus, destino %s)"
          % (dest, n, slug, len(bonus), d["idioma_nome"]))
    if not os.path.exists(pagina): print(u"sem pagina/index.html na origem: a oferta de origem não está pronta")
    return 0 if os.path.exists(pagina) else 1


if __name__ == "__main__":
    sys.exit(preparar(sys.argv[1]))
