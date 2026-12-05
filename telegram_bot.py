# -*- coding: utf-8 -*-
"""Bot do Telegram (serviço à parte do agente): comandos de progresso e respostas do humano.

    /fila      estado de todos os tickets (construção e garimpo)
    /hoje      progresso do garimpo do dia: avaliadas, com potencial, esperando aprovação, link do painel
    /painel    link do painel
    <id>: <resposta>   responde a um ticket que está aguardando_humano (ele volta para a fila sozinho)

A cada volta também confere se o lote do dia terminou, para mandar o resumo mesmo quando o último
ticket falhou (o publicar.py só roda em ticket que chegou ao fim).
"""
import io, json, os, sys, time, traceback
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from motor import config, humano, telegram
from painel import publicar

PAINEL_URL = os.environ.get("PAINEL_URL", "")


def tickets():
    out = []
    for f in sorted(os.listdir(config.FILA_DIR)):
        if f.endswith(".json") and not f.startswith("_"):
            try: out.append(json.load(io.open(os.path.join(config.FILA_DIR, f), encoding="utf-8")))
            except Exception: pass
    return out


def cmd_fila():
    ts = tickets()
    if not ts: return u"fila vazia"
    linhas = []
    # os rbump- (refazer os order bumps, manutencao/refazer_bumps.py) são dezenas de uma vez: viram uma linha com a
    # contagem por estado e o que está rodando ou falhou; um por linha, o /fila passava do corte de 4000 caracteres
    rbump = [t for t in ts if not t.get("lote") and t.get("id", "").startswith("rbump-")]
    constr = [t for t in ts if not t.get("lote") and not t.get("id", "").startswith("rbump-")]
    for t in constr:
        h = t.get("humano") or {}
        linhas.append(u"%s: %s, passo %s%s" % (t["id"], t.get("estado"), t.get("passo", 0), (u"\n   pergunta: " + h["pergunta"][:120]) if h.get("pergunta") and not h.get("resposta") else ""))
    if rbump:
        n = {}
        for t in rbump: n[t.get("estado")] = n.get(t.get("estado"), 0) + 1
        linhas.append(u"refazer bumps (%d rbump): %s" % (len(rbump), ", ".join("%d %s" % (v, k) for k, v in sorted(n.items(), key=lambda x: str(x[0])))))
        for t in rbump:
            if t.get("estado") in ("em_andamento", "falhou"):
                linhas.append(u"   %s: %s, passo %s" % (t["id"], t.get("estado"), t.get("passo", 0)))
    lotes = sorted({t["lote"] for t in ts if t.get("lote")}, reverse=True)
    for lote in lotes[:3]:
        g = [t for t in ts if t.get("lote") == lote]
        n = {}
        for t in g: n[t.get("estado")] = n.get(t.get("estado"), 0) + 1
        linhas.append(u"garimpo %s: %s" % (lote, ", ".join("%d %s" % (v, k) for k, v in sorted(n.items()))))
    return u"\n".join(linhas) or u"nada em construção"


def cmd_hoje():
    lote = time.strftime("%Y-%m-%d")
    d = os.path.join(config.RAIZ, "painel", "dados", lote)
    ts = [t for t in tickets() if t.get("lote") == lote]
    if not ts and not os.path.isdir(d):
        from painel import dados   # só as pastas de lote (a de vozes, funil etc. aparecia como "último: vozes")
        lotes = dados.lotes()
        return u"nenhum garimpo hoje ainda (último: %s)" % (lotes[0] if lotes else "nenhum")
    regs = [publicar.ler_json(os.path.join(d, f), {}) for f in os.listdir(d) if f.endswith(".json") and not f.startswith("_")] if os.path.isdir(d) else []
    pot = [r for r in regs if r.get("aprovado_triagem")]
    esperando = [r for r in pot if not r.get("decisao")]
    em_and = [t for t in ts if t.get("estado") in ("pendente", "em_andamento")]
    txt = (u"Garimpo %s: %d na fila, %d avaliadas, %d com potencial, %d esperando você, %d falharam."
           % (lote, len(ts), len(regs), len(pot), len(esperando), sum(1 for t in ts if t.get("estado") == "falhou")))
    if em_and: txt += u"\nAgora: %s (passo %s)" % (em_and[0]["id"], em_and[0].get("passo", 0))
    if PAINEL_URL: txt += u"\nPainel: %s/lote/%s" % (PAINEL_URL.rstrip("/"), lote)
    return txt


def responder(texto):
    """`<id>: <resposta>`. O que grava é o motor/humano.py, o mesmo que o painel chama."""
    id_, resp = texto.split(":", 1)
    return humano.responder(id_, resp)[1]


def tratar(m):
    c = m.split()[0].lower() if m else ""
    if c in ("/fila", "fila"): return cmd_fila()
    if c in ("/hoje", "hoje", "/status", "status"): return cmd_hoje()
    if c in ("/painel", "painel"): return PAINEL_URL or u"PAINEL_URL não definido no agentes.env"
    if ":" in m and not m.startswith("/"): return responder(m)
    return u"Comandos: /fila  /hoje  /painel  ou  <id>: <resposta>"


def main():
    print(u"bot ligado; fila=%s" % config.FILA_DIR)
    ultimo_check = 0
    while True:
        try:
            for m in telegram.ler_mensagens():
                telegram.avisar(tratar(m))
            if time.time() - ultimo_check > 300:
                ultimo_check = time.time()
                publicar.resumo_se_completo(time.strftime("%Y-%m-%d"))
        except Exception:
            print(traceback.format_exc()[-800:]); time.sleep(30)


if __name__ == "__main__":
    main()
