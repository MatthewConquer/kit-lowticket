# -*- coding: utf-8 -*-
"""Sincroniza o vault com o GitHub: o motor (esta pasta) e cada cofre de estilos em estilos/<dono>/.
A skill chama isto sozinha: `puxar` antes de usar qualquer estilo, `publicar` depois de ingerir ou alterar.

    python sincronizar.py puxar                    traz o que os outros publicaram (motor + todos os cofres)
    python sincronizar.py publicar "mensagem"      commit + push do que mudou (motor + cofres onde há escrita)
    python sincronizar.py status                   o que está diferente do GitHub, repositório por repositório
    python sincronizar.py entrar <url> [nome]      clona o cofre de outra pessoa em estilos/<nome>/ (leitura basta)
    python sincronizar.py criar <nome> [url]       cria o SEU cofre em estilos/<nome>/ (INDEX.md vazio); com url,
                                                   liga ao repositório remoto vazio e faz o primeiro push

O motor nunca versiona estilos/ (está no .gitignore): cada cofre é um repositório próprio, privado de quem o
criou. Você vê os cofres a que te deram acesso; ninguém vê o seu sem você adicionar a pessoa no GitHub.

Cofre de que você só tem leitura: `puxar` atualiza; `publicar` avisa e deixa a alteração local (commit feito).
Conflito (os dois editaram o mesmo arquivo): o script para e mostra; resolver a mão e `publicar` de novo.
Nunca usa --force.
"""
import io, os, re, subprocess, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ESTILOS = os.path.join(RAIZ, "estilos")

INDEX_VAZIO = u"""# Catálogo de Estilos: {nome}

| Estilo | Tipo de peça | Formato | Público | Densidade | Refs |
|---|---|---|---|---|---|
"""
GITIGNORE_COFRE = u"__pycache__/\n*.pyc\n.DS_Store\nThumbs.db\n"


def run(repo, *args):
    p = subprocess.run(["git", "-C", repo] + list(args), capture_output=True, text=True, encoding="utf-8", errors="replace")
    return p.returncode, (p.stdout + p.stderr).strip()


def git(repo, *args):
    rc, out = run(repo, *args)
    if rc:
        print(out); sys.exit(rc)
    return out


def _repo_proprio(caminho):
    """`caminho` e a RAIZ de um repositorio git, e nao uma pasta dentro de outro?

    `git rev-parse --show-toplevel` responde o repositorio que CONTEM o caminho, entao comparar o
    topo com o proprio caminho e o unico jeito de distinguir "tenho um .git" de "estou dentro do
    .git de alguem"."""
    if not os.path.isdir(os.path.join(caminho, ".git")):
        return False
    try:
        r = subprocess.run(["git", "-C", caminho, "rev-parse", "--show-toplevel"],
                           capture_output=True, text=True)
    except Exception:
        return False
    topo = (r.stdout or "").strip()
    return bool(topo) and os.path.realpath(topo) == os.path.realpath(caminho)


def repos():
    """(nome, caminho) do motor e de cada cofre em estilos/<dono>/ que seja um repositório git."""
    # O "motor" so entra se RAIZ for a RAIZ de um repositorio git PROPRIO. Dentro do kit este
    # diretorio e um LINK para `skills/entregaveis-vault`, e `git -C` daqui sobe ate o `.git` mais
    # proximo -- o do KIT. Sem esta guarda o `_publicar` fazia `git add -A` + commit + push no
    # repositorio de quem instalou, a cada ciclo do agente: com remoto, publicava o estado da
    # operacao dele; sem permissao, deixava um commit local, e dai o `git pull --ff-only` do motor
    # nunca mais avancava -- em silencio, matando a auto-atualizacao que e a razao de ser da forma
    # de instalacao recomendada.
    lista = [("motor", RAIZ)] if _repo_proprio(RAIZ) else []
    if os.path.isdir(ESTILOS):
        for d in sorted(os.listdir(ESTILOS)):
            c = os.path.join(ESTILOS, d)
            if os.path.isdir(os.path.join(c, ".git")):
                lista.append(("estilos/" + d, c))
    return lista


def sujo(repo):
    return run(repo, "status", "--porcelain")[1]


def tem_remoto(repo):
    return run(repo, "remote")[1] != ""


def _sem_escrita(out):
    o = out.lower()
    return "403" in o or "permission" in o or "denied" in o or "not permitted" in o


def puxar():
    for nome, repo in repos():
        if sujo(repo):
            print(u"[%s] há alterações locais não publicadas; publicando antes de puxar" % nome)
            _publicar(nome, repo, u"alterações locais antes de sincronizar")
        if not tem_remoto(repo):
            print(u"[%s] sem remoto configurado; só local" % nome); continue
        rc, out = run(repo, "pull", "--ff-only")
        if rc:
            rc, out = run(repo, "pull", "--rebase")
            if rc:
                print(u"[%s] conflito ao puxar; resolva a mão e publique de novo:\n%s" % (nome, out)); sys.exit(rc)
        print(u"[%s] %s" % (nome, out.splitlines()[-1] if out else u"já atualizado"))


def _publicar(nome, repo, msg):
    git(repo, "add", "-A")
    if not sujo(repo):
        print(u"[%s] nada a publicar" % nome); return
    git(repo, "commit", "-q", "-m", msg or u"atualiza o vault")
    if not tem_remoto(repo):
        print(u"[%s] commit local; sem remoto configurado" % nome); return
    rc, out = run(repo, "push")
    if rc and ("rejected" in out or "fetch first" in out or "non-fast-forward" in out):
        print(u"[%s] push recusado (o outro publicou antes); puxando e tentando de novo" % nome)
        rc2, out2 = run(repo, "pull", "--rebase")
        if rc2:
            print(out2); sys.exit(rc2)
        rc, out = run(repo, "push")
    if rc and _sem_escrita(out):
        print(u"[%s] sem permissão de escrita neste cofre; a alteração fica só local (commit feito)" % nome); return
    if rc:
        print(out); sys.exit(rc)
    print(u"[%s] publicado" % nome)


def publicar(msg):
    for nome, repo in repos():
        _publicar(nome, repo, msg)


def status():
    for nome, repo in repos():
        if tem_remoto(repo):
            run(repo, "fetch", "--quiet")
            rc, ab = run(repo, "rev-list", "--left-right", "--count", "HEAD...@{u}")
            frente, atras = ab.split() if not rc and ab else ("?", "?")
            remoto = u"à frente %s · atrás %s" % (frente, atras)
        else:
            remoto = u"sem remoto"
        ramo = run(repo, "rev-parse", "--abbrev-ref", "HEAD")[1]
        s = sujo(repo)
        print(u"[%s] %s · %s · %s" % (nome, ramo, remoto, (u"%d arquivo(s) alterado(s)" % len(s.splitlines())) if s else u"limpo"))
        if s:
            print(u"   " + s.replace(u"\n", u"\n   "))


def entrar(url, nome=None):
    if not nome:
        nome = re.sub(r"\.git$", "", url.rstrip("/").split("/")[-1])
        nome = re.sub(r"^vault-estilos-", "", nome)
    dest = os.path.join(ESTILOS, nome)
    if os.path.exists(dest):
        print(u"já existe: %s" % dest); sys.exit(1)
    os.makedirs(ESTILOS, exist_ok=True)
    rc, out = run(RAIZ, "clone", url, dest)
    if rc:
        print(out); sys.exit(rc)
    print(u"cofre '%s' pronto em estilos/%s (%d estilo(s))" % (nome, nome, len(_estilos(dest))))


def _estilos(cofre):
    return [d for d in sorted(os.listdir(cofre)) if os.path.exists(os.path.join(cofre, d, "ESTILO.md"))]


def criar(nome, url=None):
    dest = os.path.join(ESTILOS, nome)
    if os.path.isdir(os.path.join(dest, ".git")):
        print(u"já existe um cofre em estilos/%s" % nome); sys.exit(1)
    os.makedirs(dest, exist_ok=True)
    git(dest, "init", "-q", "-b", "main")
    idx = os.path.join(dest, "INDEX.md")
    if not os.path.exists(idx):
        io.open(idx, "w", encoding="utf-8", newline="\n").write(INDEX_VAZIO.format(nome=nome))
    io.open(os.path.join(dest, ".gitignore"), "w", encoding="utf-8", newline="\n").write(GITIGNORE_COFRE)
    git(dest, "add", "-A")
    git(dest, "commit", "-q", "-m", u"cria o cofre de estilos de %s" % nome)
    if url:
        git(dest, "remote", "add", "origin", url)
        rc, out = run(dest, "push", "-u", "origin", "main")
        if rc:
            print(out); sys.exit(rc)
        print(u"cofre '%s' criado em estilos/%s e publicado em %s" % (nome, nome, url))
    else:
        print(u"cofre '%s' criado em estilos/%s (só local). Para publicar: crie um repositório PRIVADO vazio no GitHub e rode:" % (nome, nome))
        print(u"  git -C \"%s\" remote add origin <url>" % dest)
        print(u"  git -C \"%s\" push -u origin main" % dest)


if __name__ == "__main__":
    a = sys.argv[1:]
    if not a or a[0] not in ("puxar", "publicar", "status", "entrar", "criar"):
        print(__doc__); sys.exit(2)
    if a[0] == "puxar":
        puxar()
    elif a[0] == "publicar":
        publicar(u" ".join(a[1:]))
    elif a[0] == "status":
        status()
    elif a[0] == "entrar":
        if len(a) < 2:
            print(u"uso: sincronizar.py entrar <url> [nome]"); sys.exit(2)
        entrar(a[1], a[2] if len(a) > 2 else None)
    elif a[0] == "criar":
        if len(a) < 2:
            print(u"uso: sincronizar.py criar <nome> [url]"); sys.exit(2)
        criar(a[1], a[2] if len(a) > 2 else None)
