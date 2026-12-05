# -*- coding: utf-8 -*-
"""Gera o pacote ES (prompts/ + anexos/ + saida/ + PROMPT-CODEX.txt + LEIA-ME-ES.txt) de um motor de vitrine
(_vb_build: bonus e order bumps com vitrine de produtos): traduz as PAGINAS pelo JSON, aplica as
paginas substituidas (--overrides), converte o decimal, confere que os numeros nao mudaram e escreve os
prompts com o build ES (_vb_build_es / _oh_build_es).

    python aplicar_vb.py <pasta_do_motor> <modulos csv> <build_es> <pt-es.json> <pasta_base_ES> --cfg '<json>' [--decimal ponto|virgula] [--overrides <arquivo.py>]

cfg (json): {"pacote": "bonus"|"bump", "oferta": "exemplo", "ref": "<png de referencia>",
             "produto": "Mapa de la Poda Rentable para Frutales",
             "rotulo": "Fichas de Poda del Huerto" (bump), "prefixo": "FP" (bump)}
overrides (py): OVERRIDES = {"<modulo>:<slug PT>": dict(pagina ES completa, com slug novo)}: pagina cujo
             conteudo foi ADAPTADO (produto trocado); nao passa pela conferencia de numeros e e' listada no LEIA-ME.
"""
import copy, importlib, io, json, os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
sys.path.insert(0, os.path.join(os.path.expanduser("~"), ".claude", "skills", "pacote-codex", "scripts"))
import vb_comum as V
from pacote import Pacote

pasta, mods, build_nome, js, base = sys.argv[1:6]
argv = sys.argv[6:]
def opt(n, d=None): return argv[argv.index(n) + 1] if n in argv else d
cfg = json.loads(opt("--cfg", "{}"))
decimal = opt("--decimal", "ponto")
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

def conv_num(t):
    if decimal != "ponto": return t
    def f(m):
        x = m.group(0)
        if re.fullmatch(r"\d{1,3}(\.\d{3})+", x): return x.replace(".", ",")
        if re.fullmatch(r"\d+,\d+", x): return x.replace(",", ".")
        return x
    return re.sub(r"\d+(?:[.,]\d+)*", f, t)
def num_pt(t): return sorted(float(x.replace(".", "").replace(",", ".")) for x in re.findall(r"\d+(?:[.,]\d+)*", t))
def num_es(t): return sorted(float(x.replace(",", "")) for x in re.findall(r"\d+(?:[.,]\d+)*", t)) if decimal == "ponto" else num_pt(t)

faltam, usados = set(), set()
def tr(t):
    k = t.strip()
    if re.fullmatch(r"[\d\s.,%/x×:\-–]+", k): return conv_num(t)
    if k in T:
        usados.add(k); return conv_num(T[k])
    faltam.add(k); return t

# palavras que so existem em portugues (conferencia de risco no texto desenhado)
PT = ("você", "voce", "não", "nao", "também", "tambem", "mais", "muito", "com", "até", "ou", "do", "das", "um", "uma", "são",
      "tem", "ção", "ções", "é", "às", "ao", "aos", "pela", "quem", "onde", "dias", "bônus", "banca", "hoje", "amanhã", "cliente",
      "folha", "fruta", "loja", "depósito", "geladeira", "caixa", "pilha", "etiqueta", "manhã", "tarde", "noite", "semana", "sempre")
PT_SO = set(PT) - {"cliente", "etiqueta", "caixa", "semana", "tarde", "fruta", "tem", "ou", "um", "uma", "com", "do", "mais", "dias", "hoje", "folha", "loja", "pela", "das", "muito"}
# (as tiradas existem em espanhol ou sao ambiguas; a conferencia fina fica com pacote.py conferir --idioma es)

def risco(t):
    if "R$" in t or u"—" in t or re.search(r"\bvosotros\b|\bordenador\b|\bmóvil\b|\bnevera\b|\bpatata\b|\bzumo\b", t, re.I):
        return True
    return any(w in PT_SO for w in re.findall(r"[a-záéíóúâêôãõçñü]+", t.lower()))

P = Pacote(base, ofertas=None)
P.limpar_prompts()
ref = P.anexo(cfg["ref"], "_REF-pagina-01.png")
oferta = cfg.get("oferta", "exemplo")
etapas, riscos, falhas_num, substituidas, series, seq = [], [], [], [], [], 0
total_prev = 0
mods_l = [importlib.import_module(m.strip()) for m in mods.split(",")]
if cfg["pacote"] == "bonus":
    total_prev = sum(len(m.PAGINAS) for m in mods_l)
else:
    total_prev = sum(len(m.PAGINAS) for m in mods_l)
for i, mod in enumerate(mods_l, 1):
    nome_es = tr(mod.NOME) if getattr(mod, "NOME", None) else u""
    grupo_es = tr(mod.GRUPO) if getattr(mod, "GRUPO", None) else nome_es
    ini = seq + 1
    for j, p in enumerate(mod.PAGINAS, 1):
        chave = "%s:%s" % (mod.__name__, p["slug"])
        if chave in OV:
            # pagina ja em ES; so os rotulos fixos do molde (ficha()/sintoma(), em PT) passam pelo JSON
            q = V.traduzir(OV[chave], lambda t: conv_num(T[t.strip()]) if t.strip() in T else t)
            substituidas.append((chave, q["slug"]))
        else:
            q = V.traduzir(p, tr)
            if num_pt(json.dumps({k: v for k, v in p.items() if k != "ancora"}, ensure_ascii=False)) != \
               num_es(json.dumps({k: v for k, v in q.items() if k != "ancora"}, ensure_ascii=False)):
                falhas_num.append(chave)
        for s in V.segmentos(q):
            if risco(s): riscos.append((chave, s[:80]))
        if cfg["pacote"] == "bonus":
            seq += 1
            corpo = build.prompt(oferta, i, nome_es, j, len(mod.PAGINAS), q)
            tit = u"Bono %d, página %d de %d: %s" % (i, j, len(mod.PAGINAS), nome_es)
            os.makedirs(os.path.join(base, "saida", "B%d" % i), exist_ok=True)
            nome = P.prompt("B%d" % i, j, len(mod.PAGINAS), q["slug"], tit, [ref], "1024x1536", "opaco", corpo)
            etapas.append(u"%d. %s (Bono %d, página %d de %d)" % (seq, nome[:-4], i, j, len(mod.PAGINAS)))
        else:
            seq += 1
            corpo = build.prompt(cfg["rotulo"], seq, total_prev, q)
            tit = u"%s, hoja %d de %d: %s" % (cfg["rotulo"], seq, total_prev, u" ".join(q["titulo"]))
            os.makedirs(os.path.join(base, "saida", cfg["prefixo"]), exist_ok=True)
            nome = P.prompt(cfg["prefixo"], seq, total_prev, q["slug"], tit, [ref], "1024x1536", "opaco", corpo, rotulo=u"FOLHA")
            etapas.append(u"%d. %s (%s)" % (seq, nome[:-4], grupo_es))
    series.append(u"  %-8s %-48s %2d páginas" % (("B%d" % i) if cfg["pacote"] == "bonus" else grupo_es, nome_es, len(mod.PAGINAS)))
    print("%-16s %2d páginas" % (mod.__name__, len(mod.PAGINAS)))

produto = cfg.get("produto", u"Mapa de la Poda Rentable para Frutales")
if cfg["pacote"] == "bonus":
    titulo = u"Você vai gerar %d páginas A4 EM ESPANHOL dos 8 bônus do \"%s\", no mesmo estilo pôster-aula dos 40 Mapas Visuais" % (seq, produto)
else:
    titulo = u"Você vai gerar %d folhas A4 EM ESPANHOL do order bump \"%s\" do %s, no mesmo estilo pôster-aula dos 40 Mapas Visuais" % (seq, cfg["rotulo"], produto)
P.codex(titulo=titulo, etapas=etapas,
        conferir_extra=(u"Confira que cada folha tem a barra escura de cabeçalho com o nome do produto EM ESPANHOL, o rótulo e o número "
                        u"da página; que as linhas tracejadas dos callouts existem; que os únicos números da folha são os que estão entre "
                        u"aspas no prompt (etiquetas e cavaletes SEM preço); e que TODO o texto desenhado está em espanhol: a imagem de "
                        u"referência é da edição em português e serve só de estilo. Qualquer palavra em português ou em inglês na folha "
                        u"reprova a peça: gere de novo uma vez."),
        anexos_desc=u"uma única referência de estilo, _REF-pagina-01.png (o Mapa 01 da edição PT), anexada em todos os prompts")
leia = [u"%s · EDIÇÃO EM ESPANHOL (referência México) · %d páginas A4" % (produto.upper(), seq), u"",
        u"prompts/          %d prompts .txt em espanhol (texto desenhado) + instruções de estilo em PT" % seq,
        u"anexos/           _REF-pagina-01.png, a referência de estilo da edição PT",
        u"pt-es.json        fonte de verdade: segmento PT -> ES (edite aqui e rode o orquestrador de novo)",
        u"PROMPT-CODEX.txt  o pedido para colar no Codex (ou rodar_codex.py nesta pasta)",
        u"saida/            onde o Codex grava as páginas", u"", u"SÉRIES"] + series + [u""]
if substituidas:
    leia += [u"PÁGINAS COM CONTEÚDO ADAPTADO AO MÉXICO (produto trocado; fora da conferência de números, fonte no arquivo de overrides):"]
    leia += [u"  - %s -> %s" % (a, b) for a, b in substituidas] + [u""]
leia += [u"Conferências que passaram: números idênticos ao PT (decimal por %s) nas páginas traduzidas; sem palavra em português, sem R$, sem travessão." % decimal,
         u"Depois das imagens: conferir 3 páginas contra o .txt (rótulos em ES, números, nenhum texto PT copiado da referência), montar o livro ES."]
io.open(os.path.join(base, "LEIA-ME-ES.txt"), "w", encoding="utf-8").write(u"\n".join(leia) + u"\n")
print("total: %d prompts em %s" % (seq, os.path.join(base, "prompts")))
if faltam:
    print("SEGMENTOS SEM TRADUÇÃO NO JSON: %d" % len(faltam)); [print("  -", k[:90]) for k in sorted(faltam)[:30]]
print("NÚMEROS: %s" % ("iguais em todas as páginas traduzidas" if not falhas_num else "diferença em " + ", ".join(falhas_num)))
print("RISCO: %d" % len(riscos))
for c, s in riscos[:30]: print("  %s  %s" % (c, s))
if substituidas: print("SUBSTITUÍDAS: %d" % len(substituidas))
P.conferir(idioma="es")
if faltam or falhas_num or riscos:
    sys.exit(1)
