# -*- coding: utf-8 -*-
"""Fase 4 da oferta: criativos de vídeo (skill criativo-video-perfeito rodando no servidor).

Pasta <oferta>/Criativos/:
  takes/                 os vídeos do operador (link do Drive puxado por rclone, ou upload pelo painel)
  takes/_inventario/     takes.json, quadros/, folha-contato.jpg (folha_contato.py da skill)
  NN-<slug>/             um criativo: copy.txt, meta.json, narracao*.{mp3,wav}, transcricao.json, timeline.json,
                         chaves.txt, legendas.ass, final.mp4, _qa.md, quadros/ (versões anteriores: final-vK.mp4)
Cada criativo produzido é um ticket criat-<slug da construção>-NN (fluxo produzir-criativos); cada revisão
pontual (troca de take num trecho) é um ticket criat-...-NN-rK (fluxo revisar-criativo).
"""
import datetime
import hashlib
import io, json, math, os, re, shutil, subprocess, sys, threading, time, unicodedata

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from motor import config
from construcao import idiomas as I

SKILL = os.path.join(config.SKILLS_DIR, "criativo-video-perfeito")
SCRIPTS = os.path.join(SKILL, "scripts")
# VAZIO de proposito: id de voz e recurso de UMA conta do ElevenLabs, e chumbar o de alguem
# faz a narracao de TODO criativo falhar na conta de quem instalou, sem a doc avisar.
# Vazio, o passo usa a primeira voz da conta (ver `vozes()` abaixo); quem quiser outra poe o
# id dela em VOZ_PADRAO ou no `voz` do meta do criativo.
VOZ_PADRAO = ""
EXT_VIDEO = (".mp4", ".mov", ".m4v", ".mkv", ".webm", ".avi")


def ffmpeg_cmd(): return shutil.which("ffmpeg") or "ffmpeg"
def raiz(oferta_dir): return os.path.join(oferta_dir, "Criativos")
def takes_dir(oferta_dir): return os.path.join(raiz(oferta_dir), "takes")
def inventario_dir(oferta_dir): return os.path.join(takes_dir(oferta_dir), "_inventario")


def slug(s, n=40):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-zA-Z0-9]+", "-", s).strip("-").lower()
    return (s or "criativo")[:n].rstrip("-")


def _json(p, padrao=None):
    try:
        with io.open(p, encoding="utf-8") as f: return json.load(f)
    except Exception: return padrao


def _salvar(p, d):
    with io.open(p, "w", encoding="utf-8") as f: f.write(json.dumps(d, ensure_ascii=False, indent=1))


# ---------- takes ----------
def id_drive(link):
    """ID da pasta a partir do link do Google Drive (folders/<id>, id=<id>, ou o próprio id)."""
    link = (link or "").strip()
    m = re.search(r"/folders/([A-Za-z0-9_-]{10,})", link) or re.search(r"[?&]id=([A-Za-z0-9_-]{10,})", link)
    if m: return m.group(1)
    return link if re.match(r"^[A-Za-z0-9_-]{10,}$", link) else None


def _videos(td):
    out = []
    if not os.path.isdir(td): return out
    for r, ds, fs in os.walk(td):
        ds[:] = [d for d in ds if not d.startswith("_")]
        for f in sorted(fs):
            if f.lower().endswith(EXT_VIDEO): out.append(os.path.relpath(os.path.join(r, f), td).replace("\\", "/"))
    return out


def takes(oferta_dir):
    """Inventário atual (takes.json) dos vídeos que ainda existem, mais os que chegaram depois (sem duração nem quadros)."""
    inv = {t["path"]: t for t in (_json(os.path.join(inventario_dir(oferta_dir), "takes.json")) or {}).get("takes", [])}
    return [inv.get(rel) or {"path": rel, "duracao": 0, "quadros": [], "hdr": False} for rel in _videos(takes_dir(oferta_dir))]


def inventariado(oferta_dir):
    """Verdadeiro quando todos os vídeos da pasta estão no takes.json."""
    inv = set(t["path"] for t in (_json(os.path.join(inventario_dir(oferta_dir), "takes.json")) or {}).get("takes", []))
    return bool(inv) and set(_videos(takes_dir(oferta_dir))) <= inv


def _log_takes(oferta_dir): return os.path.join(takes_dir(oferta_dir), "_puxar.log")


def estado_puxada(oferta_dir):
    """{'rodando': bool, 'log': últimas linhas} do rclone / inventário em andamento."""
    p = _log_takes(oferta_dir)
    if not os.path.exists(p): return {"rodando": False, "log": ""}
    with io.open(p, encoding="utf-8", errors="replace") as f: txt = f.read()
    return {"rodando": not txt.rstrip().endswith("[fim]"), "log": txt[-1500:]}


def _rodar_log(cmd, log, cwd=None):
    with io.open(log, "a", encoding="utf-8") as f:
        f.write(u"\n$ %s\n" % u" ".join(cmd)); f.flush()
        p = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT, cwd=cwd, text=True, encoding="utf-8", errors="replace")
    return p.returncode


def inventariar(oferta_dir, log=None):
    """Roda o folha_contato.py da skill sobre a pasta de takes (retomável: refaz tudo, é rápido)."""
    td = takes_dir(oferta_dir); os.makedirs(td, exist_ok=True)
    cmd = [sys.executable, os.path.join(SCRIPTS, "folha_contato.py"), td, "--saida", inventario_dir(oferta_dir)]
    if log: return _rodar_log(cmd, log)
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if p.returncode: raise RuntimeError((p.stderr or p.stdout)[-800:])
    return 0


def puxar_drive(oferta_dir, link, em_thread=True):
    """rclone copy da pasta do Drive para takes/ (só vídeo), depois inventário. Em thread: acompanhe por estado_puxada()."""
    fid = id_drive(link)
    if not fid: return u"link do Drive inválido: precisa ser o link de uma pasta (drive.google.com/drive/folders/...)"
    if not shutil.which("rclone"): return u"rclone não está instalado no servidor"
    td = takes_dir(oferta_dir); os.makedirs(td, exist_ok=True); log = _log_takes(oferta_dir)
    io.open(log, "w", encoding="utf-8").write(u"[%s] puxando a pasta %s do Drive\n" % (time.strftime("%H:%M:%S"), fid))
    _salvar(os.path.join(td, "_origem.json"), {"drive": link, "id": fid, "quando": time.strftime("%Y-%m-%d %H:%M")})
    def trabalho():
        rc = _rodar_log(["rclone", "copy", "drive:", td, "--drive-root-folder-id", fid, "--include", "*.{mp4,MP4,mov,MOV,m4v,M4V,mkv,MKV,webm,WEBM,avi,AVI}",
                         "--transfers", "2", "--stats", "30s", "--stats-one-line", "-v"], log)
        with io.open(log, "a", encoding="utf-8") as f: f.write(u"[rclone terminou rc=%s]\n" % rc)
        inventariar(oferta_dir, log)
        with io.open(log, "a", encoding="utf-8") as f: f.write(u"[fim]\n")
    if em_thread: threading.Thread(target=trabalho, daemon=True).start()
    else: trabalho()
    return None


def receber_upload(oferta_dir, nome, dados):
    """Grava um take enviado pelo painel. Devolve o caminho relativo ou uma mensagem de erro."""
    nome = os.path.basename(nome or "").replace("\\", "/")
    if not nome.lower().endswith(EXT_VIDEO): return None, u"%s: não é vídeo (%s)" % (nome, ", ".join(EXT_VIDEO))
    td = takes_dir(oferta_dir); os.makedirs(td, exist_ok=True)
    nome = slug(nome.rsplit(".", 1)[0], 60) + "." + nome.rsplit(".", 1)[1].lower()
    p = os.path.join(td, nome)
    if os.path.exists(p): return None, u"%s já existe" % nome
    open(p, "wb").write(dados)
    return nome, None


def remover_take(oferta_dir, rel):
    p = os.path.realpath(os.path.join(takes_dir(oferta_dir), rel)); base = os.path.realpath(takes_dir(oferta_dir))
    if not p.startswith(base + os.sep) or not os.path.isfile(p): return u"take não encontrado"
    os.remove(p); return None


# ---------- vozes (ElevenLabs) ----------
VOZES = os.path.join(RAIZ, "painel", "dados", "_vozes.json")


def vozes():
    """Vozes registradas pelo operador: [{id, nome}]. A primeira é a padrão."""
    return _json(VOZES, []) or []


def nome_voz(vid):
    for v in vozes():
        if v["id"] == vid: return v["nome"]
    return vid


PREVIEWS = os.path.join(RAIZ, "painel", "dados", "vozes")
FRASE_PREVIEW = u"Você ainda estuda por apostila solta? Os mais de cem guias visuais mostram o caminho em uma página. Baixe agora."


def preview_voz(vid):
    """Caminho do mp3 de amostra da voz (painel/dados/vozes/<id>.mp3), ou None."""
    p = os.path.join(PREVIEWS, vid + ".mp3")
    return p if os.path.exists(p) and os.path.getsize(p) > 0 else None


def _baixar_preview(vid, info, k):
    """Amostra da voz: o preview_url da biblioteca quando existe; senão uma frase curta gerada com a própria voz (poucos caracteres)."""
    import urllib.request
    os.makedirs(PREVIEWS, exist_ok=True); p = os.path.join(PREVIEWS, vid + ".mp3")
    url = info.get("preview_url")
    if url:
        try:
            open(p, "wb").write(urllib.request.urlopen(url, timeout=60).read()); return p
        except Exception: pass
    sys.path.insert(0, SCRIPTS)
    try:
        import gerar_narracao as G
        G.gerar(FRASE_PREVIEW, p, voz=vid); return p
    except SystemExit as ex:
        print(u"preview da voz %s: %s" % (vid, ex)); return None


def adicionar_voz(vid):
    """Consulta o nome da voz no ElevenLabs, baixa (ou gera) a amostra e registra. Devolve (nome, erro)."""
    import urllib.request
    vid = (vid or "").strip()
    if not re.match(r"^[A-Za-z0-9]{10,40}$", vid): return None, u"ID de voz inválido (é o código de 20 letras e números da voz no ElevenLabs)"
    k = (os.environ.get("ELEVENLABS_API_KEY") or "").strip()
    if not k: return None, u"ELEVENLABS_API_KEY não está no agentes.env"
    try:
        r = urllib.request.Request("https://api.elevenlabs.io/v1/voices/" + vid, headers={"xi-api-key": k})
        info = json.loads(urllib.request.urlopen(r, timeout=30).read().decode("utf-8")); nome = info.get("name") or vid
    except urllib.error.HTTPError as ex:
        if ex.code in (400, 404): return None, u"o ElevenLabs não achou a voz %s nesta conta (adicione-a à sua biblioteca antes)" % vid
        return None, u"ElevenLabs respondeu %s" % ex.code
    except Exception as ex:
        return None, u"não consegui falar com o ElevenLabs: %s" % ex
    if not preview_voz(vid): _baixar_preview(vid, info, k)
    vs = [v for v in vozes() if v["id"] != vid] + [{"id": vid, "nome": nome}]
    os.makedirs(os.path.dirname(VOZES), exist_ok=True); _salvar(VOZES, vs)
    return nome, None


def remover_voz(vid):
    _salvar(VOZES, [v for v in vozes() if v["id"] != vid]); return None


def tornar_padrao(vid):
    vs = vozes(); alvo = [v for v in vs if v["id"] == vid]
    if alvo: _salvar(VOZES, alvo + [v for v in vs if v["id"] != vid])
    return None


def voz_padrao():
    vs = vozes(); return vs[0]["id"] if vs else VOZ_PADRAO


# ---------- criativos ----------
def listar(oferta_dir):
    """Um item por criativo: pasta, meta, o que já existe (timeline, final, qa), versões anteriores."""
    r = raiz(oferta_dir); out = []
    if not os.path.isdir(r): return out
    for d in sorted(os.listdir(r)):
        p = os.path.join(r, d)
        if not os.path.isdir(p) or not re.match(r"^\d{2}-", d): continue
        meta = _json(os.path.join(p, "meta.json"), {}) or {}
        tl = _json(os.path.join(p, "timeline.json"))
        qa = _json(os.path.join(p, "_qa.json"))
        item = {"pasta": d, "rel": "Criativos/" + d, "nome": meta.get("nome") or d, "voz": meta.get("voz", VOZ_PADRAO), "voz_nome": meta.get("voz_nome") or nome_voz(meta.get("voz", VOZ_PADRAO)),
                "velocidade": float(meta.get("velocidade") or 1.0), "idioma": meta.get("idioma", "pt"), "hook_take": meta.get("hook_take", ""), "legenda": meta.get("legenda", "padrao"), "legenda_opts": meta.get("legenda_opts") or {}, "formato": meta.get("formato") or {"tipo": "inteiro"}, "elementos": meta.get("elementos") or {}, "linhagem": meta.get("linhagem") or "", "mistura": meta.get("mistura") or "", "ticket": meta.get("ticket"), "modo_copy": meta.get("modo_copy") or "manual",
                "revisoes": meta.get("revisoes") or [], "copy": _ler(os.path.join(p, "copy.txt")),
                "final": os.path.exists(os.path.join(p, "final.mp4")), "timeline": tl, "qa": qa, "qa_md": _ler(os.path.join(p, "_qa.md")),
                "transcricao": _json(os.path.join(p, "transcricao.json")),
                "versoes": sorted(f for f in os.listdir(p) if re.match(r"^final-v\d+\.mp4$", f)),
                "criado": meta.get("criado", "")}
        out.append(item)
    return out


def _ler(p):
    try:
        with io.open(p, encoding="utf-8-sig") as f: return f.read()
    except Exception: return u""


ROTULOS = (u"HOOK|BODY|CTA|GANCHO|CORPO|ABERTURA|FECHAMENTO|OFERTA|PROVA|PROBLEMA|SOLU[ÇC][ÃA]O|TRANSI[ÇC][ÃA]O|BENEF[ÍI]CIOS?|CHAMADA|MECANISMO|"
           u"PROMESSA|DOR|DESEJO|AGITA[ÇC][ÃA]O|INTRO|OUTRO|MEIO|FIM|PARTE|BLOCO|CENA|TAKE")
_RX_ROTULO = re.compile(u"^\\W*(?:%s)(?:\\s*(?:\\d+|[IVX]+|final|inicial|principal|secund[áa]rio))?\\W*$" % ROTULOS, re.I | re.U)
_RX_PREFIXO = re.compile(u"^\\W*(?:%s)(?:\\s*(?:\\d+|[IVX]+))?\\s*[:\\-–—\\]\\)]+\\s*" % ROTULOS, re.I | re.U)


def sem_rotulos(copy):
    """Tira os marcadores de estrutura (HOOK, BODY, CTA e afins) que o operador escreve na copy: linha só com o
    rótulo some; rótulo no começo da linha ("CTA: Baixe agora") some e o texto fica."""
    out = []
    for l in (copy or "").replace("\r\n", "\n").split("\n"):
        t = l.strip()
        if not t: out.append(""); continue
        if _RX_ROTULO.match(t): continue
        if re.match(r"^\[.*\]$", t): continue   # nota de produção entre colchetes ("[Botón sugerido en Meta Ads: ...]")
        t = _RX_PREFIXO.sub("", t, count=1)
        if t: out.append(t)
    return "\n".join(out)


def idioma_da(ticket_constr, copy):
    """O idioma da narração (pt, es, fr, en): o `idioma` do ticket quando ele tem. Ticket antigo, sem o campo: 'es' para
    oferta LATAM (modo latam ou moeda USD), senão pela copy (¿ ¡ e palavras que só existem em espanhol); padrão 'pt'."""
    en = (ticket_constr or {}).get("entrada") or {}
    if (en.get("idioma") or "").lower() in I.CODIGOS: return I.de_entrada(en)
    if en.get("modo") == "latam" or en.get("moeda") == "USD": return "es"
    c = u" " + (copy or "").lower() + u" "
    if u"¿" in c or u"¡" in c: return "es"
    es = sum(c.count(u" %s " % w) for w in (u"el", u"los", u"las", u"con", u"para", u"tu", u"tus", u"si", u"esto", u"ahora", u"tienes", u"cada", u"sin", u"desde", u"hasta", u"y"))
    pt = sum(c.count(u" %s " % w) for w in (u"o", u"os", u"as", u"com", u"para", u"você", u"seu", u"sua", u"se", u"isso", u"agora", u"tem", u"cada", u"sem", u"até", u"e", u"não"))
    return "es" if es > pt + 2 else "pt"


# o "+80" falado, no idioma da copy (idioma fora da lista fica no português)
MAIS_DE = {"pt": u"mais de", "es": u"más de", "fr": u"plus de", "en": u"more than"}


def normalizar_copy(copy, idioma="pt"):
    """O que a skill manda normalizar antes de narrar: só símbolos sem leitura natural (+80 -> mais de 80, no idioma
    da copy), e os rótulos de estrutura, que não são falados. A copy.txt guardada é o texto falado, e é dela que
    saem narração e legendas, para as duas baterem."""
    c = sem_rotulos(copy).strip()
    c = re.sub(r"\+\s*(\d)", MAIS_DE.get(idioma, MAIS_DE["pt"]) + r" \1", c)
    c = re.sub(r"[ \t]+", " ", c)
    c = re.sub(r"\n{3,}", "\n\n", c)
    return c


# Sai do ambiente para a SUITE nao sujar o pacote: `painel/dados/` e pasta de estado, e uma
# rodada de teste que passasse por aqui deixava cinco PNG dentro da arvore -- a partir dai
# `check_kit.py --publicar` reprovava num pacote limpo, so porque alguem tinha testado.
# `rodar_testes.py` aponta esta variavel para o temporario da rodada, junto com TMPDIR.
PREVIEWS_LEG = os.environ.get("PREVIEWS_LEG") or os.path.join(RAIZ, "painel", "dados", "legendas")


def estilos_legenda():
    """[(id, nome)] dos modelos de legenda, na ordem do catálogo da skill (gerar_legendas.ESTILOS)."""
    sys.path.insert(0, SCRIPTS)
    try:
        import gerar_legendas as G
        return [(k, v["nome"]) for k, v in G.ESTILOS.items()]
    except Exception:
        return [("padrao", u"Padrão")]


LEGENDAS = tuple(k for k, _ in estilos_legenda())


def mostruario_legenda(estilo):
    """MP4 curto do modelo em movimento (gera na primeira vez). None se não conseguir."""
    if estilo not in LEGENDAS: return None
    p = os.path.join(PREVIEWS_LEG, estilo + ".mp4")
    if os.path.exists(p) and os.path.getsize(p) > 0: return p
    try: subprocess.run([sys.executable, os.path.join(SCRIPTS, "mostruario_legendas.py"), PREVIEWS_LEG, "--estilo", estilo], capture_output=True, timeout=300)
    except Exception: return None
    return p if os.path.exists(p) else None


def preview_legenda(estilo):
    """PNG de amostra do modelo (gera na primeira vez). None se não conseguir."""
    if estilo not in LEGENDAS: return None
    p = os.path.join(PREVIEWS_LEG, estilo + ".png")
    if os.path.exists(p) and os.path.getsize(p) > 0: return p
    try:
        subprocess.run([sys.executable, os.path.join(SCRIPTS, "preview_legendas.py"), PREVIEWS_LEG, "--estilo", estilo], capture_output=True, timeout=120)
    except Exception: return None
    return p if os.path.exists(p) else None


MAX_LOTE = 10


def separar_lote(texto):
    """Várias copies numa caixa só, separadas por uma linha com --- (ou ===). Se a primeira linha de um bloco começa com #,
    é o nome do criativo. Devolve [(nome, copy)]; um bloco só devolve uma entrada."""
    blocos = [b.strip() for b in re.split(r"(?m)^\s*(?:-{3,}|={3,})\s*$", (texto or "").replace("\r\n", "\n")) if b.strip()]
    out = []
    for b in blocos:
        nome = ""
        linhas = b.split("\n")
        if linhas and linhas[0].lstrip().startswith("#"):
            nome = linhas[0].lstrip("# ").strip(); b = "\n".join(linhas[1:]).strip()
        if b: out.append((nome, b))
    return out


def criar_lote(oferta_dir, ticket_constr, nome_base, texto, voz=None, velocidade=1.0, hook_take="", legenda="padrao", legenda_opts=None):
    """Cria um criativo por bloco do texto. Devolve ([tids], [erros])."""
    partes = separar_lote(texto)
    if not partes: return [], [u"a copy está vazia"]
    if len(partes) > MAX_LOTE: return [], [u"máximo de %d criativos por lote (vieram %d)" % (MAX_LOTE, len(partes))]
    tids, erros = [], []
    for i, (nome, copy) in enumerate(partes, 1):
        n = nome or (u"%s %d" % (nome_base, i) if nome_base and len(partes) > 1 else nome_base)
        tid, erro = criar(oferta_dir, ticket_constr, n, copy, voz, velocidade, hook_take, legenda, legenda_opts)
        if erro: erros.append(u"bloco %d: %s" % (i, erro))
        else: tids.append(tid)
    return tids, erros


def base_id(ticket_constr):
    """O pedaço do id da construção que vai no id do criativo: constr-x -> x; trad-fr-x -> fr-x (com o [7:] de antes,
    trad-fr-x e trad-en-x davam os dois criat--x-NN e o criativo em inglês gravava por cima do francês)."""
    i = ticket_constr["id"]; return i.split("-", 1)[1] if "-" in i else i


def criar(oferta_dir, ticket_constr, nome, copy, voz=None, velocidade=1.0, hook_take="", legenda="padrao", legenda_opts=None, formato=None, elementos=None, modo_copy="manual", ugc=""):
    """Cria a pasta do criativo e o ticket na fila. Devolve (id do ticket, erro)."""
    copy_original = copy; idioma = idioma_da(ticket_constr, normalizar_copy(copy)); copy = normalizar_copy(copy, idioma); voz = (voz or "").strip() or voz_padrao()
    try: velocidade = min(2.0, max(1.0, float(str(velocidade).replace(",", ".") or 1.0)))
    except ValueError: return None, u"velocidade inválida"
    if len(copy) < 20: return None, u"a copy está vazia ou curta demais"
    # criativo de UGC nao tem take nenhum: a boca vem do banco, nao da camera do operador
    if not ugc and not takes(oferta_dir): return None, u"não há takes ainda: puxe a pasta do Drive ou envie os vídeos antes"
    r = raiz(oferta_dir); os.makedirs(r, exist_ok=True)
    n = 1 + sum(1 for d in os.listdir(r) if re.match(r"^\d{2}-", d) and os.path.isdir(os.path.join(r, d)))
    pasta = "%02d-%s" % (n, slug(nome or copy[:40])); p = os.path.join(r, pasta); os.makedirs(p)
    tid = "criat-%s-%02d" % (base_id(ticket_constr), n)
    with io.open(os.path.join(p, "copy.txt"), "w", encoding="utf-8") as f: f.write(copy + u"\n")
    if (copy_original or "").strip() and copy_original.strip() != copy:
        with io.open(os.path.join(p, "copy-estrutura.txt"), "w", encoding="utf-8") as f: f.write(copy_original.strip() + u"\n")
    hook_take = hook_take if hook_take in [x["path"] for x in takes(oferta_dir)] else ""
    legenda = legenda if legenda in LEGENDAS else "padrao"
    _salvar(os.path.join(p, "meta.json"), {"nome": nome or pasta, "voz": voz, "voz_nome": nome_voz(voz), "velocidade": velocidade, "idioma": idioma,
                                           "hook_take": hook_take, "legenda": legenda, "legenda_opts": legenda_opts or {}, "formato": formato or {"tipo": "inteiro"}, "elementos": elementos or {},
                                           # De que modo veio a copy deste criativo: produto, storytelling ou manual.
                                           # Vem de um modo só, nunca dos dois, então é do criativo e não da oferta.
                                           "modo_copy": modo_copy or "manual", "ugc": ugc or "",
                                           "criado": time.strftime("%Y-%m-%d %H:%M"), "ticket": tid, "revisoes": []})
    entrada = dict(ticket_constr.get("entrada") or {}); entrada.update({"criativo": "Criativos/" + pasta, "criativo_nome": nome or pasta, "voz": voz,
                                                                      "hook_take": hook_take or u"(o agente escolhe)"})
    _salvar(os.path.join(config.FILA_DIR, tid + ".json"), {"id": tid, "oferta": ticket_constr["oferta"], "fluxo": ("produzir-ugc" if ugc else "produzir-criativos"), "prioridade": 3,
                                                         "entrada": entrada, "estado": "pendente", "passo": 0, "origem": ticket_constr["id"]})
    return tid, None


# O ponto de entrada que o sistema escolhe quando ninguem pediu um: 0,2 s para dentro do take.
INICIO_PADRAO = 0.2
# Quanto a janela (inicio + duracao) pode passar do fim do take: meio quadro, a mesma folga do
# conferir_timeline (criativo_passo.py, `+ 0.05`) e do timeline_calc (SOBRA). E ruido de
# arredondamento da duracao que o inventario mede, nao escolha de ninguem.
FOLGA_INICIO = 0.05


def _inicio_pedido(inicio):
    u"""(valor, erro) do `inicio` que o chamador pediu. (None, None) quando nao pediu nenhum.

    Vazio, None e so espacos sao "nao pediu": o formulario do painel manda o campo sempre, vazio
    quando o operador nao escolheu nada, e o editor nao manda. Zero NAO e vazio: 0 e o primeiro
    quadro do take, um pedido valido. A virgula vale como ponto porque o operador digita 5,5.
    Negativo, nan e inf sao recusados aqui, nao mais adiante: reproduzido em 18/11/2026 chamando o
    trocar_take direto, -1, nan e inf abriam o ticket de re-render como se nada, e 'abc' estourava
    ValueError sem mensagem para quem chamou."""
    if isinstance(inicio, str): inicio = inicio.strip().replace(u",", u".")
    if inicio is None or inicio == u"": return None, None
    try: v = float(inicio)
    except (TypeError, ValueError): v = float("nan")
    if not math.isfinite(v) or v < 0:
        return None, u"início inválido: \"%s\". Informe os segundos dentro do take, como 5 ou 5,5." % inicio
    return v, None


def _msg_inicio_estoura(ini, take, dur_take, dur):
    u"""A recusa de um inicio que nao cabe no take. O comeco e a frase do painel
    (servidor._inicio_do_take), palavra por palavra, para o operador nao ver duas linguagens para o
    mesmo problema; o fim acrescenta a janela pedida, porque o editor chama sem ter o painel na frente
    e a mensagem tem de se explicar sozinha."""
    return (u"o início de %.1f s estoura o take %s: ele tem %.1f s e o trecho dura %.1f s, então o início vai até %.1f s"
            u" (a janela pedida, de %.1f s a %.1f s, passa do fim do take)"
            % (ini, take, dur_take, dur, dur_take - dur, ini, ini + dur))


def trocar_take(oferta_dir, ticket_constr, pasta, idx, novo, inicio=None):
    """Revisão pontual: o trecho idx da timeline passa a usar o take `novo` (mesma duração; hdr pelo inventário).
    Guarda o final atual como final-vK.mp4 e abre o ticket de re-render. Devolve (id do ticket, erro).

    `inicio` pedido que nao cabe no take (inicio + duracao alem do fim do take mais 0,05 s) e RECUSADO,
    com a mensagem dizendo o tamanho do take e a janela pedida; antes ele era encolhido em silencio, e
    pedir 17 s num take que so comporta 16 entregava 16 sem ninguem saber. Sem `inicio` vale o padrao de
    0,2 s, que continua encolhendo num take curto: ai o valor e escolha do sistema, nao pedido de ninguem.
    A recusa vem antes de qualquer arquivo ser movido ou gravado."""
    p = os.path.join(raiz(oferta_dir), pasta); tlp = os.path.join(p, "timeline.json"); tl = _json(tlp)
    if not tl: return None, u"esse criativo ainda não tem timeline"
    segs = tl.get("segments") or []
    if not (0 <= idx < len(segs)): return None, u"trecho inválido"
    inv = {t["path"]: t for t in takes(oferta_dir)}
    if novo not in inv: return None, u"take não encontrado: " + novo
    dur = float(segs[idx]["duration"]); dur_take = float(inv[novo].get("duracao") or 0)
    if dur_take and dur > dur_take: return None, u"o take %s tem %.1f s, menos que os %.1f s do trecho" % (novo, dur_take, dur)
    ini, erro = _inicio_pedido(inicio)
    if erro: return None, erro
    pediu = ini is not None
    if not pediu: ini = INICIO_PADRAO
    if dur_take and ini + dur > dur_take:
        # O inicio PEDIDO que passa da folga e recusado. Dentro dela o valor ainda encolhe, no maximo meio
        # quadro: e o mesmo ruido que o painel aceita e o conferir_timeline tolera, e o teste do painel
        # fixa o resultado (16,04 num take de 20,0 s com trecho de 4,0 s vira 16,0).
        if pediu and round(ini, 2) + dur > dur_take + FOLGA_INICIO: return None, _msg_inicio_estoura(ini, novo, dur_take, dur)
        ini = max(0.0, dur_take - dur)
    antigo = segs[idx]["path"]
    segs[idx] = {"path": novo, "start": round(ini, 2), "duration": dur, "hdr": bool(inv[novo].get("hdr"))}
    tlp_novo = tl
    meta = _json(os.path.join(p, "meta.json"), {}) or {}; k = len(meta.get("revisoes") or []) + 1
    if os.path.exists(tlp): shutil.copy(tlp, os.path.join(p, "timeline-v%d.json" % k))
    _salvar(tlp, tlp_novo)
    tid, _, _ = _nova_revisao(oferta_dir, ticket_constr, pasta, {"tipo": "take", "trecho": idx + 1, "de": antigo, "para": novo})
    return tid, None


def _nova_revisao(oferta_dir, ticket_constr, pasta, motivo):
    """Guarda final.mp4 como final-vK.mp4, anota a revisão no meta e abre o ticket revisar-criativo. Devolve (tid, meta, k)."""
    p = os.path.join(raiz(oferta_dir), pasta); meta = _json(os.path.join(p, "meta.json"), {}) or {}
    k = len(meta.get("revisoes") or []) + 1
    if os.path.exists(os.path.join(p, "final.mp4")): shutil.move(os.path.join(p, "final.mp4"), os.path.join(p, "final-v%d.mp4" % k))
    tid = "%s-r%d" % (meta.get("ticket") or ("criat-%s-%s" % (base_id(ticket_constr), pasta[:2])), k)
    meta.setdefault("revisoes", []).append(dict(motivo, k=k, ticket=tid, quando=time.strftime("%Y-%m-%d %H:%M")))
    _salvar(os.path.join(p, "meta.json"), meta)
    entrada = dict(ticket_constr.get("entrada") or {}); entrada.update({"criativo": "Criativos/" + pasta, "criativo_nome": meta.get("nome") or pasta, "voz": meta.get("voz", VOZ_PADRAO)})
    _salvar(os.path.join(config.FILA_DIR, tid + ".json"), {"id": tid, "oferta": ticket_constr["oferta"], "fluxo": "revisar-criativo", "prioridade": 2,
                                                         "entrada": entrada, "estado": "pendente", "passo": 0, "origem": ticket_constr["id"]})
    return tid, meta, k


def trocar_legenda(oferta_dir, ticket_constr, pasta, legenda, legenda_opts):
    """Só a legenda muda: regera o .ass e re-renderiza; narração, timeline e cortes ficam. Devolve (tid, erro)."""
    p = os.path.join(raiz(oferta_dir), pasta)
    if not os.path.exists(os.path.join(p, "transcricao.json")) or not os.path.exists(os.path.join(p, "timeline.json")): return None, u"esse criativo ainda não tem narração e timeline prontas"
    if legenda not in LEGENDAS: return None, u"modelo de legenda desconhecido"
    meta = _json(os.path.join(p, "meta.json"), {}) or {}
    meta["legenda"] = legenda; meta["legenda_opts"] = legenda_opts or {}; _salvar(os.path.join(p, "meta.json"), meta)
    for f in ("legendas.ass", "_qa.md", "_qa.json"):
        try: os.remove(os.path.join(p, f))
        except OSError: pass
    tid, _, _ = _nova_revisao(oferta_dir, ticket_constr, pasta, {"tipo": "legenda", "legenda": legenda})
    return tid, None


def refazer(oferta_dir, ticket_constr, pasta, copy=None, voz=None, nome=None):
    """Nova versão do criativo com outra copy (ou voz): vira um criativo novo, o anterior fica."""
    p = os.path.join(raiz(oferta_dir), pasta); meta = _json(os.path.join(p, "meta.json"), {}) or {}
    return criar(oferta_dir, ticket_constr, nome or (meta.get("nome") or pasta) + u" v2", copy if copy is not None else _ler(os.path.join(p, "copy.txt")), voz or meta.get("voz", VOZ_PADRAO), meta.get("velocidade") or 1.0,
                 meta.get("hook_take", ""), meta.get("legenda", "padrao"), meta.get("legenda_opts") or {})


def tickets_criativos(oferta_dir):
    """Tickets criat-* desta oferta, por pasta do criativo."""
    out = {}
    for f in os.listdir(config.FILA_DIR):
        if not f.startswith("criat-") or not f.endswith(".json"): continue
        t = _json(os.path.join(config.FILA_DIR, f))
        if t and os.path.join(config.OFERTAS_DIR, t.get("oferta", "")) == oferta_dir:
            out.setdefault((t.get("entrada") or {}).get("criativo", ""), []).append(t)
    return out


# Os estados em que um ticket ainda vai mexer na tela. Concluido e falhou nao mexem mais, e e por isso
# que o navegador pode parar de perguntar.
VIVOS = ("pendente", "em_andamento")


def _passos_do_fluxo(t):
    """Os passos do fluxo do ticket. Lista vazia quando o fluxo nao existe mais."""
    try:
        from painel import dados as D
        return (D.fluxo(t.get("fluxo") or "") or {}).get("passos") or []
    except Exception:
        return []


def _passo_nome(t):
    """O nome do passo em que o ticket esta, pelo fluxo dele. Vazio quando nao da para saber: fluxo que
    encolheu deixa ticket apontando para passo que nao existe mais, e isso nao pode quebrar a tela."""
    passos = _passos_do_fluxo(t)
    i = t.get("passo") or 0
    return passos[i].get("nome", u"") if 0 <= i < len(passos) else u""


def _instante(s):
    """Epoch de um "YYYY-MM-DD HH:MM:SS" do historico. None quando nao da para ler.

    O agente.py grava a hora local da VPS sem fuso, e o estado da aba e lido no mesmo processo e na
    mesma maquina, entao a conversao local fecha. Qualquer outro formato (ou None, ou campo ausente)
    vira None em vez de derrubar a tela."""
    try:
        return datetime.datetime.strptime(s, "%Y-%m-%d %H:%M:%S").timestamp()
    except (TypeError, ValueError):
        return None


def _desde(t, caminho):
    """Epoch em que o passo ATUAL comecou.

    O agente so grava a linha do historico quando o passo termina, entao o fim do ultimo registro e o
    inicio do que esta rodando agora. Ticket que acabou de entrar na fila nao tem historico nenhum: ai
    vale quando o arquivo foi escrito, que e quando o operador clicou."""
    for h in reversed(t.get("historico") or []):
        quando = _instante(h.get("fim"))
        if quando: return quando
    try:
        return os.path.getmtime(caminho)
    except OSError:
        return time.time()


def _mediana(xs):
    xs = sorted(xs)
    if not xs: return None
    m = len(xs) // 2
    return int(round(xs[m] if len(xs) % 2 else (xs[m - 1] + xs[m]) / 2.0))


# Cinco criativos e o que o operador poe para rodar de uma vez: a janela fecha no mesmo dia em que
# algo muda na maquina. Mais larga, demora a esquecer; mais estreita, um passo que travou uma vez
# sozinho vira a previsao.
AMOSTRAS_TIPICO = 5


def tempos_tipicos(brutos):
    """Quanto cada passo costuma levar HOJE, em segundos, pelo nome do passo.

    Mediana e nao media: um passo que bateu no limite de uma conta e dormiu meia hora nao pode puxar a
    conta sozinho. So entram passos que deram certo: o tempo de um passo que estourou e o tempo de
    quebrar, nao o de fazer. Sai dos tickets que o estado da aba ja leu, entao nao custa leitura nova.

    E so as AMOSTRAS_TIPICO mais recentes de cada passo, porque o numero tem de acompanhar a maquina:
    a timeline tem mediana de 933 s em todo o historico e 253 s depois dos consertos de 08/11/2026 (a
    diferenca e o lote de dez de 07/11, com a maquina saturada). Sem esquecer, a tela anunciaria para
    sempre quatro vezes o que o passo leva agora."""
    por_nome = {}
    for t in brutos:
        for h in (t.get("historico") or []):
            if not h.get("ok"): continue
            ini, fim = _instante(h.get("inicio")), _instante(h.get("fim"))
            if ini is None or fim is None or fim < ini: continue
            por_nome.setdefault(h.get("nome") or u"", []).append((ini, fim - ini))
    out = {}
    for nome, amostras in por_nome.items():
        m = _mediana([d for _, d in sorted(amostras)[-AMOSTRAS_TIPICO:]])
        if m: out[nome] = m
    return out


def tickets_da_aba(oferta_dir):
    """Os tickets copy-* e criat-* desta oferta, do mais novo para o mais velho.

    Cada um carrega o eixo do tempo do passo em que esta: em que passo de quantos, desde quando, e
    quanto esse passo costuma levar. Sem isso a tela mostra um rotulo parado por minutos (a timeline
    leva 253 s, o render 168 s) e nao da para distinguir isso de nada ter acontecido."""
    out, brutos = [], []
    if not os.path.isdir(config.FILA_DIR): return out
    for f in sorted(os.listdir(config.FILA_DIR)):
        if not f.endswith(".json"): continue
        tipo = "copy" if f.startswith("copy-") else ("criativo" if f.startswith("criat-") else "")
        if not tipo: continue
        caminho = os.path.join(config.FILA_DIR, f)
        t = _json(caminho)
        if not t: continue
        brutos.append(t)                     # o tipico sai de TODAS as ofertas: mesmo fluxo, mais amostra
        if os.path.join(config.OFERTAS_DIR, t.get("oferta", "")) != oferta_dir: continue
        passos = _passos_do_fluxo(t)
        out.append({"id": t["id"], "tipo": tipo, "estado": t.get("estado", ""),
                    "passo": t.get("passo", 0), "passo_nome": _passo_nome(t),
                    "passo_n": (t.get("passo") or 0) + 1, "passos": len(passos),
                    "desde": _desde(t, caminho),
                    "criativo": (t.get("entrada") or {}).get("criativo", ""),
                    "vivo": t.get("estado") in VIVOS})
    tip = tempos_tipicos(brutos)
    for x in out:
        x["tipico"] = tip.get(x["passo_nome"])
    return sorted(out, key=lambda x: x["id"], reverse=True)


def _assinar(partes):
    return hashlib.sha1("|".join(partes).encode("utf-8")).hexdigest()[:16]


def assinaturas(oferta_dir):
    """O que mudou em disco, separado por pedaco da tela que precisa reagir.

    copys   os lotes escritos. O navegador troca esse bloco sozinho: e texto, sem formulario dentro.
    videos  os videos prontos e as conferencias. A secao deles tem player e dois formularios, entao o
            navegador so avisa que ha coisa nova em vez de trocar.

    E o que diz ao navegador QUANDO buscar de novo. Sem isso, ou se busca a cada pedido (desperdicio)
    ou nunca (o resultado nao aparece). Nao pode mudar sozinha, senao ele busca para sempre: por isso e
    feita de nomes e tamanhos, nao de relogio."""
    cps, vds = [], []
    raiz_c = raiz(oferta_dir)
    d = os.path.join(raiz_c, "_copy")
    if os.path.isdir(d):
        for f in sorted(os.listdir(d)):
            if f.startswith("copys-") and f.endswith(".md"):
                cps.append("%s:%d" % (f, os.path.getsize(os.path.join(d, f))))
    if os.path.isdir(raiz_c):
        for sub in sorted(os.listdir(raiz_c)):
            p = os.path.join(raiz_c, sub)
            if not os.path.isdir(p) or not re.match(r"^\d{2}-", sub): continue
            for f in sorted(os.listdir(p)):
                if f.endswith(".mp4") or f == "_qa.json":
                    vds.append("%s/%s:%d" % (sub, f, os.path.getsize(os.path.join(p, f))))
    return {"copys": _assinar(cps), "videos": _assinar(vds)}


def assinatura(oferta_dir):
    """A combinada, para a pergunta "mudou alguma coisa?"."""
    a = assinaturas(oferta_dir)
    return _assinar([a["copys"], a["videos"]])


def estado_da_aba(oferta_dir):
    """Tudo o que a aba precisa para se atualizar em pedaco, sem recarregar."""
    pux = estado_puxada(oferta_dir)
    tks = tickets_da_aba(oferta_dir)
    assin = assinaturas(oferta_dir)
    # "agora" e o relogio da VPS: o "desde" de cada ticket vem de la, e o navegador do operador pode
    # estar minutos fora. Sem isto o decorrido sai errado por essa diferenca, e um passo aparece
    # comecando no futuro.
    return {"puxada": pux, "tickets": tks, "agora": time.time(),
            "rodando": bool(pux.get("rodando")) or any(t["vivo"] for t in tks),
            "assinaturas": assin, "assinatura": _assinar([assin["copys"], assin["videos"]])}
