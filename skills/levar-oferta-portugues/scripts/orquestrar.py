# -*- coding: utf-8 -*-
"""Orquestrador dos entregaveis: le o catalogo (references/catalogo.json), prepara a pasta BR de cada um e diz
o que falta.

    python orquestrar.py status                      tabela de todos os entregaveis e em que fase estao
    python orquestrar.py extrair <id>                cria <destino>/origem-pt.json (ou atualiza, preservando o ja traduzido)
    python orquestrar.py pendentes <id> [n]          lista os proximos n segmentos sem traducao (lote para o assistente)
    python orquestrar.py lote <id> <lote.json>       mescla um lote traduzido {origem: PT} no origem-pt.json
    python orquestrar.py aplicar <id>                gera <destino>/prompts (+ refs, PROMPT-CODEX.txt, LEIA-ME-BR.txt)
    python orquestrar.py tudo <id>                   extrair -> (se nada pendente) aplicar

Entrada do catalogo: {"nome", "tipo": "prompts"|"py"|"vb", "origem"|"motor"+"modulos"+"build_br", "destino",
"modo": "aspas"|"linhas", "refs", "codex_pt", "origem": "EN"|"QC"|"BE"|"CH" (opcional), "status"}.
Fases registradas: nao iniciado -> extraido (N pendentes) -> traduzido -> prompts gerados
-> imagens geradas (marcar a mao quando o Codex terminar) -> livro montado.
"""
import io, json, os, re, subprocess, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
AQUI = os.path.dirname(os.path.abspath(__file__))
REF = os.path.join(os.path.dirname(AQUI), "references")
CAT = os.path.join(REF, "catalogo.json")
ROT = os.path.join(REF, "rotulos-br.json")
PY = sys.executable

_DL_PT = os.path.join(os.path.expanduser("~"), "Downloads")  # raiz com que os caminhos do catalogo.json foram gravados
_DL = os.environ.get("OFERTAS_DIR", _DL_PT)  # raiz das pastas de oferta (no servidor: OFERTAS_DIR)


def _p(v):
    """Caminho do catalogo (gravado no Windows) traduzido para esta maquina."""
    if isinstance(v, str) and v.startswith(_DL_PT):
        v = _DL + v[len(_DL_PT):]
        if os.sep != "\\": v = v.replace("\\", os.sep)
    return v


def carregar():
    c = json.load(io.open(CAT, encoding="utf-8"))
    for e in c["entregaveis"].values():
        for k in ("motor", "refs", "destino", "fonte", "codex_pt", "pdf", "paginas"):
            if k in e: e[k] = _p(e[k])
        if isinstance(e.get("vb"), dict) and "ref" in e["vb"]: e["vb"]["ref"] = _p(e["vb"]["ref"])
    return c
def salvar(c):
    json.dump(c, io.open(CAT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
def run(args):
    r = subprocess.run([PY] + args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    print(r.stdout.strip());
    if r.stderr.strip(): print(r.stderr.strip()[-800:])
    return r.returncode

def json_path(e):
    return os.path.join(e["destino"], "origem-pt.json")

def pendentes(e):
    p = json_path(e)
    if not os.path.exists(p): return None
    d = json.load(io.open(p, encoding="utf-8"))
    return [k for k, v in d.items() if not str(v).strip()], len(d)

def cmd_status(c):
    print("%-26s %-42s %-10s %s" % ("id", "entregável", "tipo", "fase"))
    for k, e in c["entregaveis"].items():
        pend = pendentes(e)
        fase = e.get("status", "nao iniciado")
        if pend is not None:
            n, tot = len(pend[0]), pend[1]
            fase = ("traduzido (%d segmentos)" % tot) if n == 0 else ("extraído: %d de %d pendentes" % (n, tot))
            if os.path.isdir(os.path.join(e["destino"], "prompts")) and n == 0:
                fase = "prompts gerados (%d segmentos)" % tot
            if e.get("status") in ("imagens geradas", "livro montado"):
                fase = e["status"]
        print("%-26s %-42s %-10s %s" % (k, e["nome"][:42], e["tipo"], fase))
    if not c["entregaveis"]:
        print("(catálogo vazio: acrescente a peça em references/catalogo.json antes de extrair)")

def cmd_extrair(c, k):
    e = c["entregaveis"][k]
    os.makedirs(e["destino"], exist_ok=True)
    if e["tipo"] == "prompts":
        rc = run([os.path.join(AQUI, "extrair_prompts.py"), e["origem"], json_path(e), "--modo", e.get("modo", "aspas"), "--rotulos", ROT])
    elif e["tipo"] == "vb":
        rc = run([os.path.join(AQUI, "extrair_vb.py"), e["motor"], e["modulos"], json_path(e)])
    else:
        rc = run([os.path.join(AQUI, "extrair_py.py"), e["motor"], e["modulos"], json_path(e)])
    if rc == 0:
        n, tot = pendentes(e)[0], pendentes(e)[1]
        e["status"] = "extraido"; salvar(c)
        print("-> %s: %d segmentos, %d pendentes. Próximo passo: preencher o JSON (pendentes <id> 200)." % (k, tot, len(n)))
    return rc

def cmd_pendentes(c, k, n=200):
    e = c["entregaveis"][k]
    p = pendentes(e)
    if p is None:
        print("ainda não extraído: rode extrair", k); return 1
    lote = p[0][:n]
    print("%d pendentes de %d; lote de %d:" % (len(p[0]), p[1], len(lote)))
    for s in lote: print("  " + s)
    return 0

def cmd_lote(c, k, arq):
    """Mescla um JSON {segmento da origem: PT} (um lote traduzido) no origem-pt.json do entregavel."""
    e = c["entregaveis"][k]
    d = json.load(io.open(json_path(e), encoding="utf-8"))
    lote = json.load(io.open(arq, encoding="utf-8"))
    ok, desconhecidas = 0, []
    for kk, v in lote.items():
        if kk in d:
            if str(v).strip(): d[kk] = v; ok += 1
        else:
            desconhecidas.append(kk)
    json.dump(d, io.open(json_path(e), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    p = pendentes(e)
    print("lote: %d gravados, %d chaves desconhecidas; pendentes agora: %d de %d" % (ok, len(desconhecidas), len(p[0]), p[1]))
    for x in desconhecidas[:10]: print("  ? chave não existe no JSON:", x[:90])
    return 0

def codex_br(e, n_prompts):
    """PROMPT-CODEX.txt da pasta BR: o mesmo pedido da origem, com a pasta e a contagem atualizadas."""
    base = ""
    if e.get("codex_pt") and os.path.exists(e["codex_pt"]):
        base = io.open(e["codex_pt"], encoding="utf-8").read()
    aviso = (u"OBSERVAÇÃO SOBRE O IDIOMA: estes prompts geram a EDIÇÃO EM FRANCÊS do material. Todo texto que "
             u"aparece desenhado nas páginas está em português dentro de cada .txt, com acentos, cedilhas e a tipografia "
             u"portuguesa (espaço antes de ; : ! ? e de %/€, milhar com espaço); as imagens de referência (_REF-*, refs/) "
             u"são da edição em português e servem SÓ como referência de estilo, como cada prompt explica. Se alguma "
             u"página sair com texto em português, gere-a de novo uma vez.\n\n")
    # o catalogo .md da edicao PT (CATALOGO.md etc.) nao vai para a pasta BR: tira a linha que o cita
    base = chr(10).join(l for l in base.split(chr(10)) if ".md" not in l or "PROMPT" in l)
    return aviso + base

def cmd_aplicar(c, k):
    e = c["entregaveis"][k]
    p = pendentes(e)
    if p is None or p[0]:
        print("JSON incompleto: %s pendentes. Preencha antes de aplicar." % (p[0].__len__() if p else "não extraído")); return 1
    dest = os.path.join(e["destino"], "prompts")
    origem = e.get("origem", "EN")
    if e["tipo"] == "vb":
        # motores de vitrine: o aplicar_vb escreve o pacote inteiro (prompts, anexos, PROMPT-CODEX, LEIA-ME)
        args = [os.path.join(AQUI, "aplicar_vb.py"), e["motor"], e["modulos"], e["build_br"], json_path(e), e["destino"],
                "--cfg", json.dumps(e["vb"], ensure_ascii=False), "--origem", origem]
        if e.get("overrides"): args += ["--overrides", os.path.join(e["destino"], e["overrides"])]
        rc = run(args)
        if rc != 0:
            print("-> conferência falhou; nada marcado como gerado."); return rc
        e["status"] = "prompts gerados"; salvar(c)
        print("-> %s: prompts em %s. Rodar: rodar_codex.py \"%s\"" % (k, dest, e["destino"])); return 0
    if e["tipo"] == "prompts":
        rc = run([os.path.join(AQUI, "aplicar_prompts.py"), e["origem"], dest, json_path(e), ROT, "--modo", e.get("modo", "aspas"), "--origem", origem])
    else:
        rc = run([os.path.join(AQUI, "aplicar_py.py"), e["motor"], e["modulos"], e["build_br"], json_path(e), dest, "--origem", origem])
        if rc == 0 and e.get("refs") and os.path.isdir(e["refs"]):
            import shutil
            for f in os.listdir(e["refs"]):
                if f.startswith("_REF") or f == "_MANIFESTO.csv": shutil.copy(os.path.join(e["refs"], f), os.path.join(dest, f))
    if rc != 0:
        print("-> conferência falhou; nada marcado como gerado."); return rc
    if e["tipo"] == "prompts" and e.get("refs") and os.path.isdir(e["refs"]):
        import shutil
        alvo = os.path.join(e["destino"], os.path.basename(e["refs"]))
        if os.path.isdir(alvo): shutil.rmtree(alvo)
        shutil.copytree(e["refs"], alvo)      # mesmo layout da pasta da origem: prompts/ e refs/ irmas
    n = len([f for f in os.listdir(dest) if f.endswith(".txt")])
    io.open(os.path.join(e["destino"], "PROMPT-CODEX.txt"), "w", encoding="utf-8").write(codex_br(e, n))
    io.open(os.path.join(e["destino"], "LEIA-ME-BR.txt"), "w", encoding="utf-8").write(
        u"%s · EDIÇÃO EM FRANCÊS (referência %s)\n\nprompts/         %d prompts .txt em português + referências de estilo da edição PT\n"
        u"origem-pt.json       fonte de verdade: segmento da origem -> PT (edite aqui e rode o orquestrador de novo)\n"
        u"PROMPT-CODEX.txt o pedido para colar no Codex junto com a pasta prompts/\nsaida/           onde o Codex grava as páginas geradas\n\n"
        u"Conferências que passaram: números idênticos ao PT (milhar com espaço, decimal com vírgula), sem palavra em português, sem R$, sem regionalismo fora do país.\n"
        u"Depois das imagens: conferir 3 páginas contra o .txt (rótulos em PT, números, acentos e cedilhas em caixa alta, nenhum texto estrangeiro copiado da referência),\n"
        u"depois montar o livro BR e só então os mockups e o carrossel da página de vendas.\n"
        % (e["nome"], origem, n))
    e["status"] = "prompts gerados"; salvar(c)
    print("-> %s: %d prompts em %s. Colar no Codex: PROMPT-CODEX.txt + pasta prompts/." % (k, n, dest))
    return 0

if __name__ == "__main__":
    c = carregar()
    cmd = sys.argv[1] if len(sys.argv) > 1 else "status"
    if cmd == "status":
        cmd_status(c)
    elif cmd in ("extrair", "pendentes", "aplicar", "tudo", "lote"):
        k = sys.argv[2]
        if k not in c["entregaveis"]:
            print("id desconhecido; ids:", ", ".join(c["entregaveis"])); sys.exit(1)
        if cmd == "extrair": sys.exit(cmd_extrair(c, k))
        if cmd == "pendentes": sys.exit(cmd_pendentes(c, k, int(sys.argv[3]) if len(sys.argv) > 3 else 200))
        if cmd == "lote": sys.exit(cmd_lote(c, k, sys.argv[3]))
        if cmd == "aplicar": sys.exit(cmd_aplicar(c, k))
        if cmd_extrair(c, k) == 0 and not pendentes(c["entregaveis"][k])[0]:
            sys.exit(cmd_aplicar(carregar(), k))
    else:
        print(__doc__)
