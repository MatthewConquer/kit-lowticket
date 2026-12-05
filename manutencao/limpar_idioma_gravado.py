# -*- coding: utf-8 -*-
"""Tira da entrada dos tickets as chaves de idioma que o motor gravava nela de 22/09 a 27/09/2026 (lang, locale, skill,
simbolo, codigo...). Gravadas, viajavam na entrada que o painel copia (levar_idioma, fases 2 e 3) e o idioma da origem
vencia o do ticket (trad-fr com {lang}=es esperando pagina/pt-es.json); e ajuste nenhum na tabela de
construcao/idiomas.py chegava mais a esses tickets. O motor agora monta essas chaves só no contexto.

    python3 manutencao/limpar_idioma_gravado.py            só mostra o que tiraria
    python3 manutencao/limpar_idioma_gravado.py --aplicar  grava (como agentes; ticket travado por agente vivo fica de fora)

Sai só o que é cópia da tabela (idiomas.limpar_gravado): moeda, preços e valor que o operador escolheu ficam.
"""
import io, json, os, sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor import config
from construcao import idiomas as I

APLICAR = "--aplicar" in sys.argv


def travar(id_):
    """A mesma trava do agente (<id>.json.lock com dono e pid): enquanto existe, agente nenhum pega o ticket."""
    lock = os.path.join(config.FILA_DIR, id_ + ".json.lock")
    try: fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError: return None
    os.write(fd, ("manutencao %d" % os.getpid()).encode()); os.close(fd)
    return lock


def main():
    vistos = limpos = chaves = 0; travados, ficaram, outro_idioma = [], [], []
    for f in sorted(os.listdir(config.FILA_DIR)):
        if not f.endswith(".json") or f.startswith("_"): continue
        id_ = f[:-5]; p = os.path.join(config.FILA_DIR, f)
        lock = travar(id_) if APLICAR else None
        if APLICAR and not lock: travados.append(id_); continue
        try:
            try: t = json.load(io.open(p, encoding="utf-8"))
            except Exception: continue
            vistos += 1; e = t.get("entrada") or {}
            limpa, ficou = I.limpar_gravado(e)
            if limpa == e: continue
            limpos += 1; chaves += len(e) - len(limpa)
            if e.get("codigo") != I.de_entrada(e): outro_idioma.append(u"%s (gravado %s, ticket %s)" % (id_, e.get("codigo"), I.de_entrada(e)))
            if ficou: ficaram.append(u"%s: %s" % (id_, ", ".join(u"%s=%s" % (k, limpa[k]) for k in ficou)))
            if APLICAR:
                t["entrada"] = limpa; tmp = p + ".tmp"
                io.open(tmp, "w", encoding="utf-8").write(json.dumps(t, ensure_ascii=False, indent=1)); os.replace(tmp, p)
        finally:
            if lock: os.remove(lock)
    print(u"%d tickets lidos; %d %s, %d chaves" % (vistos, limpos, "limpos" if APLICAR else "seriam limpos", chaves))
    for titulo, lista in ((u"com o idioma de outra oferta gravado", outro_idioma), (u"com valor que não é da tabela (ficou)", ficaram),
                          (u"travados por agente vivo (rodar de novo depois)", travados)):
        if lista: print(u"\n%s:\n  %s" % (titulo, u"\n  ".join(lista)))


if __name__ == "__main__":
    main()
