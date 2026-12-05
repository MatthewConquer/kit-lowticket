# -*- coding: utf-8 -*-
"""Recomenda estilos de entregável do cofre para uma concepção, lendo o cardápio do vault (INDEX.md: coluna
"Encaixe de oferta"; ESTILO.md: seção "Pré-recomendação de oferta"). Grava estilos_recomendados.json na pasta.

    python3 recomendar_estilos.py <pasta da concepção ou da construção> [--sem-concorrente <dominio>] [--saida <arquivo.json>]

Saída: {"entregavel": [{"estilo": "cofre/nome", "motivo": "..."}], "evitar": [{"estilo", "motivo"}],
        "bonus": 6, "completo": ["<chaves dos arranjos de 03-completo com essa quantidade>"], "quando": "..."}
O mockup completo é escolhido pela quantidade de bônus da oferta (6 por regra da casa, ou o que docs/04-bonus.md disser).
Só leitura do acervo local e uma chamada ao Claude; sem internet.
"""
import io, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor import config, claude_cli


def cardapio(sem_dominio=""):
    raiz = os.path.join(config.VAULT_DIR, "estilos")
    partes, nomes = [], []
    if not os.path.isdir(raiz): return u"", nomes
    for cofre in sorted(os.listdir(raiz)):
        idx = os.path.join(raiz, cofre, "INDEX.md")
        if not os.path.exists(idx): continue
        partes.append(u"# Cofre %s (INDEX.md)\n%s" % (cofre, io.open(idx, encoding="utf-8", errors="replace").read()[:6000]))
        for nome in sorted(os.listdir(os.path.join(raiz, cofre))):
            est = os.path.join(raiz, cofre, nome, "ESTILO.md")
            if not os.path.exists(est): continue
            md = io.open(est, encoding="utf-8", errors="replace").read()
            from motor import urls as U
            if sem_dominio and U.cita_concorrente(md, sem_dominio):
                partes.append(u"## %s/%s: EXCLUÍDO (é o estilo do próprio concorrente desta oferta)" % (cofre, nome)); continue
            m = re.search(r"(^#+ .*recomenda.*?$)(.*?)(?=^#+ |\Z)", md, re.S | re.M | re.I)
            sec = (m.group(1) + m.group(2)) if m else md[:1500]
            partes.append(u"## %s/%s\n%s" % (cofre, nome, sec.strip()[:2500]))
            nomes.append(u"%s/%s" % (cofre, nome))
    return u"\n\n".join(partes), nomes


def contexto_oferta(pasta):
    out = []
    for f in ("triagem.json", "00-origem/triagem.json"):
        p = os.path.join(pasta, f)
        if os.path.exists(p): out.append(u"TRIAGEM: " + io.open(p, encoding="utf-8", errors="replace").read()[:1500]); break
    for f in ("01-tabelas.md", "00-origem/01-tabelas.md"):
        p = os.path.join(pasta, f)
        if os.path.exists(p):
            md = io.open(p, encoding="utf-8", errors="replace").read()
            m = re.search(r"(\*\*Promessa\*\*.*?)(\*\*Objeç)", md, re.S)
            out.append(u"TABELA DA OFERTA DO CONCORRENTE (trecho): " + (m.group(1) if m else md[-4000:])[:3500]); break
    p = os.path.join(pasta, "persona.md")
    if os.path.exists(p): out.append(u"PERSONA APROVADA: " + io.open(p, encoding="utf-8", errors="replace").read()[:1200])
    return u"\n\n".join(out)


def n_bonus(pasta):
    p = os.path.join(pasta, "docs", "04-bonus.md")
    if os.path.exists(p):
        n = len(re.findall(r"(?im)^#+\s*b[ôo]nus\s*#?\s*\d", io.open(p, encoding="utf-8", errors="replace").read()))
        if n: return n
    return 6


def arranjos(n):
    base = os.path.join(config.OFERTAS_DIR, "ARSENAL - Mockups", "03-completo")
    if not os.path.isdir(base): return []
    ns = {}
    for d in os.listdir(base):
        m = re.match(r"(\d+)-bonus", d)
        if m: ns[int(m.group(1))] = d
    if not ns: return []
    alvo = n if n in ns else min(ns, key=lambda k: abs(k - n))
    return [os.path.splitext(f)[0] for f in sorted(os.listdir(os.path.join(base, ns[alvo]))) if f.lower().endswith((".png", ".webp", ".jpg"))]


def main(pasta, sem_dominio="", saida="estilos_recomendados.json"):
    card, nomes = cardapio(sem_dominio)
    if not nomes:
        print(u"cofre vazio"); return 1
    ctx = contexto_oferta(pasta)
    prompt = (u"Você é o curador do cofre de estilos de entregável. Abaixo está o CARDÁPIO (cada estilo com a sua Pré-recomendação de oferta e o INDEX com a coluna Encaixe de oferta) e a OFERTA a produzir. "
              u"Escolha os estilos que encaixam nesta oferta usando exatamente os critérios das seções: formato de oferta, promessa que sustenta, argumento, persona de origem e para onde transporta, o que o carrossel vende, "
              u"onde NÃO encaixa (e para qual estilo redireciona) e sinal de oferta. Estilos marcados EXCLUÍDO não podem ser recomendados. "
              u"Responda SOMENTE com um JSON, sem texto em volta, no formato: "
              u"{\"entregavel\": [{\"estilo\": \"cofre/nome\", \"motivo\": \"uma frase citando o sinal de oferta que bateu\"}], \"evitar\": [{\"estilo\": \"cofre/nome\", \"motivo\": \"por que não encaixa\"}]} "
              u"com 1 a 3 recomendados em ordem de preferência (o primeiro é o melhor) e até 3 a evitar. Use só nomes que existem no cardápio: %s.\n\n=== CARDÁPIO ===\n%s\n\n=== OFERTA ===\n%s\n" % (u", ".join(nomes), card, ctx))
    r = claude_cli.rodar(prompt, pasta, max_turnos=2, timeout=600)
    txt = r["texto"] or ""
    m = re.search(r"\{.*\}", txt, re.S)
    try: rec = json.loads(m.group(0)) if m else {}
    except Exception: rec = {}
    rec["entregavel"] = [x for x in rec.get("entregavel", []) if x.get("estilo") in nomes][:3]
    rec["evitar"] = [x for x in rec.get("evitar", []) if x.get("estilo") in nomes][:3]
    nb = n_bonus(pasta)
    rec["bonus"] = nb; rec["completo"] = arranjos(nb); rec["quando"] = time.strftime("%Y-%m-%d %H:%M")
    io.open(os.path.join(pasta, saida), "w", encoding="utf-8").write(json.dumps(rec, ensure_ascii=False, indent=1))
    print(u"recomendados: %s | evitar: %s | completo (%d bônus): %s" % ([x["estilo"] for x in rec["entregavel"]], [x["estilo"] for x in rec["evitar"]], nb, rec["completo"]))
    return 0 if rec["entregavel"] else 2


if __name__ == "__main__":
    args = sys.argv[1:]; dom = ""; saida = "estilos_recomendados.json"
    if "--sem-concorrente" in args:
        i = args.index("--sem-concorrente"); dom = args[i + 1]; del args[i:i + 2]
    if "--saida" in args:
        i = args.index("--saida"); saida = args[i + 1]; del args[i:i + 2]
    sys.exit(main(args[0], dom, saida))
