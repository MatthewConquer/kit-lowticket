# -*- coding: utf-8 -*-
u"""Notificações do painel (o sino no canto da tela).

O motor grava quando uma demanda termina ou falha; o painel mostra as abertas e fecha:
- no X da notificação (ou "fechar todas");
- sozinho, quando o operador abre a página de que a notificação fala (o `link` dela).

Um arquivo só, só de acréscimo (logs/notificacoes.jsonl): cada linha é uma notificação nova
({"id", "quando", "tipo", "titulo", "texto", "link", "chave"}) ou um fechamento ({"fechar": [ids]}).
Linha pequena aberta com O_APPEND não se mistura com a de outro processo, então os vários agentes
e o painel escrevem sem trava. Notificação com mais de DIAS dias some da lista.
"""
import io, json, os, time, uuid
from . import config

ARQ = os.path.join(config.LOGS_DIR, "notificacoes.jsonl")
DIAS = 30
TIPOS = ("ok", "erro")


def _gravar(reg):
    try:
        with io.open(ARQ, "a", encoding="utf-8") as f:
            f.write(json.dumps(reg, ensure_ascii=False) + u"\n")
    except Exception as ex:
        print(u"notificação não gravada:", ex)


def _ler():
    try:
        with io.open(ARQ, encoding="utf-8", errors="replace") as f:
            linhas = f.readlines()
    except OSError:
        return [], set()
    todas, fechadas = [], set()
    for l in linhas:
        try: r = json.loads(l)
        except ValueError: continue          # linha cortada por queda no meio da escrita
        if "fechar" in r: fechadas.update(r["fechar"])
        elif r.get("id"): todas.append(r)
    return todas, fechadas


def notificar(titulo, texto=u"", link=u"", tipo="ok", chave=None):
    u"""Grava uma notificação. `chave` evita a repetida: com a mesma chave já gravada (aberta ou não), não grava."""
    if chave and any(r.get("chave") == chave for r in _ler()[0]): return None
    reg = {"id": uuid.uuid4().hex[:12], "quando": int(time.time()), "tipo": tipo if tipo in TIPOS else "ok",
           "titulo": titulo, "texto": texto or u"", "link": link or u""}
    if chave: reg["chave"] = chave
    _gravar(reg)
    return reg["id"]


def abertas():
    u"""As que ainda aparecem no sino, a mais nova primeiro."""
    todas, fechadas = _ler()
    limite = time.time() - DIAS * 86400
    return sorted((r for r in todas if r["id"] not in fechadas and r.get("quando", 0) >= limite),
                  key=lambda r: -r.get("quando", 0))


def fechar(ids):
    ids = [i for i in ids if i]
    if ids: _gravar({"fechar": ids, "quando": int(time.time())})
    return len(ids)


def fechar_todas():
    return fechar([r["id"] for r in abertas()])


def fechar_por_link(caminho):
    u"""O operador abriu `caminho`: fecham as notificações que apontam para ele."""
    if not caminho: return 0
    return fechar([r["id"] for r in abertas() if r.get("link") == caminho])
