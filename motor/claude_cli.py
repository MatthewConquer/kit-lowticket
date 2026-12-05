# -*- coding: utf-8 -*-
"""Roda um passo no Claude Code em modo não interativo (`claude -p`), com login do plano (sem API).

As skills ficam em ~/.claude/skills (links do repositório skills): o prompt do passo as invoca pelo nome.
Devolve dict: ok, limite, texto, sessao, custo_turnos, bruto.
"""
import io, json, os, shutil, subprocess, time
from . import limites, config, contas

CLAUDE = shutil.which("claude") or "claude"


def rodar(prompt, cwd, max_turnos=60, timeout=3 * 3600, log=None, sessao=None):
    cmd = [CLAUDE, "-p", "--output-format", "json", "--dangerously-skip-permissions", "--max-turns", str(max_turnos)]
    if config.MODELO_CLAUDE: cmd += ["--model", config.MODELO_CLAUDE]
    if sessao: cmd += ["--resume", sessao]
    conta = contas.escolher("claude")
    if not conta:
        # nenhuma conta livre (todas desativadas, sem login ou no limite): o agente trata como limite e espera
        seg = contas.proxima_liberacao("claude")
        return {"ok": False, "limite": True, "sem_conta": True, "texto": u"nenhuma conta do Claude disponível (%s)" % (u"a próxima volta em %d min" % (seg // 60) if seg else u"todas desativadas ou sem login"),
                "sessao": None, "turnos": 0, "bruto": "", "minutos": 0, "conta": None}
    t0 = time.time()
    try:
        with contas.Uso("claude", conta):
            p = subprocess.run(cmd, input=prompt.encode("utf-8"), capture_output=True, cwd=cwd, timeout=timeout, env=contas.env_para("claude", conta))
        out, err, rc = p.stdout.decode("utf-8", "replace"), p.stderr.decode("utf-8", "replace"), p.returncode
    except subprocess.TimeoutExpired:
        out, err, rc = "", u"tempo esgotado (%d s)" % timeout, 124
    r = {"ok": False, "limite": False, "texto": "", "sessao": None, "turnos": 0, "bruto": out[-4000:] + err[-2000:],
         "minutos": round((time.time() - t0) / 60, 1), "conta": conta["id"]}
    try:
        j = json.loads(out.strip().splitlines()[-1]) if out.strip() else {}
    except Exception:
        j = {}
    r["texto"] = j.get("result") or out or err
    r["sessao"] = j.get("session_id")
    r["turnos"] = j.get("num_turns", 0)
    r["ok"] = rc == 0 and not j.get("is_error") and j.get("subtype", "success") == "success"
    # limite de verdade = chamada falhou (ou resposta curta) com a mensagem de limite; resposta longa e ok que
    # apenas cita "rate limit" no conteúdo (ex.: um PROMPT-CODEX ecoado) não é limite
    r["limite"] = (not r["ok"] or len(r["texto"]) < 800) and (limites.eh_limite(r["texto"][-1500:]) or limites.eh_limite(err[-1500:]))
    if r["limite"]:
        r["ok"] = False
        contas.marcar_limite("claude", conta, limites.segundos_ate_reabrir(r["texto"][-1500:] + err[-1500:]), r["texto"][-300:] or err[-300:])
    if log:
        with io.open(log, "a", encoding="utf-8") as f:
            f.write(u"\n===== claude -p  %s  conta=%s  rc=%s  ok=%s  limite=%s  turnos=%s  %.1f min\n--- prompt\n%s\n--- resposta\n%s\n"
                    % (time.strftime("%Y-%m-%d %H:%M:%S"), conta["nome"], rc, r["ok"], r["limite"], r["turnos"], r["minutos"], prompt, r["texto"][-6000:]))
            if err.strip(): f.write(u"--- stderr\n%s\n" % err[-2000:])
    return r
