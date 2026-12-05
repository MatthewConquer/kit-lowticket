# -*- coding: utf-8 -*-
u"""Fecha o indice dos dois bancos: valida as leituras e escreve indice.json por banco.

Duas leituras alimentam este script: a dos criativos de fontes/ e a dos de separados-misto/.
De cada copy saiu o que torna a busca por "oferta parecida" possivel: formato (o que o entregavel E),
nicho, persona, momento de uso, promessa, volume prometido (verbatim), gancho (primeira frase literal),
como a copy chama a oferta e se fala preco.

Antes de gravar, confere o que faz a busca servir:

  1. todo criativo do banco aparece no indice, e nenhuma linha aponta para criativo que nao existe
  2. nenhum slug duplicado
  3. formato e nicho preenchidos (sao as duas chaves da busca; vazio ali e criativo invisivel)
  4. o gancho do indice e a primeira frase da narracao do banco, letra por letra

A conferencia 4 e a que pega alucinacao: gancho parafraseado faz a copy que eu modelar comecar por uma
frase que ninguem falou.

Cada linha ganha tambem o campo "narracao", que diz o que a narracao daquele criativo E:

  copy           a narracao vende a oferta. E a quase totalidade do banco.
  demonstracao   a narracao e a SAIDA do produto, nao a venda dele. Os 4 criativos de
                 site.apiarioexemplo.exemplo.com (exemplo inventado) mostram um apicultor gravando
                 o reels que o produto ensina a fazer, e quem vende e a legenda. Modelar copy em
                 cima desses e copiar o exemplo, nao o anuncio.
  ausente        sem nenhuma fala transcrita: a copy vive na legenda e no texto na tela.

    python3 fechar_indice.py fontes.json misto.json            confere e mostra
    python3 fechar_indice.py fontes.json misto.json --grava    escreve indice.json nos dois bancos
"""
import io
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, "/home/agentes/agentes")
from manutencao import banco_criativos as B

RX = re.compile(r"^\[(\d+\.\d)\s*-\s*(\d+\.\d)\]\s*(.*)$")
CHAVES = (u"slug", u"formato", u"nicho", u"persona", u"momento", u"promessa",
          u"volume", u"gancho", u"oferta_chama", u"preco_falado")
SUBS = (u"fontes", u"separados-storytelling", u"separados-misto")

# O anuncio E a saida do produto: a narracao e o reels de exemplo, a venda esta na legenda.
DEMONSTRACAO = (u"20-olavo-colmeano-722879", u"25-olavo-colmeano-339677",
                u"41-olavo-colmeano-117984", u"45-olavo-colmeano-013309")
FORMATO_DEMO = u"metodo de reels para apicultor que vende mel (o anuncio mostra o reels de exemplo)"
NICHO_DEMO = u"Instagram e reels para apicultor que vende mel"


def pastas_do_banco(tipo):
    u"""slug -> caminho, para todo criativo do banco que tem fala.txt."""
    raiz = B.banco(tipo)
    out = {}
    for sub in SUBS:
        d = os.path.join(raiz, sub)
        if not os.path.isdir(d):
            continue
        for slug in sorted(os.listdir(d)):
            p = os.path.join(d, slug)
            if os.path.isfile(os.path.join(p, u"fala.txt")):
                out[slug] = p
    return raiz, out


def frases(pasta):
    out = []
    with io.open(os.path.join(pasta, u"fala.txt"), encoding="utf-8") as f:
        for linha in f:
            m = RX.match(linha.strip())
            if m and m.group(3).strip():
                out.append(m.group(3).strip())
    return out


def normal(s):
    return re.sub(r"[^a-z0-9]+", u"", (s or u"").lower())


def carregar(caminhos, tipo):
    u"""Junta as leituras, a ultima vencendo em caso de slug repetido entre arquivos."""
    por_slug = {}
    for c in caminhos:
        with io.open(c, encoding="utf-8") as f:
            bruto = json.load(f)
        res = bruto.get(u"result") or bruto
        for r in (res.get(tipo) or []):
            por_slug[r.get(u"slug")] = r
    return por_slug


def main(caminhos, grava):
    total_erros = 0
    for tipo in (u"produto", u"storytelling"):
        raiz, pastas = pastas_do_banco(tipo)
        vistos = carregar(caminhos, tipo)
        erros, avisos = [], []

        faltam = sorted(set(pastas) - set(vistos))
        sobram = sorted(set(vistos) - set(pastas))
        if faltam:
            erros.append(u"%d criativos do banco sem linha no indice: %s"
                         % (len(faltam), u", ".join(faltam[:6])))
        if sobram:
            erros.append(u"%d linhas do indice sem criativo no banco: %s"
                         % (len(sobram), u", ".join(sobram[:6])))

        linhas, div, demos, sem_fala = [], [], [], []
        for slug in sorted(set(vistos) & set(pastas)):
            r = dict(vistos[slug])
            fs = frases(pastas[slug])

            if slug in DEMONSTRACAO:
                r[u"narracao"] = u"demonstracao" if fs else u"ausente"
                if not (r.get(u"formato") or u"").strip():
                    r[u"formato"] = FORMATO_DEMO
                if not (r.get(u"nicho") or u"").strip():
                    r[u"nicho"] = NICHO_DEMO
                demos.append(slug)
            elif not fs:
                r[u"narracao"] = u"ausente"
                sem_fala.append(slug)
            else:
                r[u"narracao"] = u"copy"

            real = fs[0] if fs else u""
            dito = r.get(u"gancho") or u""
            if real:
                a, b = normal(real), normal(dito)
                if not b or (a != b and a[:60] not in b and b[:60] not in a):
                    div.append((slug, real, dito or u"(vazio)"))
            r[u"gancho"] = real
            r[u"onde"] = os.path.basename(os.path.dirname(pastas[slug]))
            r[u"palavras"] = sum(len(f.split()) for f in fs)
            # anunciante e destino vem do meta.json: sem eles a busca nao agrupa por OFERTA, e um
            # anunciante que sozinho responda por um terco do banco dominaria qualquer resultado.
            mj = os.path.join(pastas[slug], u"meta.json")
            m = json.load(io.open(mj, encoding="utf-8")) if os.path.exists(mj) else {}
            r[u"anunciante"] = m.get(u"pagina") or u""
            r[u"destino"] = (m.get(u"destino") or u"").rstrip(u"/").split(u"/")[-1]
            r[u"dias_no_ar"] = m.get(u"dias")
            r[u"duracao"] = round(m.get(u"duracao") or 0, 1)
            r[u"takes"] = m.get(u"takes")
            linhas.append(r)

        for k in (u"formato", u"nicho"):
            vazio = [l[u"slug"] for l in linhas if not (l.get(k) or u"").strip()]
            if vazio:
                erros.append(u"%s vazio em %d: %s" % (k, len(vazio), u", ".join(vazio[:6])))
        for k in (u"persona", u"momento", u"promessa", u"volume", u"oferta_chama"):
            vazio = [l for l in linhas if not (l.get(k) or u"").strip()]
            if vazio:
                avisos.append(u"%s vazio em %d criativos" % (k, len(vazio)))

        print(u"\n== %s ==" % tipo.upper())
        print(u"  banco: %d com fala.txt | indice: %d linhas" % (len(pastas), len(linhas)))
        for e in erros:
            print(u"  ERRO   %s" % e)
        for a in avisos:
            print(u"  aviso  %s" % a)
        confere = len([l for l in linhas if l[u"palavras"]]) - len(div)
        print(u"  gancho literal: %d de %d com narracao conferem"
              % (confere, len([l for l in linhas if l[u"palavras"]])))
        for s, real, dito in div[:6]:
            print(u"    ! %s\n        banco: %s\n        indice: %s" % (s, real[:100], dito[:100]))
        if demos:
            print(u"  narracao e demonstracao do produto: %s" % u", ".join(demos))
        if sem_fala:
            print(u"  sem narracao nenhuma: %s" % u", ".join(sem_fala))
        total_erros += len(erros)

        if grava and not erros and not div:
            dest = os.path.join(raiz, u"indice.json")
            tmp = dest + u".tmp"
            with io.open(tmp, "w", encoding="utf-8") as f:
                f.write(json.dumps(linhas, ensure_ascii=False, indent=1))
            os.replace(tmp, dest)
            print(u"  gravado: %s (%d linhas)" % (dest, len(linhas)))
        elif grava:
            print(u"  NAO GRAVADO: conserte o que esta acima primeiro")

    if total_erros:
        raise SystemExit(u"\n%d erro(s). Indice nao esta fechado." % total_erros)
    print(u"\nsem erros.")


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith(u"--")]
    main(args, u"--grava" in sys.argv)
