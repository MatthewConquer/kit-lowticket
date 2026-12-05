# -*- coding: utf-8 -*-
"""Sugere uma paleta para a página montada a partir da oferta (persona, nicho, promessa) e das variáveis :root atuais.

    python3 paleta_ia.py <pasta da construção>

Uma chamada ao Claude, sem internet. Grava pagina/_paleta_sugerida.json:
{"paleta": {"--brand-dark": "#...", ...}, "nome": "...", "motivo": "...", "quando": "..."}. Só variáveis que já existem
no :root entram; o painel mostra a sugestão lado a lado com a atual e o operador decide se aplica.
"""
import io, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor import claude_cli
from construcao import editar_pagina as EP


def _trecho(pasta, nome, n):
    p = os.path.join(pasta, "docs", nome)
    return io.open(p, encoding="utf-8", errors="replace").read()[:n] if os.path.exists(p) else u""


def main(pasta):
    d = EP.ler(pasta)
    if not d or not d["paleta"]: print(u"página sem :root"); return 1
    atual = d["paleta"]
    ctx = u"\n\n".join(x for x in (u"CONCEPÇÃO (trecho): " + _trecho(pasta, "01-concepcao.md", 3500), u"OFERTA (trecho): " + _trecho(pasta, "02-oferta.md", 2000),
                                    u"ESTILO DO ENTREGÁVEL: " + _trecho(pasta, "07-estilo.md", 1200)) if len(x) > 30)
    prompt = (u"Você é diretor de arte de páginas de vendas low ticket. A página abaixo usa variáveis CSS em :root; proponha uma paleta nova, coerente com o nicho, a persona e o estilo do entregável desta oferta, "
              u"mantendo contraste legível (texto escuro sobre fundos claros, botão CTA saturado e com sombra na mesma matiz) e sem fugir do papel de cada variável: "
              u"--brand-dark e --head são a cor de títulos; --ink o texto corrido; --body-bg o fundo da página (claro); --cream, --cream-warm, --peach, --soft, --rose, --mint, --bonus-card são fundos de blocos (claros, da mesma família); "
              u"--mint-border a borda desses blocos; --coral a cor de destaque (preço riscado, ênfase); --cta o botão de compra e --cta-shadow a sombra rgba dele; --alert vermelho de alerta; --gray o cinza de apoio; --white fica branco. "
              u"As demais variáveis nasceram de cores escritas direto no CSS e o nome diz o bloco e o papel (ex.: --hero-bg é o fundo do hero, escuro, com títulos brancos por cima; --hero-eyebrow-cor o texto pequeno acima da headline; -cor é texto, -bg é fundo, -borda é borda, -sombra é sombra): "
              u"mude essas também, mantendo o papel (fundo escuro continua escuro, texto sobre ele continua claro; um destaque amarelo pode virar outro destaque, mas continua contrastando). "
              u"Responda SOMENTE com um JSON: {\"nome\": \"nome curto da paleta\", \"motivo\": \"2 frases ligando a paleta ao nicho e à persona\", \"paleta\": {\"--var\": \"#hex\", ...}} "
              u"com TODAS as variáveis abaixo (mesmos nomes), valores hex ou rgba().\n\n=== :root ATUAL ===\n%s\n\n=== OFERTA ===\n%s\n"
              % (u"\n".join(u"%s: %s" % kv for kv in atual.items()), ctx))
    r = claude_cli.rodar(prompt, pasta, max_turnos=2, timeout=600)
    m = re.search(r"\{.*\}", r["texto"] or "", re.S)
    try: sug = json.loads(m.group(0)) if m else {}
    except Exception: sug = {}
    pal = {k: v for k, v in (sug.get("paleta") or {}).items() if k in atual and re.match(r"^(#[0-9a-fA-F]{3,8}|rgba?\([^)]*\))$", str(v).strip())}
    if not pal: print(u"sem sugestão válida"); return 2
    out = {"nome": sug.get("nome", ""), "motivo": sug.get("motivo", ""), "paleta": pal, "quando": time.strftime("%Y-%m-%d %H:%M")}
    json.dump(out, io.open(os.path.join(pasta, "pagina", "_paleta_sugerida.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(u"paleta sugerida: %s (%d variáveis)" % (out["nome"], len(pal)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1]))
