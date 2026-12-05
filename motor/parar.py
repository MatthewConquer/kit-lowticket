# -*- coding: utf-8 -*-
"""Parar o agente de um ticket sem derrubar o despachante.

O erro fácil aqui é matar o GRUPO de processos: o grupo de um agente é o do despachante, que cai junto
(aconteceu em 22/09/2026). Este módulo mata a árvore daquele agente e só ela: o processo cujo comando
casa com `python ... agente.py --ticket <id>` e os descendentes dele (o claude ou o codex que ele abriu).

A lista de processos é injetável para o teste rodar em qualquer sistema, sem tocar em processo de verdade.
"""
import os, re, signal, time

TERM = signal.SIGTERM
KILL = getattr(signal, "SIGKILL", signal.SIGTERM)   # Windows não tem SIGKILL; lá isto é só para o teste


def processos():
    """[(pid, ppid, comando)] do sistema, lendo /proc. Fora do Linux devolve vazio."""
    out = []
    if not os.path.isdir("/proc"): return out
    for nome in os.listdir("/proc"):
        if not nome.isdigit(): continue
        try:
            with open("/proc/%s/cmdline" % nome, "rb") as f:
                cmd = f.read().replace(b"\x00", b" ").decode("utf-8", "replace").strip()
            if not cmd: continue
            with open("/proc/%s/stat" % nome, "rb") as f:
                campos = f.read().decode("utf-8", "replace").rsplit(")", 1)[-1].split()
            ppid = int(campos[1])
        except Exception:
            continue                      # processo morreu no meio da leitura, ou não é nosso
        out.append((int(nome), ppid, cmd))
    return out


def pids_do_ticket(tid, procs=None):
    """Os agentes daquele ticket, e só eles.

    O comando precisa ser um interpretador python rodando o agente.py com --ticket <id> exato: um
    `grep ... --ticket <id>` ou um ticket cujo nome só começa igual não entram."""
    if not tid: return []
    rx = re.compile(r"python[0-9.]*\s+\S*agente\.py\b.*--ticket\s+" + re.escape(tid) + r"(\s|$)")
    return [p for p, _, cmd in (procs if procs is not None else processos()) if rx.search(cmd)]


def arvore(pid, procs):
    """O pid e todos os descendentes dele, das folhas para a raiz (filho morre antes do pai)."""
    filhos = {}
    for p, pp, _ in procs: filhos.setdefault(pp, []).append(p)
    ordem, fila = [], [pid]
    while fila:
        atual = fila.pop(0)
        ordem.append(atual)
        fila.extend(filhos.get(atual, []))
    return list(reversed(ordem))


def parar_ticket(tid, procs=None, matar=None, dormir=None, reler=None, espera=3.0):
    """Mata os agentes do ticket e os filhos deles, com TERM e depois KILL no que resistir.

    Devolve (alvos, teimosos). `procs`, `matar`, `dormir` e `reler` existem para o teste."""
    procs = procs if procs is not None else processos()
    matar = matar or os.kill
    dormir = dormir if dormir is not None else time.sleep
    reler = reler or processos
    alvos = []
    for pid in pids_do_ticket(tid, procs):
        for x in arvore(pid, procs):
            if x not in alvos: alvos.append(x)
    if not alvos: return [], []
    for pid in alvos:
        try: matar(pid, TERM)
        except Exception: pass
    dormir(espera)
    vivos = set(p for p, _, _ in reler())
    teimosos = [p for p in alvos if p in vivos]
    for pid in teimosos:
        try: matar(pid, KILL)
        except Exception: pass
    return alvos, teimosos
