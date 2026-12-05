# -*- coding: utf-8 -*-
"""Publica no repositório de skills um arquivo que o agente escreveu lá (glossário de nicho, por exemplo).

    python3 motor/publicar_skill.py "<mensagem>" <arquivo> [<arquivo>...]

O agente não inventa comandos git: chama isto. Faz add dos arquivos indicados, commit, pull --rebase e
push. Arquivo fora do repositório de skills é recusado. Sem mudança, não commita e devolve 0.

O caminho pode vir por ~/.claude/skills/<skill>/... (o link) ou pelo repositório direto: os dois
resolvem para o mesmo arquivo.
"""
import os, subprocess, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor import config


def _git(*a, **kw):
    rodar = kw.get("rodar") or subprocess.run
    p = rodar(["git", "-C", kw.get("repo") or config.SKILLS_DIR] + list(a), capture_output=True, text=True,
              encoding="utf-8", errors="replace")
    return p.returncode, ((p.stdout or "") + (p.stderr or "")).strip()


def dentro_do_repo(caminho, repo=None):
    """O caminho real do arquivo dentro do repositório de skills, ou "" se ele está fora."""
    repo = os.path.realpath(repo or config.SKILLS_DIR)
    real = os.path.realpath(caminho)
    if real == repo or not real.startswith(repo + os.sep): return ""
    return os.path.relpath(real, repo)


def publicar(mensagem, arquivos, repo=None, push=True, rodar=None):
    """Devolve (codigo, relatorio). Código 0 = publicado ou nada a publicar."""
    repo = repo or config.SKILLS_DIR
    rels, fora = [], []
    for a in arquivos:
        rel = dentro_do_repo(a, repo)
        if not rel: fora.append(a)
        elif not os.path.exists(os.path.join(repo, rel)): fora.append(a)
        else: rels.append(rel.replace(os.sep, "/"))
    if fora: return 1, u"fora do repositório de skills (ou inexistente): " + u", ".join(fora)
    if not rels: return 1, u"nenhum arquivo indicado"
    rc, out = _git("add", *rels, repo=repo, rodar=rodar)
    if rc: return 1, u"git add falhou: " + out
    rc, out = _git("status", "--porcelain", "--", *rels, repo=repo, rodar=rodar)
    if not out.strip(): return 0, u"nada mudou nesses arquivos; já estava publicado"
    rc, out = _git("commit", "-m", mensagem, "--", *rels, repo=repo, rodar=rodar)
    if rc: return 1, u"git commit falhou: " + out
    if not push: return 0, u"commitado (sem push): " + u", ".join(rels)
    rc, out = _git("pull", "--rebase", repo=repo, rodar=rodar)
    if rc: return 1, u"git pull --rebase falhou (resolva no servidor): " + out
    rc, out = _git("push", repo=repo, rodar=rodar)
    if rc: return 1, u"git push falhou: " + out
    return 0, u"publicado: " + u", ".join(rels)


def main(argv):
    if len(argv) < 3:
        print(u"uso: publicar_skill.py \"<mensagem>\" <arquivo> [<arquivo>...]"); return 1
    rc, rel = publicar(argv[1], argv[2:])
    print(rel)
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv))
