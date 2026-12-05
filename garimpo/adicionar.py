# -*- coding: utf-8 -*-
"""Adiciona uma oferta ao garimpo à mão (pelo painel ou pela linha de comando), no mesmo padrão do lote diário.

    python3 adicionar.py <url>              cria o ticket avaliar-concepcao para essa página (status "manual")
    python3 adicionar.py <anunciante>       lista as páginas desse anunciante na coleta (não cria nada)
    python3 adicionar.py <url> --dry        só mostra o que seria criado

A oferta entra no lote do dia (GARIMPO/<data>/mNN-slug) com status "manual" no lugar de rodando/escalando;
se a URL ou o anunciante existir na coleta da Biblioteca, título, anúncios e anunciantes vêm de lá. A mesma URL nunca entra duas
vezes (garimpo/estado/avaliadas.json, o mesmo do garimpo diário). Nenhum acesso à internet aqui: a página é
baixada pelo agente, no primeiro passo do fluxo, como nas outras.
"""
import io, json, os, re, shutil, sys, tempfile, time
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor import config
from construcao import anuncios
from garimpo import selecionar as S


def _simples(s):
    import unicodedata
    return unicodedata.normalize("NFKD", (s or "").lower()).encode("ascii", "ignore").decode()


def _avaliadas():
    u"""O índice das URLs já avaliadas (o mesmo do garimpo diário), ou {} se ainda não existe."""
    if not os.path.exists(S.AVALIADAS): return {}
    with io.open(S.AVALIADAS, encoding="utf-8") as f: return json.load(f)


def _fonte():
    try: return S.carregar()
    except Exception: return None


def eh_url(termo):
    u"""O termo é endereço de página (https://..., ofertaboa.com, ofertaboa.com/vsl) e não nome de anunciante?

    Nome de anunciante também tem ponto ("Sra. Marta"), então "tem ponto" não serve: só vale como endereço
    o que começa com o esquema ou com um domínio inteiro, sem espaço, seguido de fim ou de barra."""
    termo = (termo or "").strip()
    return bool(re.match(r"^https?://", termo, re.I) or re.match(r"^[\w-]+(?:\.[\w-]+)+(?:/|$)", termo))


def buscar(termo):
    u"""Devolve (candidatos, aviso). termo = URL da página ou nome do anunciante na Biblioteca de Anúncios
    (o `anunciantes` da coleta, que é a página que empurra o anúncio). Cada candidato tem o formato da
    entrada do ticket."""
    termo = (termo or "").strip()
    if not termo: return [], u"informe a URL da página ou o nome do anunciante"
    esc = _fonte()
    todos = S.candidatos(esc) if esc else {}
    avaliadas = _avaliadas()
    if not eh_url(termo):
        alvo = _simples(termo)
        cands = [v for v in todos.values() if any(alvo in _simples(a) for a in v.get("anunciantes") or [])]
        cands.sort(key=lambda v: ({"escalando": 0, "rodando": 1}.get(v["status"], 2), -v.get("score", 0), v["url"]))
        if not cands:
            return [], u"nenhum anunciante com \"%s\" na coleta da Biblioteca de Anúncios" % termo
    else:
        url = termo if re.match(r"^https?://", termo, re.I) else "https://" + termo
        v = todos.get(S.norm(url))
        cands = [v] if v else [{"url": url, "titulo": "", "dominio": re.sub(r"^https?://", "", url).split("/")[0],
                                "status": "", "score": 0, "dias": 0, "anunciantes": [], "anuncios": []}]
    for c in cands:
        c["status_fonte"] = c["status"]; c["status"] = "manual"
        j = avaliadas.get(S.norm(c["url"]))
        c["ja_avaliada"] = j["id"] if j else ""
    return cands, u""


def _proximo_numero(lote):
    pasta = os.path.join(config.OFERTAS_DIR, "GARIMPO", lote)
    ns = [int(m.group(1)) for d in (os.listdir(pasta) if os.path.isdir(pasta) else []) for m in [re.match(r"m(\d+)-", d)] if m]
    return (max(ns) + 1) if ns else 1


def adicionar(c, dry=False):
    """Cria o ticket de avaliação para um candidato de buscar(). Devolve (id, erro)."""
    avaliadas = _avaliadas()
    if S.norm(c["url"]) in avaliadas: return "", u"já avaliada como %s" % avaliadas[S.norm(c["url"])]["id"]
    lote = time.strftime("%Y-%m-%d"); n = _proximo_numero(lote)
    nome = "m%02d-%s" % (n, S.slug(c.get("titulo") or c["dominio"]))
    id_ = "%s-%s" % (lote, nome)
    pasta = os.path.join(config.OFERTAS_DIR, "GARIMPO", lote, nome)
    en = {k: c.get(k) for k in ("url", "titulo", "dominio", "score", "dias", "anunciantes", "anuncios", "status_fonte")}
    en["status"] = "manual"; en["adicionada_em"] = time.strftime("%Y-%m-%d %H:%M")
    # Os anúncios da coleta viram anuncios.json + os posters na pasta da concepção, e o anuncios_txt sai do
    # MESMO markdown do garimpo diário (selecionar.py): o ticket manual fica igual aos do lote, e o agente abre
    # as imagens. Antes daqui saía `" ".join(a.split())` sobre os DICIONÁRIOS do payload, que estourava
    # AttributeError sempre que a página estava na coleta — o caminho normal desta tela.
    destino = tempfile.mkdtemp() if dry else pasta      # --dry não escreve nada na pasta de ofertas
    en["anuncios"] = anuncios.gravar(destino, c.get("anuncios") or [])
    en["anuncios_txt"] = anuncios.markdown(en["anuncios"])
    t = {"id": id_, "oferta": os.path.join("GARIMPO", lote, nome), "fluxo": S.FLUXO, "prioridade": 4, "lote": lote, "manual": True,
         "entrada": en, "estado": "pendente", "passo": 0}
    if dry:
        shutil.rmtree(destino, ignore_errors=True)
        print(json.dumps(t, ensure_ascii=False, indent=1)); return id_, u""
    with io.open(os.path.join(config.FILA_DIR, id_ + ".json"), "w", encoding="utf-8") as f:
        f.write(json.dumps(t, ensure_ascii=False, indent=1))
    avaliadas[S.norm(c["url"])] = {"lote": lote, "id": id_, "manual": True}
    S.pasta_estado()
    with io.open(S.AVALIADAS, "w", encoding="utf-8") as f:
        json.dump(avaliadas, f, ensure_ascii=False, indent=0)
    os.makedirs(os.path.join(config.RAIZ, "painel", "dados", lote), exist_ok=True)
    return id_, u""


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    cands, aviso = buscar(args[0] if args else "")
    if aviso: print(aviso); sys.exit(1)
    if not eh_url(args[0]):
        for c in cands: print(u"%-9s %3s  %s  %s%s" % (c["status_fonte"], c["score"], c["url"], u", ".join(c.get("anunciantes") or [])[:50], u"  (já avaliada)" if c["ja_avaliada"] else u""))
        sys.exit(0)
    id_, erro = adicionar(cands[0], dry="--dry" in sys.argv)
    print(erro or u"ticket criado: %s" % id_); sys.exit(1 if erro else 0)
