# -*- coding: utf-8 -*-
"""Transforma a pasta ES de um entregavel tipo 'prompts' (saida do aplicar_prompts.py, um .txt por pagina com o
cabecalho antigo 'ANEXE A IMAGEM: refs/...') num pacote pacote-codex pronto para rodar_codex.py: cabecalho de 5
linhas, anexos/_REF-pagina-01.png, saida/<oferta>/, PROMPT-CODEX.txt. Opcionalmente aplica trocas nas linhas de
INSTRUCAO (fora das aspas: 'Ilustração central:' etc.), para o produto desenhado ser o do pais (ANCORA_SUBS do
build ES informado).

    python empacotar_prompts.py <pasta_es> --ref <png/webp de referencia> [--oferta MAPAS] [--tam 1024x1536]
                                [--subs <caminho do _vb_build_es.py>] [--titulo "..."]
Roda em cima da propria pasta: prompts/*.txt sao reescritos (o original PT continua na pasta de origem).
"""
import io, os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, os.path.join(os.path.expanduser("~"), ".claude", "skills", "pacote-codex", "scripts"))
from pacote import Pacote, SEP

base = os.path.abspath(sys.argv[1]); argv = sys.argv[2:]
def opt(n, d=None): return argv[argv.index(n) + 1] if n in argv else d
ref_src, oferta, tam = opt("--ref"), opt("--oferta", "MAPAS"), opt("--tam", "1024x1536")
subs_path, titulo = opt("--subs"), opt("--titulo")
ANC = []
if subs_path:
    import importlib.util
    spec = importlib.util.spec_from_file_location("_subs", subs_path); m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m)
    ANC = m.ANCORA_SUBS
ASPAS = re.compile(r'"(?:[^"\\\n]|\\.)+"')

def subs_fora_das_aspas(txt):
    """Aplica ANCORA_SUBS so no texto que NAO esta entre aspas (instrucao ao modelo)."""
    out, pos = [], 0
    for mm in ASPAS.finditer(txt):
        seg = txt[pos:mm.start()]
        for a, b in ANC: seg = re.sub(u"(?<!\\w)" + re.escape(a) + u"(?!\\w)", b, seg)
        out.append(seg); out.append(mm.group(0)); pos = mm.end()
    seg = txt[pos:]
    for a, b in ANC: seg = re.sub(u"(?<!\\w)" + re.escape(a) + u"(?!\\w)", b, seg)
    out.append(seg)
    return u"".join(out)

pdir = os.path.join(base, "prompts")
arqs = sorted(f for f in os.listdir(pdir) if f.endswith(".txt"))
corpos = {}
for f in arqs:
    t = io.open(os.path.join(pdir, f), encoding="utf-8").read()
    if SEP in t: t = t.split(SEP, 1)[1]                       # ja estava em formato pacote
    elif t.startswith("ANEXE"):                                # cabecalho antigo (4 linhas + ====)
        t = re.split(r"^=+\s*$", t, 1, flags=re.M)[1] if re.search(r"^=+\s*$", t, re.M) else t
    corpos[f] = subs_fora_das_aspas(t.strip()) + u"\n"
P = Pacote(base, ofertas=[oferta]); P.limpar_prompts()
ref = P.anexo(ref_src, "_REF-pagina-01.png")
etapas = []
for i, f in enumerate(arqs, 1):
    slug = f[:-4]
    m = re.search(r'Título: "([^"]+)"', corpos[f]); tit = m.group(1) if m else slug
    nome = P.prompt(oferta, i, len(arqs), slug, u"Mapa %d de %d: %s" % (i, len(arqs), tit), [ref], tam, "opaco", corpos[f], prefixo=oferta[:4].upper())
    etapas.append(u"%d. %s" % (i, nome[:-4]))
P.codex(titulo=titulo or (u"Você vai gerar %d páginas A4 EM ESPANHOL do \"Mapa de la Poda Rentable para Frutales\" (edição México), no estilo pôster-aula da referência" % len(arqs)),
        etapas=etapas,
        conferir_extra=(u"Confira que cada folha tem a barra escura de cabeçalho com o nome do produto EM ESPANHOL, o módulo e o número; "
                        u"que as linhas tracejadas dos callouts existem; que os únicos números da folha são os que estão entre aspas no prompt "
                        u"(cavaletes SEM preço); e que TODO o texto desenhado está em espanhol: a imagem de referência é da edição em português "
                        u"e serve só de estilo. Qualquer palavra em português ou em inglês na folha reprova a peça: gere de novo uma vez."),
        anexos_desc=u"uma única referência de estilo, _REF-pagina-01.png (o Mapa 01 da edição PT), anexada em todos os prompts")
print(u"%d prompts empacotados em %s (saida/%s)" % (len(arqs), pdir, oferta))
P.conferir(idioma="es")
