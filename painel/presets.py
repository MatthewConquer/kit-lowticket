# -*- coding: utf-8 -*-
"""Presets de criativo (globais, valem para qualquer oferta): a configuração do formulário "Novo criativo" salva com
um nome (formato e opções, elementos, legenda e personalização, voz, velocidade). Aplicar um preset preenche o
formulário no navegador; os campos que dependem da oferta (take específico) caem no padrão quando o take não existe.

painel/dados/_presets.json = {"presets": [{"id", "nome", "criado", "campos": {nome do campo: valor}}]}
"""
import io, json, os, re, time
from motor import config

ARQ = os.path.join(config.RAIZ, "painel", "dados", "_presets.json")
CAMPOS = ("formato", "fmt_alcance", "legenda", "voz", "velocidade", "el_caixinha")
PREFIXOS = ("cx_", "ex_", "tv_", "td_", "nt_", "leg_")


def _ler():
    try: return json.load(io.open(ARQ, encoding="utf-8"))
    except Exception: return {"presets": []}


def _gravar(d):
    os.makedirs(os.path.dirname(ARQ), exist_ok=True)
    json.dump(d, io.open(ARQ, "w", encoding="utf-8"), ensure_ascii=False, indent=1)


def listar(): return list(_ler().get("presets") or [])


def campos_do_form(form):
    """Só os campos do formulário que compõem um preset (nada de copy, nome ou hook, que são da oferta)."""
    out = {}
    for k, v in form.items():
        if k in CAMPOS or k.startswith(PREFIXOS):
            val = (v[0] if isinstance(v, list) else v) or ""
            if k == "hook_take": continue
            out[k] = val
    return out


def salvar(nome, form):
    nome = (nome or "").strip()
    if not nome: return None, u"dê um nome ao preset"
    d = _ler(); ps = d.setdefault("presets", [])
    campos = campos_do_form(form)
    if not campos.get("formato"): return None, u"o formulário não trouxe a configuração (recarregue a página e tente de novo)"
    pid = re.sub(r"[^a-z0-9]+", "-", nome.lower()).strip("-")[:40] or ("p%d" % int(time.time()))
    ps[:] = [p for p in ps if p["id"] != pid]   # mesmo nome = substitui
    p = {"id": pid, "nome": nome, "criado": time.strftime("%Y-%m-%d %H:%M"), "campos": campos}
    ps.append(p); _gravar(d); return p, None


def excluir(pid):
    d = _ler(); antes = len(d.get("presets") or [])
    d["presets"] = [p for p in d.get("presets") or [] if p["id"] != pid]
    if len(d["presets"]) == antes: return u"preset não encontrado"
    _gravar(d); return None


def resumo(p, nomes_formato, nomes_legenda, nome_voz):
    """Uma linha: 'Tela verde só no hook · Marca-texto · Amandoca 1.2x · + caixinha'."""
    c = p.get("campos") or {}
    f = nomes_formato.get(c.get("formato") or "inteiro", c.get("formato") or "inteiro")
    if (c.get("formato") or "inteiro") not in ("inteiro", "noticia"): f += u" só no hook" if (c.get("fmt_alcance") or "hook") == "hook" else u" inteiro"
    partes = [f, nomes_legenda.get(c.get("legenda") or "padrao", c.get("legenda") or "padrao").split(":")[0]]
    if c.get("voz"): partes.append(nome_voz(c["voz"]) or c["voz"])
    try:
        v = float(c.get("velocidade") or 1)
        if v != 1: partes[-1] += u" %.2fx" % v
    except ValueError: pass
    if c.get("el_caixinha"): partes.append(u"+ caixinha")
    return u" · ".join(partes)
