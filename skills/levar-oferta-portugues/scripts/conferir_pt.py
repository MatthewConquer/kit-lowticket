# -*- coding: utf-8 -*-
"""Conferencia de um pacote pacote-codex em portugues: roda a conferencia estrutural do pacote.py (cabecalhos,
anexos, dependencias, placeholders) e, por cima, a de idioma: todo texto entre aspas retas nos prompts (o
texto desenhado) passa pela lista de risco do portugues (palavra estrangeira, acento que o portugues
nao tem, moeda de fora, orgao de fora, medida imperial).

    python conferir_pt.py <pasta> [--origem EN|ES|FR]

Uso num build:  from conferir_pt import conferir ; ok = conferir(base, origem)
Nao mexe no pacote.py (que so conhece --idioma es): a parte portuguesa vive aqui.
"""
import io, os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
sys.path.insert(0, os.path.join(os.path.expanduser("~"), ".claude", "skills", "pacote-codex", "scripts"))
import pt_comum as F
import pacote

ASPAS = re.compile(r'"([^"\n]{2,})"')


def conferir(base, origem="EN"):
    ok = pacote.conferir(base, None)
    pdir = os.path.join(base, "prompts")
    erros = []
    for f in sorted(x for x in os.listdir(pdir) if x.endswith(".txt")):
        t = io.open(os.path.join(pdir, f), encoding="utf-8").read()
        corpo = t.split(pacote.SEP, 1)[1] if pacote.SEP in t else t
        for q in ASPAS.findall(corpo):
            for nome, ctx in F.riscos(q, origem, desenhado=True):
                erros.append(u"%s: %s em texto desenhado: %s" % (f, nome, q[:70]))
    # (o pacote.py exige LEIA-ME.txt na pasta: os builds desta skill gravam com esse nome)
    print(u"idioma (%s): %d erros" % (F.ORIGEM[F.origem_de(origem)]["idioma"], len(erros)))
    for e in erros[:40]: print("  " + e)
    return ok and not erros


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__); sys.exit(2)
    p = sys.argv[sys.argv.index("--origem") + 1] if "--origem" in sys.argv else "EN"
    sys.exit(0 if conferir(sys.argv[1], p) else 1)
