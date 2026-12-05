# -*- coding: utf-8 -*-
"""Formatos de criativo (caixinha de pergunta, tela verde, tela dividida, notícia) e elementos (chip, caixinha como
extra): o que fica em meta.json e como isso vira a composição que o renderizar.py aplica sobre o vídeo montado.

meta["formato"] = {"tipo": "inteiro" | "caixinha" | "tela_verde" | "dividida" | "noticia", "so_hook": bool, ...opções}
meta["elementos"] = {"caixinha": {...} | None, "chip": {...} | None}

Fontes de conteúdo ("de onde vem o vídeo de cima / de fundo / a pessoa"):
  "ia"            o motor escolhe (o take do hook para a pessoa; para fundo e "outro", o take que a timeline não usou no hook)
  "hook"          o take do hook escolhido pelo operador
  "paginas"       as páginas do entregável passando (gerado aqui a partir de Entregavel/saida)
  "mockup"        o mockup do pacote completo (Mockups/saida/08-completo-final.png) com zoom lento
  "take:<path>"   um take específico

O hook acaba na última palavra do HOOK da copy (copy-estrutura.txt + transcricao.json); sem estrutura, 4 s.
"""
import io, json, os, re, subprocess, sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from construcao import criativos as C

FORMATOS = (
    ("inteiro", u"Vídeo inteiro", u"os takes ocupam a tela toda, como hoje"),
    ("caixinha", u"Caixinha de pergunta", u"sticker \"Faça uma pergunta\" com o hook por cima do vídeo, some quando o hook acaba"),
    ("tela_verde", u"Tela verde", u"a pessoa recortada num canto de baixo, sobre um vídeo de fundo"),
    ("dividida", u"Tela dividida", u"duas metades: uma com a pessoa, outra com páginas, mockup ou outro take"),
    ("noticia", u"Notícia", u"o vídeo inteiro dentro de uma página de portal de notícias; também sai como imagem"),
    ("reel", u"Reel de conteúdo", u"vídeo vertical de conteúdo, com as páginas do entregável ao fundo e o fecho da marca"),
)
TIPOS = tuple(t for t, _, _ in FORMATOS)
HOOK_PADRAO = 4.0


def _palavras(t): return [w for w in re.findall(u"[\\w'’-]+", t, re.U)]


def texto_hook(cd):
    """O texto do HOOK da copy (copy-estrutura.txt); sem estrutura, a primeira frase da copy."""
    est = C._ler(os.path.join(cd, "copy-estrutura.txt"))
    if est:
        m = re.search(u"^\\W*HOOK\\W*$\\n(.*?)(?=^\\W*(?:BODY|CTA|CORPO|OFERTA|CHAMADA)\\W*$|\\Z)", est.replace("\r\n", "\n"), re.S | re.M | re.I)
        if m:
            linhas = [l.strip() for l in m.group(1).split("\n") if l.strip() and not l.strip().startswith("[")]
            if linhas: return u" ".join(linhas)
    copy = C._ler(os.path.join(cd, "copy.txt")).strip()
    m = re.match(u"(.+?[.!?])(\\s|$)", copy, re.S)
    return (m.group(1) if m else copy[:140]).strip()


def texto_body(cd):
    """A primeira frase do BODY (subtítulo padrão da notícia)."""
    est = C._ler(os.path.join(cd, "copy-estrutura.txt"))
    m = re.search(u"^\\W*(?:BODY|CORPO)\\W*$\\n(.*?)(?=^\\W*(?:CTA|OFERTA|CHAMADA)\\W*$|\\Z)", est.replace("\r\n", "\n"), re.S | re.M | re.I) if est else None
    fonte = m.group(1) if m else C._ler(os.path.join(cd, "copy.txt"))
    t = u" ".join(l.strip() for l in fonte.split("\n") if l.strip() and not l.strip().startswith("["))
    m2 = re.match(u"(.+?[.!?])(\\s|$)", t, re.S)
    return (m2.group(1) if m2 else t[:160]).strip()


def campos_noticia(cd, f):
    import time
    return {"editoria": (f.get("editoria") or u"NOTÍCIAS").strip(), "manchete": (f.get("manchete") or "").strip() or texto_hook(cd),
            "subtitulo": (f.get("subtitulo") or "").strip() or texto_body(cd), "autor": (f.get("autor") or u"Redação").strip(),
            "data": (f.get("data") or "").strip() or time.strftime("%d/%m/%Y %Hh%M"), "cor": f.get("cor") or "vermelho"}


def imagem_noticia(oferta_dir, cd, meta, spec="capa"):
    """Imagem fixa para a versão estática: capa | mockup | hook (quadro do take do hook) | take:<path>."""
    if spec == "capa":
        pags = _paginas(oferta_dir, 1); return pags[0] if pags else None
    if spec == "mockup":
        d = os.path.join(oferta_dir, "Mockups", "saida")
        cands = sorted(f for f in (os.listdir(d) if os.path.isdir(d) else []) if f.lower().endswith((".png", ".jpg", ".webp")))
        return os.path.join(d, cands[0]) if cands else None
    take, ini = take_pessoa(oferta_dir, cd, meta, spec if spec.startswith("take:") else "hook")
    if not take: return None
    q = os.path.join(cd, "_noticia_quadro.jpg")
    subprocess.run([C.ffmpeg_cmd(), "-hide_banner", "-loglevel", "error", "-y", "-ss", "%.2f" % (ini + 0.5), "-i", take, "-frames:v", "1", q], check=True)
    return q


def exportar_noticia(oferta_dir, cd, meta, spec="capa"):
    """Gera noticia.png (1080x1920) na pasta do criativo com a página e a imagem escolhida. Devolve (caminho, erro)."""
    sys.path.insert(0, C.SCRIPTS)
    import compor
    f = dict(meta.get("formato") or {})
    img = imagem_noticia(oferta_dir, cd, meta, spec)
    if not img: return None, u"não achei a imagem pedida (%s)" % spec
    saida = os.path.join(cd, "noticia.png")
    compor.noticia_imagem(campos_noticia(cd, f), img, saida)
    return saida, None


def fim_do_hook(cd):
    """Instante (s) em que a última palavra do HOOK termina na narração, pela transcrição; HOOK_PADRAO sem dados."""
    tr = C._json(os.path.join(cd, "transcricao.json"), {}) or {}
    ws = [w for s in tr.get("segments", []) for w in s.get("words", [])]
    if not ws: return HOOK_PADRAO
    n_hook = len(_palavras(texto_hook(cd))); n_total = len(_palavras(C._ler(os.path.join(cd, "copy.txt"))))
    if n_hook <= 0 or n_hook >= n_total: return HOOK_PADRAO
    # a transcrição pode juntar ou separar palavras: usa a proporção e ajusta para a fronteira de palavra mais próxima
    k = min(len(ws) - 1, max(0, int(round(len(ws) * n_hook / float(n_total))) - 1))
    return round(float(ws[k]["end"]) + 0.15, 2)


def duracao_total(cd):
    tr = C._json(os.path.join(cd, "transcricao.json"), {}) or {}
    ws = [w for s in tr.get("segments", []) for w in s.get("words", [])]
    return round(max(float(tr.get("duration") or 0), float(ws[-1]["end"]) if ws else 0) + 2.0, 2)   # + tpad de 2 s do render


# ---------- fontes de conteúdo ----------
def _paginas(oferta_dir, n=30):
    d = os.path.join(oferta_dir, "Entregavel", "saida")
    if not os.path.isdir(d): return []
    fs = sorted(f for f in os.listdir(d) if re.match(r"^\d{3}", f) and f.lower().endswith(".png"))
    return [os.path.join(d, f) for f in fs[:n]]


def video_paginas(oferta_dir, duracao, saida, por_pagina=1.8):
    """As páginas do entregável passando: cada uma 1080 de largura sobre fundo escuro, com zoom lento, na ordem."""
    pags = _paginas(oferta_dir)
    if not pags: return None
    ff = C.ffmpeg_cmd(); n = max(1, int(duracao / por_pagina) + 1); pags = (pags * (n // len(pags) + 1))[:n]
    trab = os.path.dirname(saida); os.makedirs(trab, exist_ok=True); clipes = []
    for i, p in enumerate(pags):
        c = os.path.join(trab, "pag_%03d.mp4" % i)
        vf = ("scale=1080:-2:flags=lanczos,pad=1080:1920:0:(oh-ih)/2:0x12161c,zoompan=z='min(zoom+0.0006,1.06)':d=%d:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30,setsar=1"
              % int(por_pagina * 30))
        subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-loop", "1", "-i", p, "-t", "%.2f" % por_pagina, "-vf", vf, "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p", "-an", c], check=True)
        clipes.append(c)
    lista = os.path.join(trab, "pags.txt"); io.open(lista, "w", encoding="utf-8").write("".join("file '%s'\n" % x.replace("'", "'\\''") for x in clipes))
    subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-f", "concat", "-safe", "0", "-i", lista, "-c", "copy", saida], check=True)
    return saida


def video_mockup(oferta_dir, duracao, saida):
    d = os.path.join(oferta_dir, "Mockups", "saida")
    cands = [os.path.join(d, f) for f in (os.listdir(d) if os.path.isdir(d) else []) if f.lower().endswith((".png", ".webp", ".jpg")) and ("completo" in f.lower() or f.startswith("08"))]
    cands = cands or [os.path.join(d, f) for f in (os.listdir(d) if os.path.isdir(d) else []) if f.lower().endswith((".png", ".jpg"))]
    if not cands: return None
    ff = C.ffmpeg_cmd(); os.makedirs(os.path.dirname(saida), exist_ok=True)
    vf = "scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,zoompan=z='min(zoom+0.0004,1.08)':d=%d:x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1920:fps=30,setsar=1" % int(duracao * 30 + 30)
    subprocess.run([ff, "-hide_banner", "-loglevel", "error", "-y", "-loop", "1", "-i", sorted(cands)[0], "-t", "%.2f" % (duracao + 1), "-vf", vf, "-c:v", "libx264", "-preset", "fast", "-crf", "18", "-pix_fmt", "yuv420p", "-an", saida], check=True)
    return saida


def _timeline(cd): return (C._json(os.path.join(cd, "timeline.json"), {}) or {}).get("segments") or []


def take_pessoa(oferta_dir, cd, meta, spec):
    """(caminho, início) do take da pessoa: take:<path> | hook | ia (o primeiro trecho da timeline)."""
    td = C.takes_dir(oferta_dir); segs = _timeline(cd)
    if spec and spec.startswith("take:"):
        p = spec[5:]; s = next((x for x in segs if x.get("path") == p), None)
        return os.path.join(td, p), float(s["start"]) if s else 0.2
    hook = meta.get("hook_take")
    if spec == "hook" and hook:
        s = next((x for x in segs if x.get("path") == hook), None); return os.path.join(td, hook), float(s["start"]) if s else 0.2
    if segs: return os.path.join(td, segs[0]["path"]), float(segs[0].get("start") or 0)
    tk = C.takes(oferta_dir); return (os.path.join(td, tk[0]["path"]), 0.2) if tk else (None, 0)


def fonte_video(oferta_dir, cd, meta, spec, duracao, trabalho, nome):
    """Vídeo para 'outro' (dividida) ou 'fundo' (tela verde): paginas | mockup | take:<path> | hook | ia."""
    spec = spec or "paginas"; td = C.takes_dir(oferta_dir)
    if spec == "paginas": return video_paginas(oferta_dir, duracao, os.path.join(trabalho, nome + "_paginas.mp4"))
    if spec == "mockup": return video_mockup(oferta_dir, duracao, os.path.join(trabalho, nome + "_mockup.mp4"))
    if spec.startswith("take:"): return os.path.join(td, spec[5:]) if os.path.exists(os.path.join(td, spec[5:])) else None
    if spec == "hook" and meta.get("hook_take"): return os.path.join(td, meta["hook_take"])
    # ia: um take que a timeline não usa no primeiro trecho (o segundo trecho, ou outro take qualquer)
    segs = _timeline(cd); usados = [s["path"] for s in segs]
    for s in segs[1:]:
        return os.path.join(td, s["path"])
    for t in C.takes(oferta_dir):
        if t["path"] not in usados[:1]: return os.path.join(td, t["path"])
    return video_paginas(oferta_dir, duracao, os.path.join(trabalho, nome + "_paginas.mp4"))


# ---------- composição ----------
def montar(oferta_dir, cd, meta, trabalho, log=print):
    """Devolve o dicionário de composição (camadas) para o compor.py, gerando o que precisa (recorte, páginas)."""
    f = dict(meta.get("formato") or {}); tipo = f.get("tipo") or "inteiro"; el = dict(meta.get("elementos") or {})
    os.makedirs(trabalho, exist_ok=True)
    hook_fim = fim_do_hook(cd); total = duracao_total(cd)
    def janela(cfg):
        return (0, hook_fim) if cfg.get("so_hook", True) else (0, None)
    camadas = []
    if tipo == "tela_verde":
        de, ate = janela(f); dur = (ate or total) - de
        fundo = fonte_video(oferta_dir, cd, meta, f.get("fundo") or "paginas", dur, trabalho, "fundo")
        if fundo: camadas.append({"tipo": "fundo", "video": fundo, "de": de, "ate": ate})
        take, ini = take_pessoa(oferta_dir, cd, meta, f.get("pessoa") or "hook")
        if take:
            tam = float(f.get("tamanho") or 0.42); pasta_rec = os.path.join(trabalho, "recorte")
            rc = subprocess.run([sys.executable, os.path.join(C.SCRIPTS, "recortar.py"), take, "--saida", pasta_rec, "--de", "%.2f" % ini, "--duracao", "%.2f" % (dur + 0.5), "--largura", str(int(1080 * tam))],
                                capture_output=True, text=True, encoding="utf-8", errors="replace")
            log((rc.stdout or "")[-400:]);
            if rc.returncode != 0: log("recorte falhou: " + (rc.stderr or "")[-600:])
            else:
                camadas.append({"tipo": "pip", "alfa": {"rgb": os.path.join(pasta_rec, "pessoa_rgb.mp4"), "mask": os.path.join(pasta_rec, "pessoa_alpha.mp4")},
                                "canto": f.get("canto") or "esq", "tamanho": tam, "de": de, "ate": ate})
    elif tipo == "dividida":
        de, ate = janela(f); dur = (ate or total) - de
        outro = fonte_video(oferta_dir, cd, meta, f.get("outro") or "paginas", dur, trabalho, "outro")
        if outro:
            camadas.append({"tipo": "dividida", "outro": outro, "posicao_outro": f.get("posicao_outro") or "cima", "proporcao": float(f.get("proporcao") or 0.5),
                            "foco_base": float(f.get("foco_base", 0.35)), "foco_outro": float(f.get("foco_outro", 0.5)), "de": de, "ate": ate, "chip": (f.get("chip") or "").strip()})
    elif tipo == "noticia":
        c = campos_noticia(cd, f); c.update({"tipo": "noticia", "de": 0, "ate": None}); camadas.append(c)
    # elementos (a caixinha como formato é o mesmo elemento com so_hook)
    cx = f if tipo == "caixinha" else (el.get("caixinha") or None)
    if cx:
        de, ate = (0, hook_fim) if cx.get("so_hook", True) else (0, None)
        camadas.append({"tipo": "caixinha", "texto": (cx.get("texto") or "").strip() or texto_hook(cd), "estilo": cx.get("estilo") or "claro",
                        "cabecalho": cx.get("cabecalho") or u"Faça uma pergunta", "posicao": cx.get("posicao") or "alto", "de": de, "ate": ate})
    ch = el.get("chip")
    if ch and (ch.get("texto") or "").strip():
        de, ate = (0, hook_fim) if ch.get("so_hook", True) else (0, None)
        camadas.append({"tipo": "chip", "texto": ch["texto"].strip(), "y": float(ch.get("y", 0.62)), "de": de, "ate": ate})
    comp = {"camadas": camadas, "hook_fim": hook_fim, "total": total}
    if tipo == "reel":
        if (f.get("fundo") or "paginas") == "paginas":
            fundo = os.path.join(trabalho, "reel-fundo.mp4")
            if video_paginas(oferta_dir, total, fundo): camadas.insert(0, {"tipo": "fundo", "video": fundo, "de": 0.0, "ate": total})
        if (f.get("marca") or u"").strip():
            comp["fecho"] = {"texto": u"link na bio · %s" % f["marca"].strip(), "de": max(0.0, total - 2.5), "ate": total}
    return comp


def opcoes_do_form(form):
    """Lê o formulário do painel (dict de listas) e devolve (formato, elementos) para o meta.json."""
    f1 = lambda k: (form.get(k, [""])[0] or "").strip()
    tipo = f1("formato") or "inteiro"
    if tipo not in TIPOS: tipo = "inteiro"
    fmt = {"tipo": tipo}
    if tipo != "inteiro": fmt["so_hook"] = f1("fmt_alcance") != "inteiro"
    if tipo == "caixinha": fmt.update({"estilo": f1("cx_estilo") or "claro", "texto": f1("cx_texto"), "posicao": f1("cx_posicao") or "alto"})
    elif tipo == "tela_verde": fmt.update({"canto": f1("tv_canto") or "esq", "tamanho": float(f1("tv_tamanho") or 0.42), "pessoa": f1("tv_pessoa") or "hook", "fundo": f1("tv_fundo") or "paginas"})
    elif tipo == "noticia": fmt.update({"so_hook": False, "editoria": f1("nt_editoria"), "manchete": f1("nt_manchete"), "subtitulo": f1("nt_subtitulo"), "autor": f1("nt_autor"), "cor": f1("nt_cor") or "vermelho", "imagem": f1("nt_imagem") or "capa"})
    elif tipo == "dividida": fmt.update({"outro": f1("td_outro") or "paginas", "posicao_outro": f1("td_posicao") or "cima", "proporcao": float(f1("td_proporcao") or 0.5),
                                         "foco_base": float(f1("td_foco_base") or 0.35), "foco_outro": float(f1("td_foco_outro") or 0.5)})
    elif tipo == "reel": fmt.update({"so_hook": False, "fundo": f1("rl_fundo") or "paginas", "marca": f1("rl_marca")})
    el = {}
    if tipo != "caixinha" and f1("el_caixinha"): el["caixinha"] = {"estilo": f1("ex_estilo") or "claro", "texto": f1("ex_texto"), "posicao": f1("ex_posicao") or "alto", "so_hook": True}
    return fmt, el
