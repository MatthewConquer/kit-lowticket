# -*- coding: utf-8 -*-
u"""Garimpo diário: escolhe até 30 concepções na Biblioteca de Anúncios da Meta (reserva de 10
escalando + 20 rodando, cada uma completando a sobra da outra) e cria um ticket por concepção.

    python3 selecionar.py --fonte meta    coleta na Biblioteca e cria os tickets do dia (padrão)
    python3 selecionar.py --sem-coleta    usa o payload que já está gravado, sem coletar
    python3 selecionar.py --dry           só mostra a escolha: não coleta e não cria nada
    python3 selecionar.py --completar     o lote de hoje já existe: completa até 30, numerando depois do último

Fonte: a Biblioteca de Anúncios da Meta, coletada pelo `coletor/` e traduzida pelo
`garimpo/fonte_meta.py` em `$FONTE_DIR/02-dados/escala_payload.json` (padrão ~/fonte). Cada linha de
`offers[]` é uma PÁGINA DE DESTINO com anúncio no ar, com status `escalando` ou `rodando` derivado
dos dias no ar, do número de anunciantes e do número de variações do anúncio (a heurística inteira,
com o porquê de cada peso, está no cabeçalho do `fonte_meta.py`).

Só oferta com anúncio no ar entra: a Biblioteca não tem catálogo de páginas publicadas, então não
existe aqui o conceito de página sem anúncio (o antigo status "parada" saiu com a fonte velha).
A mesma concepção nunca repete: garimpo/estado/avaliadas.json guarda a URL COMPLETA de tudo que já entrou.

Rodar de novo no mesmo dia (reboot com o timer Persistent, rodada à mão) não mexe no lote que já existe: sem
--completar não faz nada, e nunca sobrescreve ticket. Coleta que falhou, coleta velha e lote com menos de 30
vão no aviso do Telegram com o motivo; sem nenhuma concepção nova o lote não é criado (o painel não ganha lote vazio).
"""
import io, json, os, re, sys, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor import config, telegram, notificacoes
from construcao import anuncios
from garimpo import fonte_meta

FONTE = os.environ.get("FONTE_DIR") or os.path.join(config.HOME, "fonte")
# A pasta de estado NASCE no primeiro garimpo, nunca no import: num kit recem-clonado ela e um
# diretorio vazio no repositorio, e o conferente do kit cobra isso (historico de concepcoes
# avaliadas e dado de operacao, nao faz parte do metodo).
ESTADO = os.path.join(config.RAIZ, "garimpo", "estado")
AVALIADAS = os.path.join(ESTADO, "avaliadas.json")


def pasta_estado():
    u"""Garante a pasta do avaliadas.json e devolve o caminho. Chame antes de GRAVAR, nunca no import.

    Olha para o dirname do AVALIADAS, nao para a constante ESTADO: assim o teste que aponta o
    AVALIADAS para uma pasta temporaria nao faz nascer um garimpo/estado/ dentro do repositorio."""
    d = os.path.dirname(AVALIADAS) or ESTADO
    if not os.path.isdir(d):
        os.makedirs(d)
    return d
DADOS = os.path.join(config.RAIZ, "painel", "dados")
COTAS = {"escalando": 10, "rodando": 20}
FLUXO = "avaliar-concepcao"
FONTES = ("meta",)
# A coleta roda logo antes da escolha, na mesma rodada. Payload com mais de 48h contadas do início
# do dia da coleta = pelo menos uma rodada que não coletou nada novo.
MAX_HORAS_FONTE = 48
QUEM_COLETA = u"o próprio garimpo, pelo coletor da Biblioteca em coletor/coletar.js"


def norm(url):
    u = url.strip().lower().split("#")[0].split("?")[0]
    u = re.sub(r"^https?://", "", u).rstrip("/")
    return u


def _falha(msg):
    msg = u" ".join(msg.split())   # a saída do coletor vem em várias linhas; no Telegram vai numa só
    print(u"ERRO na fonte: " + msg, file=sys.stderr)
    return msg


def atualizar_fonte(fonte="meta"):
    u"""Coleta na Biblioteca e regrava o payload. Devolve '' se deu certo, senão o motivo (vai pro stderr).

    Se falhar, o payload anterior fica como estava: o garimpo escolhe com o dado de ontem e avisa,
    em vez de escolher com zero oferta."""
    if fonte not in FONTES:
        return _falha(u"fonte desconhecida: %s (só existe %s)" % (fonte, u", ".join(FONTES)))
    erro = fonte_meta.atualizar(fonte=FONTE)
    return _falha(erro) if erro else u""


def data_fonte(esc):
    u"""Dia da coleta ('AAAA-MM-DD') que alimenta o lote, do meta.data do payload; '' se não tem."""
    d = str((esc.get("meta") or {}).get("data") or "")[:10]
    return d if re.match(r"^\d{4}-\d{2}-\d{2}$", d) else ""


def aviso_velho(data, agora=None):
    u"""Aviso se a coleta não tem dado novo há mais de MAX_HORAS_FONTE (contadas do início do dia da coleta); '' se está em dia."""
    if not data:
        return (u"não achei a data da coleta (meta.data do escala_payload.json): não dá para saber se o dado é recente."
                u" Rode `python3 garimpo/fonte_meta.py` à mão e veja o que ele diz")
    horas = ((agora or time.time()) - time.mktime(time.strptime(data, "%Y-%m-%d"))) / 3600
    if horas < MAX_HORAS_FONTE: return u""
    return (u"coleta velha: os dados da Biblioteca são de %s (%d dias atrás), então a coleta de hoje não trouxe nada novo."
            u" Quem coleta é %s: confira se o node e o playwright-core estão instalados (npm install em coletor/)"
            u" e o que saiu em logs/garimpo.out."
            % (data, int(horas // 24), QUEM_COLETA))


def carregar():
    u"""O payload da fonte. Arquivo ausente ou ilegível vira payload vazio, não exceção: o aviso do
    Telegram tem de sair dizendo que não veio nada, e não morrer antes de avisar."""
    try:
        with io.open(os.path.join(FONTE, "02-dados", "escala_payload.json"), encoding="utf-8") as f:
            return json.load(f) or {"offers": []}
    except Exception as ex:
        print(u"ERRO ao ler o payload da fonte: %s" % ex, file=sys.stderr)
        return {"offers": []}


def candidatos(esc):
    u"""url normalizada -> entrada do ticket, para cada oferta com anúncio no ar."""
    com_ads = {}
    for o in (esc or {}).get("offers") or []:
        url = o.get("url") or ("https://%s/%s" % (o["d"], o.get("slug", "")))
        # Nao ha campo de operador: a fonte e a Biblioteca de Anuncios da Meta, que da o
        # ANUNCIANTE (abaixo, em `anunciantes`) e nao existe "operador" nenhum para gravar.
        com_ads[norm(url)] = {"url": url, "titulo": o.get("titulo", ""), "dominio": o["d"],
                              "status": o["status"], "score": o.get("score", 0), "dias": o.get("max_days", 0),
                              "anunciantes": o.get("advertisers", []),
                              # o dicionário inteiro do anúncio (texto, dias, anunciante, fbid, tipo, poster, vídeo),
                              # sem o mesmo texto repetido: 6 anúncios DIFERENTES, não 6 cópias de um só
                              "anuncios": anuncios.deduplicar(o.get("ads", []))[:6]}
    return com_ads


def escolher(esc, avaliadas):
    com_ads = candidatos(esc)
    novos = [v for k, v in com_ads.items() if k not in avaliadas]
    e = sorted([v for v in novos if v["status"] == "escalando"], key=lambda v: -v["score"])
    r = sorted([v for v in novos if v["status"] == "rodando"], key=lambda v: -v["score"])
    esc_sel, rod_sel = e[:COTAS["escalando"]], r[:COTAS["rodando"]]
    # A cota de cada status é RESERVA, não teto: o que sobra do total completa com o estoque do
    # outro status, nos dois sentidos. Com o payload de uma manhã de 52 escalando novas e nenhuma
    # rodando nova, completar só para um lado deixava 47 na prateleira.
    # Escalando completa primeiro porque é o estoque mais caro: anúncio subindo, não só no ar.
    falta = sum(COTAS.values()) - len(esc_sel) - len(rod_sel)
    if falta > 0:
        extra = e[len(esc_sel):len(esc_sel) + falta]; esc_sel += extra; falta -= len(extra)
    if falta > 0:
        rod_sel += r[len(rod_sel):len(rod_sel) + falta]
    return esc_sel + rod_sel, {"escalando": len(e), "rodando": len(r)}


def slug(t):
    s = re.sub(r"[^a-z0-9]+", "-", t.lower().encode("ascii", "ignore").decode()).strip("-")
    return s[:40] or "oferta"


def _ler_json(p):
    try:
        with io.open(p, encoding="utf-8") as f: return json.load(f) or {}
    except Exception: return {}


def lote_existente(lote):
    """Ids que o garimpo do dia já criou: o _lote.json do painel mais os tickets <lote>-NN- da fila (os manuais, mNN, não contam)."""
    ids = list(_ler_json(os.path.join(DADOS, lote, "_lote.json")).get("ids") or [])
    pad = re.compile(r"^%s-\d+-" % re.escape(lote))
    return ids + sorted(f[:-5] for f in os.listdir(config.FILA_DIR) if f.endswith(".json") and pad.match(f) and f[:-5] not in ids)


def proximo_numero(lote, ids):
    """Depois do maior número já usado no lote (ids e pastas GARIMPO/<lote>/NN-...): completar não recomeça no 01."""
    pasta = os.path.join(config.OFERTAS_DIR, "GARIMPO", lote)
    nomes = [i[len(lote) + 1:] for i in ids] + (os.listdir(pasta) if os.path.isdir(pasta) else [])
    ns = [int(m.group(1)) for x in nomes for m in [re.match(r"(\d+)-", x)] if m]
    return max(ns) + 1 if ns else 1


def mensagem(lote, escolha, disponiveis, problemas, ja=0):
    """O aviso do Telegram. Abaixo da meta diz quantas vieram e por quê; sem nenhuma, que o lote não foi criado."""
    meta = sum(COTAS.values()) - ja
    n = {s: sum(1 for c in escolha if c["status"] == s) for s in COTAS}
    tipos = u"(%d escalando, %d rodando)" % (n["escalando"], n["rodando"])
    onde = (u"a mais no lote (que já tinha %d)" % ja) if ja else u"na fila"
    if not escolha: txt = u"Garimpo %s: nenhuma concepção nova%s." % (lote, (u"; o lote continua com %d" % ja) if ja else u", lote não criado")
    elif len(escolha) < meta: txt = u"Garimpo %s: só %d de %d concepções %s %s." % (lote, len(escolha), meta, onde, tipos)
    else: txt = u"Garimpo %s: %d concepções %s %s." % (lote, len(escolha), onde, tipos)
    if escolha: txt += u" Aviso quando o painel estiver pronto."
    motivos = []
    if len(escolha) < meta:
        novas = disponiveis["escalando"] + disponiveis["rodando"]
        motivos.append(u"acabou o estoque de ofertas novas: " + ((u"a coleta da Biblioteca só trouxe %d com anúncio no ar ainda não avaliadas (as outras entraram em lotes anteriores)" % novas)
                       if novas else u"todas as ofertas com anúncio no ar que a coleta trouxe já entraram em lotes anteriores"))
        if not problemas: motivos.append(u"a coleta está em dia: ela é que não trouxe oferta nova suficiente. Se repetir, amplie as palavras-chave (GARIMPO_KEYWORDS) ou o teto de dias (GARIMPO_MAX_DIAS)")
    return txt + u"".join(u"\n- " + m for m in motivos + problemas)


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv
    dry, sem_coleta, completar = "--dry" in argv, "--sem-coleta" in argv, "--completar" in argv
    fonte = argv[argv.index("--fonte") + 1] if "--fonte" in argv and len(argv) > argv.index("--fonte") + 1 else "meta"
    alvo, problemas = sum(COTAS.values()), []
    # --dry não mexe em NADA, nem na fonte: ele mostra a escolha a partir do payload já gravado.
    if not sem_coleta and not dry:
        erro = atualizar_fonte(fonte)
        if erro: problemas.append(u"não consegui coletar na Biblioteca de Anúncios (usei o payload que já estava no servidor): " + erro)
    esc = carregar()
    velho = aviso_velho(data_fonte(esc))
    if velho: problemas.append(velho); print(u"AVISO: " + velho, file=sys.stderr)
    lote = time.strftime("%Y-%m-%d"); ja = lote_existente(lote)
    # 2ª rodada do dia (reboot + timer Persistent, rodada à mão): recomeçava no 01 e sobrescrevia o _lote.json
    if len(ja) >= alvo:
        print(u"lote %s já está completo (%d concepções): nada feito" % (lote, len(ja))); return
    if ja and not completar:
        print(u"lote %s já existe com %d concepções: nada feito. Para completar até %d: selecionar.py --completar" % (lote, len(ja), alvo)); return
    avaliadas = json.load(io.open(AVALIADAS, encoding="utf-8")) if os.path.exists(AVALIADAS) else {}
    escolha, disponiveis = escolher(esc, avaliadas)
    escolha = escolha[:alvo - len(ja)]
    n0 = proximo_numero(lote, ja)
    print(u"lote %s: %d concepções%s (disponíveis ainda não avaliadas: %s)" % (lote, len(escolha), (u" a mais (já tinha %d)" % len(ja)) if ja else u"", disponiveis))
    for i, c in enumerate(escolha, n0):
        print(u"  %2d %-9s %3s  %s" % (i, c["status"], c["score"], c["url"]))
    aviso = mensagem(lote, escolha, disponiveis, problemas, len(ja))
    if dry: print(u"(dry) aviso do Telegram:\n" + aviso); return
    ids, i = [], n0
    for c in escolha:
        while True:   # nunca reaproveita número de ticket ou pasta que já existe
            sub = "%02d-%s" % (i, slug(c["titulo"] or c["dominio"])); i += 1
            id_, oferta = "%s-%s" % (lote, sub), os.path.join("GARIMPO", lote, sub)
            arq = os.path.join(config.FILA_DIR, id_ + ".json")
            if not os.path.exists(arq) and not os.path.exists(os.path.join(config.OFERTAS_DIR, oferta)): break
        # o poster vem em base64 no payload: vira arquivo na pasta da concepção e o ticket fica leve
        c["anuncios"] = anuncios.gravar(os.path.join(config.OFERTAS_DIR, oferta), c["anuncios"])
        c["anuncios_txt"] = anuncios.markdown(c["anuncios"])
        t = {"id": id_, "oferta": oferta,
             "fluxo": FLUXO, "prioridade": 4, "lote": lote, "entrada": c, "estado": "pendente", "passo": 0}
        with io.open(arq, "x", encoding="utf-8") as f:
            f.write(json.dumps(t, ensure_ascii=False, indent=1))
        avaliadas[norm(c["url"])] = {"lote": lote, "id": id_}
        ids.append(id_)
    if ids:   # sem nenhuma concepção não cria lote vazio no painel
        pasta_estado()
        json.dump(avaliadas, io.open(AVALIADAS, "w", encoding="utf-8"), ensure_ascii=False, indent=0)
        pl = os.path.join(DADOS, lote); os.makedirs(pl, exist_ok=True)
        arq, agora = os.path.join(pl, "_lote.json"), time.strftime("%Y-%m-%d %H:%M")
        info = _ler_json(arq); info.update(lote=lote, ids=list(dict.fromkeys((info.get("ids") or []) + ja + ids)))
        info.setdefault("criado", agora)
        if ja: info["completado"] = agora; info.pop("resumo_enviado", None)   # o resumo sai de novo quando as novas terminarem
        with io.open(arq, "w", encoding="utf-8") as f: f.write(json.dumps(info, ensure_ascii=False, indent=1))
    telegram.avisar(aviso)


if __name__ == "__main__":
    try: main()
    except Exception as ex:
        telegram.avisar(u"Garimpo %s falhou: %s (detalhes em logs/garimpo.out)" % (time.strftime("%Y-%m-%d"), str(ex)[:300]))
        notificacoes.notificar(u"Erro no garimpo de %s" % time.strftime("%d/%m"), str(ex)[:300], u"/garimpo", tipo="erro"); raise
