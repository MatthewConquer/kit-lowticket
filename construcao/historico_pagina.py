# -*- coding: utf-8 -*-
"""Histórico da página montada (pagina/index.html): antes de cada mudança feita pelo painel (textos, blocos, paleta,
checkout, pixel, carrosséis, preços) o painel guarda uma cópia em pagina/_historico/<carimbo>.html com um .json ao lado
(quando, ação, quem). Ficam só as últimas N versões. O operador vê o que mudou em cada uma e restaura com um clique;
restaurar também guarda a versão atual, então nada se perde por engano."""
import difflib, io, json, os, re, shutil, time

N = 5
ACOES = {"salvar_textos": u"textos editados", "salvar_pagina": u"checkout, pixel, efeitos ou paleta", "aplicar_paleta": u"paleta aplicada",
         "salvar_carrossel": u"carrossel salvo", "remover_carrossel": u"carrossel removido", "add_carrossel": u"carrossel adicionado",
         "restaurar_pagina": u"antes de restaurar uma versão", "economia": u"matemática do ticket", "salvar_espaco": u"espaçamento de título"}


def _arq(pasta): return os.path.join(pasta, "pagina", "index.html")
def _dir(pasta): return os.path.join(pasta, "pagina", "_historico")


def _versoes(pasta):
    d = _dir(pasta)
    if not os.path.isdir(d): return []
    return sorted(f[:-5] for f in os.listdir(d) if f.endswith(".html") and re.match(r"^\d{8}-\d{6}", f))


def guardar(pasta, acao, quem=u"", resumo=u""):
    """Copia a página atual para o histórico (antes de a ação mudar o arquivo). Não duplica se a última versão guardada
    é igual à página atual. Devolve o carimbo ou None."""
    p = _arq(pasta)
    if not os.path.exists(p): return None
    d = _dir(pasta); os.makedirs(d, exist_ok=True)
    atual = io.open(p, encoding="utf-8").read()
    vs = _versoes(pasta)
    if vs:
        ult = io.open(os.path.join(d, vs[-1] + ".html"), encoding="utf-8").read()
        if ult == atual:
            # mesma página: só anota a ação mais recente nesse mesmo ponto
            m = os.path.join(d, vs[-1] + ".json")
            try:
                j = json.load(io.open(m, encoding="utf-8")); j["acao"] = acao; j["quem"] = quem or j.get("quem", u""); j["resumo"] = resumo or j.get("resumo", u"")
                json.dump(j, io.open(m, "w", encoding="utf-8"), ensure_ascii=False)
            except Exception: pass
            return vs[-1]
    carimbo = time.strftime("%Y%m%d-%H%M%S")
    while carimbo in vs: carimbo += "b"
    shutil.copy(p, os.path.join(d, carimbo + ".html"))
    json.dump({"quando": time.strftime("%Y-%m-%d %H:%M:%S"), "acao": acao, "quem": quem, "resumo": resumo},
              io.open(os.path.join(d, carimbo + ".json"), "w", encoding="utf-8"), ensure_ascii=False)
    for v in _versoes(pasta)[:-N]:
        for ext in (".html", ".json"):
            try: os.remove(os.path.join(d, v + ext))
            except OSError: pass
    return carimbo


def _textos(html):
    """Textos visíveis da página, um por elemento, na ordem do documento (para dizer o que mudou)."""
    import html as _h
    t = re.sub(r"<(script|style|svg|head)\b.*?</\1>", " ", html, flags=re.S | re.I)
    out = []
    for m in re.finditer(r">([^<]+)<", t):
        s = re.sub(r"\s+", " ", _h.unescape(m.group(1))).strip()
        if s: out.append(s)
    return out


def diferencas(antes, depois, max_itens=6):
    """[(sinal, texto)]: '-' o que a versão tinha e a seguinte não tem mais; '+' o que entrou. Limitado a max_itens."""
    a, b = _textos(antes), _textos(depois)
    if a == b: return []
    out = []
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, a, b, autojunk=False).get_opcodes():
        if tag == "equal": continue
        for s in a[i1:i2]: out.append(("-", s))
        for s in b[j1:j2]: out.append(("+", s))
    if not out: out.append(("~", u"mudança fora do texto (imagem, cor, link ou pixel)"))
    return out[:max_itens] + ([("…", u"e mais %d" % (len(out) - max_itens))] if len(out) > max_itens else [])


def listar(pasta):
    """Versões guardadas, da mais recente para a mais antiga: {id, quando, acao, quem, resumo, difs, igual_atual}.
    difs = o que mudou DEPOIS dessa versão (da versão para a seguinte, ou para a página atual, na última)."""
    d = _dir(pasta); vs = _versoes(pasta); p = _arq(pasta)
    if not vs or not os.path.exists(p): return []
    atual = io.open(p, encoding="utf-8").read(); htmls = {v: io.open(os.path.join(d, v + ".html"), encoding="utf-8").read() for v in vs}
    out = []
    for i, v in enumerate(vs):
        try: meta = json.load(io.open(os.path.join(d, v + ".json"), encoding="utf-8"))
        except Exception: meta = {}
        seguinte = htmls[vs[i + 1]] if i + 1 < len(vs) else atual
        out.append({"id": v, "quando": meta.get("quando") or v, "acao": ACOES.get(meta.get("acao"), meta.get("acao") or u""), "quem": meta.get("quem", u""),
                    "resumo": meta.get("resumo", u""), "difs": diferencas(htmls[v], seguinte), "igual_atual": htmls[v] == atual})
    out.reverse(); return out


def restaurar(pasta, vid, quem=u""):
    """Volta a página para a versão vid. A página atual vai para o histórico antes. Devolve erro ou None."""
    if not re.match(r"^[\dA-Za-z-]+$", vid or ""): return u"versão inválida"
    src = os.path.join(_dir(pasta), vid + ".html")
    if not os.path.exists(src): return u"essa versão não existe mais (só ficam as últimas %d)" % N
    guardar(pasta, "restaurar_pagina", quem, u"restaurou " + vid)
    shutil.copy(src, _arq(pasta)); return None
