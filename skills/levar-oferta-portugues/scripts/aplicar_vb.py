# -*- coding: utf-8 -*-
"""Gera o pacote BR (prompts/ + anexos/ + saida/ + PROMPT-CODEX.txt + LEIA-ME.txt) de um motor de vitrine
(_vb_build: bonus e order bumps com vitrine de produtos): traduz as PAGINAS pelo JSON, aplica as
paginas substituidas (--overrides), converte o milhar, insere a tipografia brasileira, confere que os numeros
nao mudaram e escreve os prompts com o build BR (_vb_build_br / _oh_build_br).

    python aplicar_vb.py <pasta_do_motor> <modulos csv> <build_br> <origem-pt.json> <pasta_base_BR> --cfg '<json>' [--origem EN|ES|FR] [--overrides <arquivo.py>]

cfg (json): {"pacote": "bonus"|"bump", "oferta": "exemplo", "ref": "<png de referencia>",
             "produto": "Plan du Rayon Rentable pour Primeurs",
             "rotulo": "Fiches de Conservation du Rayon" (bump), "prefixo": "FP" (bump)}
overrides (py): OVERRIDES = {"<modulo>:<slug da origem>": dict(pagina BR completa, com slug novo)}: pagina cujo
             conteudo foi ADAPTADO (produto trocado); nao passa pela conferencia de numeros e e' listada no LEIA-ME.
"""
import copy, importlib, io, json, os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
sys.path.insert(0, os.path.join(os.path.expanduser("~"), ".claude", "skills", "pacote-codex", "scripts"))
import vb_comum as V
import pt_comum as F
from pacote import Pacote
from conferir_pt import conferir

pasta, mods, build_nome, js, base = sys.argv[1:6]
argv = sys.argv[6:]
def opt(n, d=None): return argv[argv.index(n) + 1] if n in argv else d
cfg = json.loads(opt("--cfg", "{}"))
origem = F.origem_de(opt("--origem", "EN"))
ov_path = opt("--overrides")
sys.path.insert(0, pasta)
T = json.load(io.open(js, encoding="utf-8"))
vazios = [k for k, v in T.items() if not str(v).strip()]
if vazios:
    print("SEM TRADUÇÃO (%d), abortando:" % len(vazios)); [print("  -", k[:90]) for k in vazios[:30]]; sys.exit(1)
build = importlib.import_module(build_nome)
OV = {}
if ov_path:
    import importlib.util
    spec = importlib.util.spec_from_file_location("_ov", ov_path); m_ov = importlib.util.module_from_spec(spec); spec.loader.exec_module(m_ov)
    OV = m_ov.OVERRIDES

conv = lambda t: F.tipografia(F.conv_num(t))
faltam, usados = set(), set()
def tr(t):
    k = t.strip()
    if F.SO_NUMERO.fullmatch(k): return conv(t)
    if k in T:
        usados.add(k); return conv(T[k])
    faltam.add(k); return t

P = Pacote(base, ofertas=None)
P.limpar_prompts()
ref = P.anexo(cfg["ref"], "_REF-pagina-01.png")
oferta = cfg.get("oferta", "exemplo")
etapas, riscos, falhas_num, substituidas, series, seq = [], [], [], [], [], 0
mods_l = [importlib.import_module(m.strip()) for m in mods.split(",")]
total_prev = sum(len(m.PAGINAS) for m in mods_l)
for i, mod in enumerate(mods_l, 1):
    nome_br = tr(mod.NOME) if getattr(mod, "NOME", None) else u""
    grupo_br = tr(mod.GRUPO) if getattr(mod, "GRUPO", None) else nome_br
    for j, p in enumerate(mod.PAGINAS, 1):
        chave = "%s:%s" % (mod.__name__, p["slug"])
        if chave in OV:
            # pagina ja em PT; so os rotulos fixos do molde (ficha()/sintoma(), no idioma de origem) passam pelo JSON
            q = V.traduzir(OV[chave], lambda t: conv(T[t.strip()]) if t.strip() in T else t)
            substituidas.append((chave, q["slug"]))
        else:
            q = V.traduzir(p, tr)
            if F.valores(json.dumps({k: v for k, v in p.items() if k != "ancora"}, ensure_ascii=False)) != \
               F.valores(json.dumps({k: v for k, v in q.items() if k != "ancora"}, ensure_ascii=False)):
                falhas_num.append(chave)
        for s in V.segmentos(q):
            for nome, ctx in F.riscos(s, origem, desenhado=True): riscos.append((chave, nome, s[:80]))
        seq += 1
        if cfg["pacote"] == "bonus":
            corpo = build.prompt(oferta, i, nome_br, j, len(mod.PAGINAS), q)
            tit = u"Bonus %d, page %d of %d: %s" % (i, j, len(mod.PAGINAS), nome_br)
            os.makedirs(os.path.join(base, "saida", "B%d" % i), exist_ok=True)
            nome = P.prompt("B%d" % i, j, len(mod.PAGINAS), q["slug"], tit, [ref], "1024x1536", "opaco", corpo)
            etapas.append(u"%d. %s (Bonus %d, página %d de %d)" % (seq, nome[:-4], i, j, len(mod.PAGINAS)))
        else:
            corpo = build.prompt(cfg["rotulo"], seq, total_prev, q)
            tit = u"%s, feuille %d sur %d : %s" % (cfg["rotulo"], seq, total_prev, u" ".join(q["titulo"]))
            os.makedirs(os.path.join(base, "saida", cfg["prefixo"]), exist_ok=True)
            nome = P.prompt(cfg["prefixo"], seq, total_prev, q["slug"], tit, [ref], "1024x1536", "opaco", corpo, rotulo=u"FOLHA")
            etapas.append(u"%d. %s (%s)" % (seq, nome[:-4], grupo_br))
    series.append(u"  %-8s %-48s %2d páginas" % (("B%d" % i) if cfg["pacote"] == "bonus" else grupo_br, nome_br, len(mod.PAGINAS)))
    print("%-16s %2d páginas" % (mod.__name__, len(mod.PAGINAS)))

produto = cfg.get("produto", u"")
origem = F.ORIGEM[origem]["nome"]
if cfg["pacote"] == "bonus":
    titulo = u"Você vai gerar %d páginas A4 EM FRANCÊS (%s) dos bônus do \"%s\", no mesmo estilo pôster-aula da referência" % (seq, origem, produto)
else:
    titulo = u"Você vai gerar %d folhas A4 EM FRANCÊS (%s) do order bump \"%s\" do %s, no mesmo estilo pôster-aula da referência" % (seq, origem, cfg["rotulo"], produto)
P.codex(titulo=titulo, etapas=etapas,
        conferir_extra=(u"Confira que cada folha tem a barra escura de cabeçalho com o nome do produto EM FRANCÊS, o rótulo e o número "
                        u"da página; que as linhas tracejadas dos callouts existem; que os únicos números da folha são os que estão entre "
                        u"aspas no prompt (etiquetas e cavaletes SEM preço); e que TODO o texto desenhado está em português, com acentos e "
                        u"cedilhas: a imagem de referência é da edição em português e serve só de estilo. Qualquer palavra em português "
                        u"ou em português na folha reprova a peça: gere de novo uma vez."),
        anexos_desc=u"uma única referência de estilo, _REF-pagina-01.png (a página 01 da edição PT), anexada em todos os prompts")
leia = [u"%s · EDIÇÃO EM FRANCÊS (referência %s) · %d páginas A4" % (produto.upper(), origem, seq), u"",
        u"prompts/          %d prompts .txt em português (texto desenhado) + instruções de estilo em PT" % seq,
        u"anexos/           _REF-pagina-01.png, a referência de estilo da edição PT",
        u"origem-pt.json        fonte de verdade: segmento da origem -> PT (edite aqui e rode o orquestrador de novo)",
        u"PROMPT-CODEX.txt  o pedido para colar no Codex (ou rodar_codex.py nesta pasta)",
        u"saida/            onde o Codex grava as páginas", u"", u"SÉRIES"] + series + [u""]
if substituidas:
    leia += [u"PÁGINAS COM CONTEÚDO ADAPTADO AO PAÍS (produto trocado; fora da conferência de números, fonte no arquivo de overrides):"]
    leia += [u"  - %s -> %s" % (a, b) for a, b in substituidas] + [u""]
leia += [u"Conferências que passaram: números idênticos ao PT (milhar com espaço, decimal com vírgula) nas páginas traduzidas; sem palavra em português, sem R$, sem travessão, sem regionalismo fora do país.",
         u"Depois das imagens: conferir 3 páginas contra o .txt (rótulos em PT, números, acentos em caixa alta, nenhum texto estrangeiro copiado da referência), montar o livro BR."]
io.open(os.path.join(base, "LEIA-ME.txt"), "w", encoding="utf-8").write(u"\n".join(leia) + u"\n")
print("total: %d prompts em %s" % (seq, os.path.join(base, "prompts")))
if faltam:
    print("SEGMENTOS SEM TRADUÇÃO NO JSON: %d" % len(faltam)); [print("  -", k[:90]) for k in sorted(faltam)[:30]]
print("NÚMEROS: %s" % ("iguais em todas as páginas traduzidas" if not falhas_num else "diferença em " + ", ".join(falhas_num)))
print("RISCO: %d" % len(riscos))
for c, nome, s in riscos[:30]: print("  %s  [%s]  %s" % (c, nome, s))
if substituidas: print("SUBSTITUÍDAS: %d" % len(substituidas))
ok = conferir(base, origem)
if faltam or falhas_num or riscos or not ok:
    sys.exit(1)
