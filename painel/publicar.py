# -*- coding: utf-8 -*-
"""Leva o resultado de uma avaliação (pasta da oferta) para o painel: painel/dados/<lote>/<id>.json.
Quando o último ticket do lote termina, manda o resumo do dia no Telegram com o link do painel.

    python3 publicar.py <id do ticket>
"""
import io, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor import config, telegram, notificacoes

DADOS = os.path.join(config.RAIZ, "painel", "dados")


def ler(p, padrao=None):
    try: return io.open(p, encoding="utf-8").read()
    except Exception: return padrao


def ler_json(p, padrao=None):
    try: return json.load(io.open(p, encoding="utf-8"))
    except Exception: return padrao


def publicar(id_):
    t = ler_json(os.path.join(config.FILA_DIR, id_ + ".json"))
    pasta = os.path.join(config.OFERTAS_DIR, t["oferta"])
    lote = t.get("lote") or id_[:10]
    tri = ler_json(os.path.join(pasta, "triagem.json"), {}) or {}
    if not t["entrada"].get("titulo"):
        # oferta adicionada à mão sem dados do garimpo: o título vem da página baixada
        m = re.search(r"(?m)^TÍTULO: (.+)$", ler(os.path.join(pasta, "pagina.txt"), ""))
        if m: t["entrada"]["titulo"] = m.group(1).strip()[:120]
    reg = {"id": id_, "lote": lote, "pasta": pasta, "entrada": t["entrada"], "publicado": time.strftime("%Y-%m-%d %H:%M"),
           "triagem": tri, "aprovado_triagem": bool(tri.get("aprovado")), "nota": tri.get("nota"),
           "tabelas_md": ler(os.path.join(pasta, "01-tabelas.md"), ""), "triagem_md": ler(os.path.join(pasta, "02-triagem.md"), ""),
           "modelagens_md": ler(os.path.join(pasta, "03-modelagens.md"), ""),
           "modelagens": ler_json(os.path.join(pasta, "modelagens.json"), []) or [],
           "recomendacao": ler_json(os.path.join(pasta, "estilos_recomendados.json"), {}) or {}}
    d = os.path.join(DADOS, lote); os.makedirs(d, exist_ok=True)
    arq = os.path.join(d, id_ + ".json")
    antigo = ler_json(arq, {}) or {}
    # o que e decisao do operador sobrevive a republicacao; o resto vem da pasta de novo.
    # aprovacoes entrou junto: sem ela, republicar apagava a segunda persona aprovada em diante,
    # porque o _aprovacoes do painel so reconstroi a que esta em decisao
    for k, vazio in (("decisao", None), ("ideias_descartadas", []), ("aprovacoes", None)):
        reg[k] = antigo.get(k, vazio)
    io.open(arq, "w", encoding="utf-8").write(json.dumps(reg, ensure_ascii=False, indent=1))
    print(u"painel: %s (nota %s, %s)" % (id_, reg["nota"], "aprovada na triagem" if reg["aprovado_triagem"] else "reprovada"))
    if t.get("manual"):
        telegram.avisar(u"Oferta adicionada à mão avaliada: %s. Nota %s, %s.%s" % ((t["entrada"].get("titulo") or t["entrada"]["url"])[:60], tri.get("nota"),
                        u"com potencial (personas no painel)" if tri.get("aprovado") else u"reprovada na triagem",
                        (u"\nPainel: %s/concepcao/%s" % (os.environ["PAINEL_URL"].rstrip("/"), id_)) if os.environ.get("PAINEL_URL") else u""))
    resumo_se_completo(lote, id_)


def resumo_se_completo(lote, atual=None):
    info = ler_json(os.path.join(DADOS, lote, "_lote.json"), {}) or {}
    ids = info.get("ids", [])
    if not ids or info.get("resumo_enviado"): return
    estados = {}
    for i in ids:
        tk = ler_json(os.path.join(config.FILA_DIR, i + ".json"), {}) or {}
        estados[i] = "concluido" if i == atual else tk.get("estado", "?")   # o atual ainda está em_andamento neste passo
    if any(e in ("pendente", "em_andamento", "aguardando_humano") for e in estados.values()): return
    regs = [ler_json(os.path.join(DADOS, lote, i + ".json"), {}) or {} for i in ids]
    ok = [r for r in regs if r.get("aprovado_triagem")]
    falhas = [i for i, e in estados.items() if e == "falhou"]
    linhas = [u"Garimpo %s pronto: %d avaliadas, %d com potencial, %d falharam." % (lote, len(regs) - len(falhas), len(ok), len(falhas))]
    for r in sorted(ok, key=lambda r: -(r.get("nota") or 0))[:10]:
        linhas.append(u"  %s/10  %s" % (r.get("nota"), (r["entrada"].get("titulo") or r["entrada"]["url"])[:60]))
    if os.environ.get("PAINEL_URL"): linhas.append(u"Painel: %s/lote/%s" % (os.environ["PAINEL_URL"].rstrip("/"), lote))
    telegram.avisar(u"\n".join(linhas))
    notificacoes.notificar(u"Garimpo do dia atualizado", linhas[0], u"/garimpo/" + lote, chave="garimpo:%s:%s" % (lote, info.get("completado", "")))
    info["resumo_enviado"] = time.strftime("%Y-%m-%d %H:%M")
    io.open(os.path.join(DADOS, lote, "_lote.json"), "w", encoding="utf-8").write(json.dumps(info, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    publicar(sys.argv[1])
