# -*- coding: utf-8 -*-
"""Baixa, transcreve e apaga vídeo de anúncio, e é de onde vem a transcrição de criativo da casa.

QUEM DEPENDE DISTO (leia antes de mexer ou apagar): manutencao/banco_criativos.py importa este módulo
no topo e usa baixar(), transcrever(), caminho_video() e o carregador do modelo para ingerir os
criativos da biblioteca da Meta nos bancos de estruturas. Em 07/10/2026 este arquivo foi apagado por
parecer servir só ao passo `criativos` do fluxo de construção, que de fato saiu; o motor do banco
parou de importar e a suíte não acusou. O passo da construção foi embora, o módulo fica.

Criativo aqui é o VÍDEO, não a legenda do post: medido no payload de 23/09/2026, uma oferta roda doze
vídeos diferentes com o mesmo texto de anúncio. Por isso o que identifica um criativo é o caminho do
vídeo no CDN, e é por ele que os candidatos são deduplicados.

    python3 criativos_concorrente.py <oferta_dir> [quantos]

Lê 00-origem/anuncios.json (o que o garimpo trouxe da fonte), pega os N que mais tempo estão no ar,
baixa cada vídeo num temporário, transcreve com o mesmo faster-whisper que o motor de criativos usa e
grava só o texto:

    00-origem/criativos.json            um registro por criativo, com as falas e os tempos
    00-origem/criativos/NN-fala.txt     a transcrição legível, com o tempo de cada fala

O vídeo é apagado depois de transcrito (são ~29 MB cada; cinco por oferta seriam 145 MB de disco por
oferta, para nada: o que se modela é a fala). Idempotente: criativo já transcrito não baixa de novo.
"""
import io, json, os, re, sys, tempfile, urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

QUANTOS = 5
MODELO = "small"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/124 Safari/537.36"
SKILL = os.path.join(os.path.expanduser("~"), ".claude", "skills", "criativo-video-perfeito", "scripts")
# O host da CDN da Meta, que e a plataforma que o kit ataca (igual a `pay.hotmart.com`), e
# nao dado de ninguem. Fica NOMEADO aqui, e nao escrito dentro do regex, para o teste poder
# MONTAR a URL a partir dele em vez de repetir o host literal num arquivo de `tests/` — host
# literal em teste e o que a conferencia 9 do check_kit.py persegue, com razao.
HOST_CDN_META = "fbcdn.net"
_RX_CDN = re.compile(re.escape(HOST_CDN_META) + r"(/[^?]*)")


def caminho_video(url):
    """O que identifica o vídeo, sem os tokens da query: dois anúncios com este mesmo caminho são o
    mesmo criativo, ainda que o link inteiro seja diferente."""
    u = (url or u"").strip()
    if not u: return u""
    m = _RX_CDN.search(u)
    return m.group(1) if m else u.split("?")[0]


def candidatos(ads, n=QUANTOS):
    """Os N criativos que mais tempo estão no ar, um por vídeo, do mais antigo para o mais novo."""
    def dias(a):
        try: return int(a.get("dias") or a.get("days") or 0)
        except (TypeError, ValueError): return 0
    com_video = [a for a in (ads or ()) if (a.get("video") or a.get("vurl"))]
    com_video.sort(key=dias, reverse=True)
    vistos, out = set(), []
    for a in com_video:
        chave = caminho_video(a.get("video") or a.get("vurl"))
        if chave in vistos: continue
        vistos.add(chave); out.append(a)
        if len(out) >= n: break
    return out


def baixar(url, destino, abrir=None):
    """Grava o vídeo em `destino`. `abrir` existe para o teste não tocar na rede."""
    abrir = abrir or (lambda u: urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": UA}), timeout=120))
    with abrir(url) as r:
        dados = r.read()
    with io.open(destino, "wb") as f: f.write(dados)
    return len(dados)


def _modelo(carregar=None):
    if carregar: return carregar()
    if os.path.isdir(SKILL) and SKILL not in sys.path: sys.path.insert(0, SKILL)
    from _ferramentas import modelos_whisper             # a skill resolve onde os modelos moram
    from faster_whisper import WhisperModel
    return WhisperModel(MODELO, device="cpu", compute_type="int8", download_root=modelos_whisper())


def transcrever(mp4, carregar=None, idioma="pt"):
    """[{ini, fim, texto}] da fala do vídeo, mais a duração. Mesma receita do motor de criativos."""
    m = _modelo(carregar)
    segs, info = m.transcribe(mp4, language=idioma, beam_size=5, vad_filter=True)
    falas = [{"ini": round(float(s.start), 1), "fim": round(float(s.end), 1), "texto": u" ".join(s.text.split())}
             for s in segs if (s.text or u"").strip()]
    return falas, round(float(getattr(info, "duration", 0) or 0), 1)


def _gravar(caminho, texto):
    tmp = caminho + ".tmp"
    with io.open(tmp, "w", encoding="utf-8") as f: f.write(texto)
    os.replace(tmp, caminho)


def texto_legivel(c):
    """A transcrição como o agente lê: o cabeçalho do anúncio e uma linha por fala, com o tempo."""
    ls = [u"# Criativo %02d do concorrente" % c["n"],
          u"%s dias no ar · anunciante %s · fbid %s · %.1fs de vídeo" % (c["dias"], c.get("anunciante") or u"?", c.get("fbid") or u"?", c.get("duracao") or 0),
          u""]
    ls += [u"[%05.1f - %05.1f] %s" % (f["ini"], f["fim"], f["texto"]) for f in c["falas"]]
    return u"\n".join(ls) + u"\n"


def coletar(oferta_dir, ads=None, n=QUANTOS, abrir=None, carregar=None, log=None):
    """Baixa, transcreve e guarda a fala dos N criativos. Devolve a lista gravada."""
    fala = log or (lambda s: print(s))
    origem = os.path.join(oferta_dir, "00-origem")
    if ads is None:
        try:
            with io.open(os.path.join(origem, "anuncios.json"), encoding="utf-8") as f: ads = json.load(f)
        except Exception:
            ads = []
    escolhidos = candidatos(ads, n)
    if not escolhidos:
        fala(u"nenhum anúncio com vídeo em 00-origem/anuncios.json")
        _gravar(os.path.join(origem, "criativos.json"), u"[]\n")
        return []
    pasta = os.path.join(origem, "criativos")
    if not os.path.isdir(pasta): os.makedirs(pasta)
    antes = {}
    try:
        with io.open(os.path.join(origem, "criativos.json"), encoding="utf-8") as f:
            antes = dict((c.get("video_id"), c) for c in json.load(f))
    except Exception:
        antes = {}
    out = []
    for i, a in enumerate(escolhidos, 1):
        url = a.get("video") or a.get("vurl") or u""
        vid = caminho_video(url)
        pronto = antes.get(vid)
        if pronto and os.path.exists(os.path.join(pasta, u"%02d-fala.txt" % i)):
            c = dict(pronto, n=i)                       # já transcrito: não baixa de novo
            out.append(c); fala(u"%02d ja tinha fala (%d trechos)" % (i, len(c.get("falas") or [])))
            continue
        tmp = os.path.join(tempfile.gettempdir(), "anuncio-%s.mp4" % os.getpid())
        try:
            tam = baixar(url, tmp, abrir)
            falas, dur = transcrever(tmp, carregar)
        except Exception as e:
            fala(u"%02d falhou: %s %s" % (i, type(e).__name__, str(e)[:120]))
            continue
        finally:
            if os.path.exists(tmp):
                try: os.remove(tmp)                      # o vídeo não fica: 29 MB por criativo
                except OSError: pass
        c = {"n": i, "video_id": vid, "fbid": u"%s" % (a.get("fbid") or u""),
             "dias": int(a.get("dias") or a.get("days") or 0),
             "anunciante": a.get("anunciante") or a.get("page") or u"",
             "video": url, "duracao": dur, "arquivo": u"criativos/%02d-fala.txt" % i, "falas": falas}
        _gravar(os.path.join(pasta, u"%02d-fala.txt" % i), texto_legivel(c))
        out.append(c)
        fala(u"%02d %s dias, %.0fs de vídeo, %d trechos, %.1f MB baixados" % (i, c["dias"], dur, len(falas), tam / 1e6))
    _gravar(os.path.join(origem, "criativos.json"), json.dumps(out, ensure_ascii=False, indent=1) + u"\n")
    fala(u"%d criativo(s) com fala em %s" % (len(out), os.path.join(origem, "criativos.json")))
    return out


def main(oferta_dir, n=QUANTOS):
    coletar(oferta_dir, n=int(n))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else QUANTOS))
