# -*- coding: utf-8 -*-
"""Catálogos de estilo para a tela de escolha: cofres do entregaveis-vault e famílias do arsenal de mockups."""
import io, os, re
from motor import config
from painel import dados as D

ARSENAL = os.path.join(config.OFERTAS_DIR, "ARSENAL - Mockups")
CATALOGO_ARSENAL = os.path.join(config.SKILLS_DIR, "arsenal-de-mockups", "references", "catalogo.md")


def _linhas_tabela(md):
    """Linhas de tabela markdown -> listas de células (pula cabeçalho e separador)."""
    out = []
    for l in md.splitlines():
        if not l.startswith("|"): continue
        cels = [c.strip() for c in l.strip().strip("|").split("|")]
        if all(re.match(r"^:?-{2,}:?$", c) for c in cels if c): continue
        out.append(cels)
    return out


def estilos_vault():
    """[{cofre, nome, tipo, formato, publico, densidade, resumo, refs:[caminhos]}] de todos os estilos/*/INDEX.md."""
    raiz = os.path.join(config.VAULT_DIR, "estilos")
    out = []
    if not os.path.isdir(raiz): return out
    for cofre in sorted(os.listdir(raiz)):
        idx = os.path.join(raiz, cofre, "INDEX.md")
        if not os.path.exists(idx): continue
        md = D.ler(idx)
        resumos = {}
        for m in re.finditer(r"^## (\S+)\s*\n(.*?)(?=^## |\Z)", md, re.S | re.M):
            resumos[m.group(1)] = re.sub(r"\*\*|`", "", m.group(2)).strip().split("\n")[0][:220]
        for cels in _linhas_tabela(md):
            if len(cels) < 2 or cels[0].lower().startswith("estilo"): continue
            m = re.match(r"\[([^\]]+)\]", cels[0]); nome = m.group(1) if m else cels[0]
            pasta = os.path.join(raiz, cofre, nome)
            if not os.path.isdir(pasta): continue
            refs = D.imagens(os.path.join(pasta, "refs", "paginas"), max_n=4) or D.imagens(os.path.join(pasta, "refs"), max_n=4)
            out.append({"cofre": cofre, "nome": nome, "tipo": cels[1] if len(cels) > 1 else "", "formato": re.sub(r"\*", "", cels[2]) if len(cels) > 2 else "",
                        "publico": cels[3] if len(cels) > 3 else "", "densidade": cels[4] if len(cels) > 4 else "",
                        "resumo": resumos.get(nome, ""), "refs": refs, "pasta": pasta})
    return out


def rel_vault(p):
    return os.path.relpath(p, config.VAULT_DIR).replace("\\", "/")


def _descricoes_arsenal():
    d = {}
    if not os.path.exists(CATALOGO_ARSENAL): return d
    for cels in _linhas_tabela(D.ler(CATALOGO_ARSENAL)):
        if len(cels) >= 2 and cels[0].startswith("`"):
            chave = cels[0].strip("`")
            d[chave] = re.sub(r"\*\*|`", "", cels[-1])[:200]
    return d


def arsenal():
    """{'principal': [{familia, chave, arquivo}], 'bonus': [{familia, itens:[{chave, arquivo, desc}]}], 'completo': [{n, chave, arquivo}]}"""
    desc = _descricoes_arsenal()
    out = {"principal": [], "bonus": [], "completo": []}
    if not os.path.isdir(ARSENAL): return out
    for fam in sorted(os.listdir(os.path.join(ARSENAL, "01-principal")) if os.path.isdir(os.path.join(ARSENAL, "01-principal")) else []):
        for f in D.imagens(os.path.join(ARSENAL, "01-principal", fam)):
            ch = os.path.splitext(os.path.basename(f))[0]
            out["principal"].append({"familia": fam.replace("familia-", ""), "chave": ch, "arquivo": f, "desc": desc.get(ch, "")})
    for fam in sorted(os.listdir(os.path.join(ARSENAL, "02-bonus")) if os.path.isdir(os.path.join(ARSENAL, "02-bonus")) else []):
        itens = [{"chave": os.path.splitext(os.path.basename(f))[0], "arquivo": f, "desc": desc.get(os.path.splitext(os.path.basename(f))[0], "")}
                 for f in D.imagens(os.path.join(ARSENAL, "02-bonus", fam))]
        if itens: out["bonus"].append({"familia": fam.replace("familia-", ""), "itens": itens})
    for arr in sorted(os.listdir(os.path.join(ARSENAL, "03-completo")) if os.path.isdir(os.path.join(ARSENAL, "03-completo")) else []):
        m = re.match(r"(\d+)-bonus", arr); n = int(m.group(1)) if m else 0
        for f in D.imagens(os.path.join(ARSENAL, "03-completo", arr)):
            ch = os.path.splitext(os.path.basename(f))[0]
            out["completo"].append({"n": n, "arranjo": arr, "chave": ch, "arquivo": f, "desc": desc.get(ch, "")})
    return out


def chave_do_concorrente(t):
    """A chave do concorrente desta oferta ('dominio.com/caminho'), ou '' quando o ticket não tem URL."""
    from motor import urls as U
    return U.chave_concorrente(((t or {}).get("entrada") or {}).get("url_concorrente") or "")


def estilo_do_concorrente(chave_estilo, chave_conc):
    """True quando o ESTILO.md desse estilo do cofre diz que as referências vieram daquele concorrente.

    É o caso de um estilo ingerido do entregável dele: usar é a mesma decisão de copiar o entregável."""
    from motor import urls as U
    if not chave_conc or not chave_estilo or chave_estilo == "concorrente": return False
    cofre, _, nome = chave_estilo.partition("/")
    if not nome: return False
    return U.cita_concorrente(D.ler(os.path.join(config.VAULT_DIR, "estilos", cofre, nome, "ESTILO.md")), chave_conc)


def _git(pasta, msg):
    import subprocess
    subprocess.run(["git", "-C", pasta, "add", "-A"], capture_output=True)
    subprocess.run(["git", "-C", pasta, "commit", "-q", "-m", msg], capture_output=True)
    subprocess.run(["git", "-C", pasta, "push", "-q"], capture_output=True)


def excluir_vault(cofre, nome):
    """Apaga o estilo do cofre (pasta + linha e seção do INDEX.md) e publica no repositório do cofre."""
    import shutil
    raiz = os.path.join(config.VAULT_DIR, "estilos", cofre)
    pasta = os.path.join(raiz, nome)
    if not os.path.isdir(pasta): return u"estilo não encontrado"
    shutil.rmtree(pasta)
    idx = os.path.join(raiz, "INDEX.md")
    if os.path.exists(idx):
        md = D.ler(idx)
        linhas = [l for l in md.splitlines() if not (l.startswith("|") and ("[%s](" % nome) in l)]
        md2 = "\n".join(linhas)
        md2 = re.sub(r"^## %s\s*\n.*?(?=^## |\Z)" % re.escape(nome), "", md2, flags=re.S | re.M)
        io.open(idx, "w", encoding="utf-8").write(md2.rstrip("\n") + "\n")
    _git(raiz, "remove estilo %s (pelo painel)" % nome)
    return None


def excluir_arsenal(tipo, chave):
    """Apaga uma peça do arsenal: principal (arquivo), bonus (família inteira), completo (arquivo). Publica no repositório."""
    import shutil
    a = arsenal()
    alvo = None
    if tipo == "principal": alvo = next((x["arquivo"] for x in a["principal"] if x["chave"] == chave), None)
    elif tipo == "completo": alvo = next((x["arquivo"] for x in a["completo"] if x["chave"] == chave), None)
    elif tipo == "bonus":
        for c in ("familia-" + chave, chave):
            if os.path.isdir(os.path.join(ARSENAL, "02-bonus", c)): alvo = os.path.join(ARSENAL, "02-bonus", c)
    if not alvo or not os.path.exists(alvo): return u"peça não encontrada"
    if os.path.isdir(alvo): shutil.rmtree(alvo)
    else:
        os.remove(alvo)
        pai = os.path.dirname(alvo)
        if not os.listdir(pai): os.rmdir(pai)
    _git(ARSENAL, "remove %s %s (pelo painel)" % (tipo, chave))
    return None


def mover_arsenal(tipo, chave, destino, sub=""):
    """Move uma peça do arsenal para outra categoria e publica. tipo/destino: principal | bonus | completo.
    sub = família (pasta) para principal/bonus, ou quantidade de bônus para completo. Uma família de bônus move inteira."""
    import shutil
    a = arsenal()
    if destino not in ("principal", "bonus", "completo") or destino == tipo: return u"destino inválido"
    arquivos = []
    if tipo == "principal": arquivos = [x["arquivo"] for x in a["principal"] if x["chave"] == chave]
    elif tipo == "completo": arquivos = [x["arquivo"] for x in a["completo"] if x["chave"] == chave]
    elif tipo == "bonus": arquivos = [i["arquivo"] for fam in a["bonus"] if fam["familia"] == chave for i in fam["itens"]]
    if not arquivos: return u"peça não encontrada"
    familia_atual = os.path.basename(os.path.dirname(arquivos[0])).replace("familia-", "")
    if destino == "completo":
        try: n = int(re.sub(r"\D", "", sub or "") or 6)
        except Exception: n = 6
        pasta = os.path.join(ARSENAL, "03-completo", "%02d-bonus" % n)
    else:
        fam = re.sub(r"[^a-z0-9-]+", "-", (sub or familia_atual).lower().replace("familia-", "")).strip("-") or familia_atual
        pasta = os.path.join(ARSENAL, "01-principal" if destino == "principal" else "02-bonus", "familia-" + fam)
    os.makedirs(pasta, exist_ok=True)
    for f in arquivos:
        alvo = os.path.join(pasta, os.path.basename(f))
        if os.path.exists(alvo): return u"já existe %s em %s" % (os.path.basename(f), os.path.relpath(pasta, ARSENAL))
        shutil.move(f, alvo)
        pai = os.path.dirname(f)
        if os.path.isdir(pai) and not os.listdir(pai): os.rmdir(pai)
    _git(ARSENAL, "move %s %s -> %s (pelo painel)" % (tipo, chave, os.path.relpath(pasta, ARSENAL).replace("\\", "/")))
    return None


_ULTIMA_ATUALIZACAO = [0]


def atualizar_acervos(forcar=False):
    """git pull do vault (motor e cofres, via sincronizar puxar), do arsenal e das skills. Aceita no máximo 1 vez a cada 10 min, salvo forçado."""
    import subprocess, sys, time
    if not forcar and time.time() - _ULTIMA_ATUALIZACAO[0] < 600: return u"acervos conferidos há menos de 10 min"
    _ULTIMA_ATUALIZACAO[0] = time.time()
    saidas = []
    sinc = os.path.join(config.VAULT_DIR, "motor", "sincronizar.py")
    if os.path.exists(sinc):
        r = subprocess.run([sys.executable, sinc, "puxar"], capture_output=True, text=True, cwd=config.VAULT_DIR, timeout=120)
        saidas.append(u"vault: " + (r.stdout.strip().splitlines() or [u"ok"])[-1][:120])
    for nome, pasta in ((u"arsenal", ARSENAL), (u"skills", config.SKILLS_DIR)):
        if os.path.isdir(os.path.join(pasta, ".git")):
            r = subprocess.run(["git", "-C", pasta, "pull", "--ff-only", "-q"], capture_output=True, text=True, timeout=120)
            saidas.append(u"%s: %s" % (nome, u"atualizado" if r.returncode == 0 else (r.stderr.strip()[-120:] or u"falhou")))
    return u" · ".join(saidas) or u"nada a atualizar"
