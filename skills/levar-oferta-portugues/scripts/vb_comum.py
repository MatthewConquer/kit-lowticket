# -*- coding: utf-8 -*-
"""Como andar pelas PAGINAS dos motores de vitrine (_vb_build: bonus e order bumps com vitrine
de produtos). Cada pagina e' um dict: titulo (l1, l2), subtitulo, ancora (instrucao, fica em PT),
callouts [(rotulo, texto)], callouts_pos (instrucao), arranjo (instrucao), blocos (tuplas tipadas).

    segmentos(p)      -> lista dos textos que vao desenhados (na ordem)
    traduzir(p, tr)   -> copia da pagina com cada texto trocado por tr(texto)
    segmentos_mod(m) / traduzir_mod(m, tr): idem para o modulo inteiro (NOME + PAGINAS)
"""
import copy, re

SO_NUMERO = re.compile(r"[\d\s  .,%/x×:\-–]+")   # aceita o espaco duro do milhar portugues (20 000)


def _e(t):
    return isinstance(t, str) and t.strip() and not SO_NUMERO.fullmatch(t.strip())


def _bloco(b, f):
    """Aplica f a cada texto desenhado do bloco; devolve o bloco reconstruido."""
    t = b[0]
    if t == "pilula" or t == "checklist":
        _, cor, tit, itens = b
        return (t, cor, f(tit), [f(x) for x in itens])
    if t == "passos":
        _, tit, passos = b
        return (t, f(tit), [(f(a), f(c)) for a, c in passos])
    if t in ("erros", "rapida"):
        return (t, [f(x) for x in b[1]])
    if t == "exemplos":
        _, selo, rot = b
        return (t, f(selo), [f(x) for x in rot])
    if t == "tabela":
        _, cor, tit, cols, linhas = b
        return (t, cor, f(tit), [f(c) for c in cols], [[f(c) for c in l] for l in linhas])
    if t == "cartoes":
        _, cor, tit, itens = b
        return (t, cor, f(tit), [(f(a), f(c)) for a, c in itens])
    if t == "etiquetas":
        _, tit, itens = b
        return (t, f(tit), [(f(a), f(c), f(d)) for a, c, d in itens])
    if t == "texto":
        _, cor, tit, par = b
        return (t, cor, f(tit), f(par))
    if t in ("vermelha", "verde", "fecho"):
        return (t, f(b[1]))
    raise ValueError(t)


def traduzir(p, tr):
    def f(x):
        return tr(x) if _e(x) else x
    q = copy.deepcopy(p)
    q["titulo"] = (f(p["titulo"][0]), f(p["titulo"][1]))
    q["subtitulo"] = f(p["subtitulo"])
    if p.get("callouts"):
        q["callouts"] = [(f(a), f(b)) for a, b in p["callouts"]]
    q["blocos"] = [_bloco(b, f) for b in p["blocos"]]
    return q


def segmentos(p):
    out = []
    def f(x):
        if _e(x): out.append(x.strip())
        return x
    traduzir(p, f)
    return out


def segmentos_mod(m):
    out = [m.NOME] if getattr(m, "NOME", None) else []
    for p in m.PAGINAS:
        out += segmentos(p)
    return out
