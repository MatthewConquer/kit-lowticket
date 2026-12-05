# -*- coding: utf-8 -*-
"""Laboratório de criativos (lateralizações): biblioteca de blocos, mesa de mistura e matriz de combinações.

Bloco = HOOK, BODY ou CTA de um criativo (copy-estrutura.txt + tempos da transcrição) ou um bloco solto escrito à mão
(Criativos/_biblioteca.json). Id de bloco: "c:<pasta do criativo>:<tipo>" ou "s:<id do solto>".

Mistura = hook + body + cta escolhidos:
  corte rápido        recorta os trechos dos final.mp4 prontos e emenda (segundos; sem narração nova)
  produção completa   copy montada com os rótulos vai ao fluxo normal (narração nova), com a configuração herdada do
                      criativo do hook ou de um preset
Matriz = conjuntos de hooks x bodies x ctas x presets -> até MAX_LOTE criativos de uma vez, cada um com a linhagem.
"""
import difflib, io, itertools, json, os, random, re, shutil, subprocess, sys, threading, time, unicodedata

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from construcao import criativos as C, formatos as F

TIPOS = ("hook", "body", "cta")
ROTULO = {"hook": "HOOK", "body": "BODY", "cta": "CTA"}
ESTADOS = ("novo", "testado", "vencedor", "descartado")
PAD = 0.06   # folga (s) nos cortes, para não comer o início/fim de uma palavra


def _bib(oferta_dir): return os.path.join(C.raiz(oferta_dir), "_biblioteca.json")
def _ler_bib(oferta_dir): return C._json(_bib(oferta_dir), {}) or {}
def _salvar_bib(oferta_dir, d): os.makedirs(C.raiz(oferta_dir), exist_ok=True); C._salvar(_bib(oferta_dir), d)


def _palavras(t): return re.findall(u"[\\w'’-]+", t or "", re.U)


# ---------- blocos de um criativo ----------
def secoes(cd):
    """{hook, body, cta} em texto, pelos rótulos da copy-estrutura; sem rótulos, hook = 1ª frase, cta = última, body = o meio."""
    est = C._ler(os.path.join(cd, "copy-estrutura.txt")).replace("\r\n", "\n")
    out = {}
    if est:
        partes = re.split(u"^\\W*(HOOK|BODY|CTA|GANCHO|CORPO|CHAMADA)\\W*$", est, flags=re.M | re.I)
        for i in range(1, len(partes) - 1, 2):
            k = {"gancho": "hook", "corpo": "body", "chamada": "cta"}.get(partes[i].lower(), partes[i].lower())
            txt = u" ".join(l.strip() for l in partes[i + 1].split("\n") if l.strip() and not l.strip().startswith("["))
            if k in TIPOS and txt: out[k] = txt
    if not out:
        copy = C._ler(os.path.join(cd, "copy.txt")).strip()
        frases = [f.strip() for f in re.split(u"(?<=[.!?])\\s+", copy) if f.strip()]
        if len(frases) >= 3: out = {"hook": frases[0], "body": u" ".join(frases[1:-1]), "cta": frases[-1]}
        elif len(frases) == 2: out = {"hook": frases[0], "body": frases[1]}
        elif frases: out = {"hook": frases[0]}
    return out


def _norm(w):
    w = unicodedata.normalize("NFD", (w or "").lower()); w = u"".join(c for c in w if unicodedata.category(c) != "Mn")
    return re.sub(u"[^\\w]", u"", w)


def _alinhar(copia, transc):
    """Índice na transcrição de cada palavra da copy (casamento por sequência; palavras sem par herdam a vizinha)."""
    a, b = [_norm(w) for w in copia], [_norm(w) for w in transc]
    mapa = [None] * len(a)
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal":
            for k in range(i2 - i1): mapa[i1 + k] = j1 + k
        elif tag == "replace":
            # trechos trocados (ex.: "3 mil" x "3.000"): espalha proporcionalmente
            for k in range(i2 - i1): mapa[i1 + k] = min(j2 - 1, j1 + int(k * (j2 - j1) / float(max(1, i2 - i1))))
    ultimo = None
    for i in range(len(mapa)):
        if mapa[i] is None: mapa[i] = ultimo
        else: ultimo = mapa[i]
    prox = None
    for i in range(len(mapa) - 1, -1, -1):
        if mapa[i] is None: mapa[i] = prox
        else: prox = mapa[i]
    return mapa


def tempos(cd, sec):
    """[de, ate] de cada bloco na narração final: as palavras da copy são casadas com as da transcrição (difflib),
    então o corte cai na palavra certa mesmo quando o transcritor junta ou separa palavras."""
    tr = C._json(os.path.join(cd, "transcricao.json"), {}) or {}
    ws = [w for s in tr.get("segments", []) for w in s.get("words", [])]
    ordem = [t for t in TIPOS if t in sec]
    if not ws or not ordem: return {}
    copia = []; faixas = {}
    for t in ordem:
        pal = _palavras(sec[t]); faixas[t] = (len(copia), len(copia) + len(pal)); copia += pal
    mapa = _alinhar(copia, [w["word"] for w in ws])
    out = {}
    for i, t in enumerate(ordem):
        i1, i2 = faixas[t]
        if i2 <= i1: continue
        j1 = mapa[i1] if mapa[i1] is not None else 0; j2 = mapa[i2 - 1] if mapa[i2 - 1] is not None else len(ws) - 1
        if i == len(ordem) - 1: j2 = len(ws) - 1
        de = 0.0 if i == 0 else float(ws[j1]["start"]); ate = float(ws[j2]["end"])
        out[t] = [round(max(0.0, de - PAD), 2), round(ate + PAD, 2)]
    return out


def blocos_do_criativo(oferta_dir, item):
    """Blocos de um item de C.listar(): [{id, tipo, texto, de, ate, pasta, criativo}]."""
    cd = os.path.join(oferta_dir, item["rel"]); sec = secoes(cd); tp = tempos(cd, sec)
    fmt = (item.get("formato") or {}).get("tipo") or "inteiro"
    return [{"id": "c:%s:%s" % (item["pasta"], t), "tipo": t, "texto": sec[t], "de": (tp.get(t) or [None, None])[0], "ate": (tp.get(t) or [None, None])[1],
             "pasta": item["pasta"], "criativo": item["nome"], "final": item["final"], "voz": item.get("voz_nome") or "", "formato": fmt, "legenda": item.get("legenda") or "padrao"}
            for t in TIPOS if t in sec]


def biblioteca(oferta_dir):
    """Todos os blocos da oferta: dos criativos (com vídeo) e os soltos. Devolve (lista de criativos com blocos, soltos, etiquetas)."""
    itens = [i for i in C.listar(oferta_dir) if not (C._json(os.path.join(oferta_dir, i["rel"], "meta.json"), {}) or {}).get("mistura") == "corte"]
    crs = [{"item": i, "blocos": blocos_do_criativo(oferta_dir, i)} for i in itens]
    b = _ler_bib(oferta_dir)
    soltos = [dict(s, id="s:" + s["id"]) for s in b.get("soltos") or []]
    return crs, soltos, b.get("etiquetas") or {}


def bloco(oferta_dir, bid):
    """Resolve um id de bloco para {tipo, texto, de, ate, pasta}."""
    if bid.startswith("s:"):
        for s in _ler_bib(oferta_dir).get("soltos") or []:
            if s["id"] == bid[2:]: return dict(s, id=bid, pasta=None)
        return None
    m = re.match(r"^c:(.+):(hook|body|cta)$", bid)
    if not m: return None
    for i in C.listar(oferta_dir):
        if i["pasta"] == m.group(1):
            for x in blocos_do_criativo(oferta_dir, i):
                if x["tipo"] == m.group(2): return x
    return None


# ---------- blocos soltos e etiquetas ----------
def adicionar_solto(oferta_dir, tipo, texto, nota="", um_por_linha=False):
    """Um bloco, ou vários (um por linha) quando um_por_linha. Devolve ([ids], erro)."""
    tipo = tipo if tipo in TIPOS else "hook"
    textos = [l.strip() for l in (texto or "").replace("\r\n", "\n").split("\n") if l.strip()] if um_por_linha else [(texto or "").strip()]
    textos = [t for t in textos if len(t) >= 5]
    if not textos: return [], u"texto curto demais"
    d = _ler_bib(oferta_dir); ss = d.setdefault("soltos", []); ids = []
    for i, t in enumerate(textos):
        sid = "%s-%d" % (tipo, (int(time.time() * 1000) + i) % 100000000)
        ss.append({"id": sid, "tipo": tipo, "texto": t, "nota": (nota or "").strip(), "criado": time.strftime("%Y-%m-%d %H:%M")}); ids.append(sid)
    _salvar_bib(oferta_dir, d); return ids, None


def remover_solto(oferta_dir, sid):
    d = _ler_bib(oferta_dir); antes = len(d.get("soltos") or [])
    d["soltos"] = [s for s in d.get("soltos") or [] if s["id"] != sid]
    if len(d["soltos"]) == antes: return u"bloco não encontrado"
    _salvar_bib(oferta_dir, d); return None


def etiquetar(oferta_dir, bid, estado=None, nota=None):
    d = _ler_bib(oferta_dir); et = d.setdefault("etiquetas", {}).setdefault(bid, {})
    if estado in ESTADOS: et["estado"] = estado
    if nota is not None: et["nota"] = nota.strip()
    _salvar_bib(oferta_dir, d)


# ---------- mesa ----------
def copy_montada(bs):
    """Copy com rótulos a partir dos blocos escolhidos (dict tipo -> bloco)."""
    return u"\n\n".join(u"%s\n%s" % (ROTULO[t], bs[t]["texto"]) for t in TIPOS if bs.get(t)) + u"\n"


def linhagem(bs):
    return u" + ".join(u"%s do %s" % (t, (bs[t].get("criativo") or bs[t].get("pasta") or u"bloco solto")) for t in TIPOS if bs.get(t))


def _proxima_pasta(oferta_dir, slug):
    r = C.raiz(oferta_dir); os.makedirs(r, exist_ok=True)
    n = 1 + sum(1 for d in os.listdir(r) if re.match(r"^\d{2}-", d) and os.path.isdir(os.path.join(r, d)))
    return "%02d-%s" % (n, C.slug(slug))


def corte_rapido(oferta_dir, bs, nome=""):
    """Emenda os trechos dos vídeos prontos em segundo plano: cria a pasta com meta (estado 'cortando') e devolve na
    hora; o ffmpeg roda numa thread e ao fim o estado vira 'pronto' (ou 'erro', com o motivo no meta)."""
    ff = C.ffmpeg_cmd(); partes = []
    for t in TIPOS:
        b = bs.get(t)
        if not b: continue
        if not b.get("pasta") or b.get("de") is None: return None, u"o %s escolhido não tem vídeo pronto (bloco solto ou criativo sem transcrição)" % t
        mp4 = os.path.join(C.raiz(oferta_dir), b["pasta"], "final.mp4")
        if not os.path.exists(mp4): return None, u"o criativo %s ainda não tem final.mp4" % b["pasta"]
        partes.append((mp4, float(b["de"]), float(b["ate"])))
    if not partes: return None, u"escolha pelo menos um bloco"
    pasta = _proxima_pasta(oferta_dir, nome or ("mix " + linhagem(bs))); p = os.path.join(C.raiz(oferta_dir), pasta); os.makedirs(p)
    copy = copy_montada(bs)
    io.open(os.path.join(p, "copy-estrutura.txt"), "w", encoding="utf-8").write(copy)
    io.open(os.path.join(p, "copy.txt"), "w", encoding="utf-8").write(C.normalizar_copy(copy) + u"\n")
    origem = bs.get("hook") or bs.get("body") or bs.get("cta")
    meta_h = (C._json(os.path.join(C.raiz(oferta_dir), origem["pasta"], "meta.json"), {}) or {}) if origem.get("pasta") else {}
    C._salvar(os.path.join(p, "meta.json"), {"nome": nome or (u"mix: " + linhagem(bs)), "voz": meta_h.get("voz"), "voz_nome": meta_h.get("voz_nome"), "velocidade": meta_h.get("velocidade", 1.0),
                                             "idioma": meta_h.get("idioma", "pt"), "legenda": meta_h.get("legenda", "padrao"), "formato": {"tipo": "inteiro"}, "elementos": {},
                                             "mistura": "corte", "estado": "cortando", "origem": {t: bs[t]["id"] for t in TIPOS if bs.get(t)}, "linhagem": linhagem(bs),
                                             "criado": time.strftime("%Y-%m-%d %H:%M"), "ticket": None, "revisoes": []})
    def cortar():
        mp = os.path.join(p, "meta.json"); trab = os.path.join(p, "_corte"); os.makedirs(trab, exist_ok=True); clipes = []
        try:
            for i, (mp4, de, ate) in enumerate(partes):
                c = os.path.join(trab, "parte_%d.mp4" % i)
                subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-ss", "%.2f" % de, "-i", mp4, "-t", "%.2f" % max(0.3, ate - de),
                                "-vf", "scale=1080:1920,fps=30,setsar=1", "-af", "aresample=44100", "-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
                                "-c:a", "aac", "-b:a", "192k", "-ar", "44100", "-ac", "2", c], check=True, capture_output=True)
                clipes.append(c)
            lista = os.path.join(trab, "lista.txt"); io.open(lista, "w", encoding="utf-8").write(u"".join(u"file '%s'\n" % x.replace("'", "'\\''") for x in clipes))
            subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", lista, "-c", "copy", "-movflags", "+faststart", os.path.join(p, "final.mp4")], check=True, capture_output=True)
            m = C._json(mp, {}) or {}; m["estado"] = "pronto"; C._salvar(mp, m)
        except Exception as ex:
            m = C._json(mp, {}) or {}; m["estado"] = "erro"; m["erro"] = str(ex)[-300:]; C._salvar(mp, m)
        finally:
            shutil.rmtree(trab, ignore_errors=True)
    threading.Thread(target=cortar, daemon=True).start()
    return pasta, None


def _config(oferta_dir, bs, preset_campos=None):
    """Configuração do criativo novo: do preset (campos crus do formulário) ou herdada do criativo do hook."""
    if preset_campos:
        form = {k: [v] for k, v in preset_campos.items()}
        fmt, el = F.opcoes_do_form(form)
        from painel.servidor import _opts_legenda
        return {"voz": preset_campos.get("voz") or None, "velocidade": preset_campos.get("velocidade") or 1.0, "legenda": preset_campos.get("legenda") or "padrao",
                "legenda_opts": _opts_legenda(form), "formato": fmt, "elementos": el, "hook_take": ""}
    origem = next((bs[t] for t in TIPOS if bs.get(t) and bs[t].get("pasta")), None)
    m = (C._json(os.path.join(C.raiz(oferta_dir), origem["pasta"], "meta.json"), {}) or {}) if origem else {}
    return {"voz": m.get("voz"), "velocidade": m.get("velocidade", 1.0), "legenda": m.get("legenda", "padrao"), "legenda_opts": m.get("legenda_opts") or {},
            "formato": m.get("formato") or {"tipo": "inteiro"}, "elementos": m.get("elementos") or {}, "hook_take": m.get("hook_take", "")}


def producao_completa(oferta_dir, ticket_constr, bs, nome="", preset_campos=None):
    """A copy montada entra no fluxo normal (narração nova). Devolve (tid, erro)."""
    if not bs.get("hook") and not bs.get("body"): return None, u"escolha pelo menos hook e body"
    cfg = _config(oferta_dir, bs, preset_campos)
    tid, erro = C.criar(oferta_dir, ticket_constr, nome or (u"mix: " + linhagem(bs)), copy_montada(bs), cfg["voz"], cfg["velocidade"], cfg["hook_take"], cfg["legenda"], cfg["legenda_opts"], cfg["formato"], cfg["elementos"])
    if erro: return None, erro
    # anota a linhagem no meta do criativo novo
    for i in C.listar(oferta_dir):
        if (C._json(os.path.join(oferta_dir, i["rel"], "meta.json"), {}) or {}).get("ticket") == tid:
            p = os.path.join(oferta_dir, i["rel"], "meta.json"); m = C._json(p, {}) or {}
            m.update({"mistura": "completa", "origem": {t: bs[t]["id"] for t in TIPOS if bs.get(t)}, "linhagem": linhagem(bs), "preset": (preset_campos or {}).get("_nome")}); C._salvar(p, m)
    return tid, None


# ---------- misturas feitas ----------
def misturas(oferta_dir):
    """Criativos que nasceram no laboratório, com estado: corte (cortando/pronto/erro) ou produção (ticket)."""
    tks = C.tickets_criativos(oferta_dir); out = []
    for i in C.listar(oferta_dir):
        if not i.get("mistura"): continue
        m = C._json(os.path.join(oferta_dir, i["rel"], "meta.json"), {}) or {}
        if i["mistura"] == "corte": estado = m.get("estado") or ("pronto" if i["final"] else "cortando")
        else:
            ts = sorted(tks.get(i["rel"], []), key=lambda x: x["id"]); t = ts[-1] if ts else None
            estado = {"concluido": "pronta", "falhou": "falhou", "em_andamento": "produzindo", "pendente": "na fila"}.get((t or {}).get("estado"), "pronta" if i["final"] else "na fila")
        out.append({"pasta": i["pasta"], "rel": i["rel"], "nome": i["nome"], "mistura": i["mistura"], "linhagem": i.get("linhagem") or "", "estado": estado,
                    "final": i["final"], "erro": m.get("erro"), "origem": m.get("origem") or {}, "preset": m.get("preset"), "criado": i.get("criado", "")})
    return out


# ---------- matriz ----------
def combinacoes(hooks, bodies, ctas, presets):
    """Produto cartesiano na ordem hooks > bodies > ctas > presets (a mesma ordem da prévia no painel)."""
    combos = list(itertools.product(hooks or [None], bodies or [None], ctas or [None], presets or [None]))
    return [c for c in combos if c[0] or c[1]]


def gerar_matriz(oferta_dir, ticket_constr, hooks, bodies, ctas, presets, pular=()):
    """Cria um criativo por combinação, menos as de índice em `pular` (desmarcadas na prévia). presets = [(nome, campos)]
    ou [] (herda do hook). Acima de MAX_LOTE não gera nada e devolve o erro. Devolve (tids, erros, total)."""
    combos = [c for i, c in enumerate(combinacoes(hooks, bodies, ctas, presets or [])) if i not in set(pular)]
    if len(combos) > C.MAX_LOTE: return [], [u"%d combinações passam do teto de %d: desmarque algumas na prévia" % (len(combos), C.MAX_LOTE)], len(combos)
    tids, erros = [], []
    for h, b, c, pr in combos:
        bs = {}
        for t, bid in (("hook", h), ("body", b), ("cta", c)):
            if bid:
                x = bloco(oferta_dir, bid)
                if x: bs[t] = x
        if not bs: continue
        campos = dict(pr[1], _nome=pr[0]) if pr else None
        tid, erro = producao_completa(oferta_dir, ticket_constr, bs, "", campos)
        if erro: erros.append(erro)
        else: tids.append(tid)
    return tids, erros, len(combos)
