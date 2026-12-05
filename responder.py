# -*- coding: utf-8 -*-
u"""Responde a um ticket que está aguardando_humano, sem Telegram.

    python3 responder.py <id> "a resposta"

Por que tem main(): lido no topo do módulo, o `sys.argv[1]` estourava `IndexError` em quem só
IMPORTASSE este arquivo (o conferente do kit, uma varredura de módulos), e sem argumento a pessoa
levava um traceback em vez de saber como se usa.
"""
import io, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from motor import config


def responder(ident, texto):
    p = os.path.join(config.FILA_DIR, ident + ".json")
    if not os.path.isfile(p):
        raise SystemExit(u"ticket %s não existe em %s" % (ident, config.FILA_DIR))
    t = json.load(io.open(p, encoding="utf-8"))
    t.setdefault("humano", {})["resposta"] = texto
    t["estado"] = "em_andamento"
    io.open(p, "w", encoding="utf-8").write(json.dumps(t, ensure_ascii=False, indent=1))
    return p


def main(argv=None):
    a = list(argv if argv is not None else sys.argv[1:])
    if len(a) != 2:
        raise SystemExit(u'uso: python3 responder.py <id> "a resposta"')
    responder(a[0], a[1])
    print(u"resposta gravada; o agente retoma no próximo ciclo")
    return 0


if __name__ == "__main__":
    sys.exit(main())
