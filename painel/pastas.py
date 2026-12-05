# -*- coding: utf-8 -*-
"""Pastas do operador: agrupam concepções interessantes para achar rápido (painel/dados/_pastas.json).

{"pastas": [{"id": "p1", "nome": "Minhas", "criada": "..."}], "itens": {"<id da concepção>": "p1"}}
Uma concepção fica em NO MÁXIMO uma pasta: guardar noutra pasta é mover.
"""
import io, json, os, re, time, unicodedata
from painel import dados as D

ARQ = os.path.join(D.DADOS, "_pastas.json")


def _ler():
    d = D.ler_json(ARQ, None) or {}
    d.setdefault("pastas", []); d.setdefault("itens", {})
    return d


def _salvar(d):
    os.makedirs(D.DADOS, exist_ok=True); D.salvar_json(ARQ, d)


def _slug(nome):
    s = unicodedata.normalize("NFKD", nome or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:30] or "pasta"


def pastas():
    """[{id, nome, criada, n}] na ordem de criação."""
    d = _ler(); cont = {}
    for pid in d["itens"].values(): cont[pid] = cont.get(pid, 0) + 1
    return [dict(p, n=cont.get(p["id"], 0)) for p in d["pastas"]]


def pasta_de(conc_id):
    """Pasta (dict) em que a concepção está, ou None."""
    d = _ler(); pid = d["itens"].get(conc_id)
    return next((p for p in d["pastas"] if p["id"] == pid), None) if pid else None


def itens(pid):
    """Ids das concepções de uma pasta."""
    d = _ler(); return [c for c, p in d["itens"].items() if p == pid]


def criar(nome):
    nome = (nome or "").strip()
    if not nome: return None, u"dê um nome à pasta"
    d = _ler()
    if any(p["nome"].lower() == nome.lower() for p in d["pastas"]): return None, u"já existe uma pasta com esse nome"
    base = _slug(nome); pid = base; k = 2
    while any(p["id"] == pid for p in d["pastas"]): pid = "%s-%d" % (base, k); k += 1
    d["pastas"].append({"id": pid, "nome": nome, "criada": time.strftime("%Y-%m-%d %H:%M")}); _salvar(d)
    return pid, None


def renomear(pid, nome):
    nome = (nome or "").strip(); d = _ler()
    if not nome: return u"dê um nome à pasta"
    for p in d["pastas"]:
        if p["id"] == pid: p["nome"] = nome; _salvar(d); return None
    return u"pasta não encontrada"


def excluir(pid):
    """Apaga a pasta; as concepções dela ficam sem pasta (nada de concepção é apagado)."""
    d = _ler(); d["pastas"] = [p for p in d["pastas"] if p["id"] != pid]
    d["itens"] = {c: p for c, p in d["itens"].items() if p != pid}; _salvar(d); return None


def guardar(conc_id, pid):
    """Põe a concepção na pasta (tirando de qualquer outra). pid vazio = tirar de todas."""
    d = _ler()
    if pid and not any(p["id"] == pid for p in d["pastas"]): return u"pasta não encontrada"
    if pid: d["itens"][conc_id] = pid
    else: d["itens"].pop(conc_id, None)
    _salvar(d); return None
