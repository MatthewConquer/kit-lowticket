# -*- coding: utf-8 -*-
"""Rota "página própria como referência": entregável que só existe como imagem (sem prompt nem .py
de origem) e MOCKUPS da página de vendas. Cada imagem PT vira a IMAGEM 1 do prompt, e o prompt manda
reproduzi-la igual trocando todo o texto pelo português do inventário. Gera a pasta pronta para o Codex
(pacote-codex) e roda a conferência portuguesa (conferir_pt.py).

    python traduzir_pagina.py <pasta_br> <mod1,mod2,...> [--origem EN|ES|FR]

<pasta_br>/scripts/<mod>.py, um por bônus/peça, com:
    OFERTA  = "B1"                      subpasta de saida/ e prefixo dos prompts
    NOME_ORIGEM = "Brake Pad Guide ..."  nome do material no idioma de origem (contexto)
    NOME_BR     = "Guia das Pastilhas ..." nome em português do Brasil (contexto)
    PAGINAS = [ {"id": "B1-01", "slug": "p01-capa", "ref": r"C:\\...\\UB1-01.png", "titulo": "Couverture",
                 "nota": "texto livre opcional para o modelo (o que NÃO mudar, etc.)",
                 "regioes": [("TOPO", [("texto da origem", "texto em PT"), ...]), ...],
                 "tam": "1024x1536" | "1536x1024" | "1024x1024" (opcional; retrato por padrão),
                 "fundo": "opaco" | "transparente" (opcional; mockup de página de vendas costuma ser transparente),
                 "extras": [(caminho_png_br, "o mockup BR do bônus 1, já gerado"), ...] (opcional: IMAGEM 2..n,
                            peças BR já prontas que a peça reproduz sem redesenhar, ex.: o mockup completo)}, ... ]
    TIPO    = "página" (padrão) | "mockup"   muda a primeira frase do prompt: página de material impresso ou
                                             mockup/capa da página de vendas

Regras: os números do PT têm que ser os da origem (o script converte a convenção e aborta se diferir);
nenhum travessão no texto desenhado; a origem fica entre ⟦ ⟧ e o PT entre "" no prompt, para a
conferência de idioma olhar só o
português do Brasil (« » é aspa do próprio português e por isso NÃO marca o PT aqui, ao contrário da skill LATAM).
Tamanho: 1024x1536 (retrato) ou 1536x1024 se a página for deitada.
"""
import importlib, io, os, re, sys
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
AQUI = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, AQUI)
sys.path.insert(0, os.path.expanduser("~/.claude/skills/pacote-codex/scripts"))
from pacote import Pacote, SEP
import pt_comum as F
from conferir_pt import conferir

pasta, mods = sys.argv[1], sys.argv[2].split(",")
origem = F.origem_de(sys.argv[sys.argv.index("--origem") + 1] if "--origem" in sys.argv else "EN")
IDIOMA = F.ORIGEM[origem]["idioma"]
sys.path.insert(0, os.path.join(pasta, "scripts"))
conv = lambda t: F.tipografia(F.conv_num(t))


CORPO = u"""Você vai criar a EDIÇÃO EM FRANCÊS de %(peca)s: %(nome_br)s
(original em português: %(nome_pt)s), peça %(n)d de %(total)d, "%(titulo)s". Enviei %(nimg)d imagem(ns).

IMAGEM 1: a MESMA peça, na edição em português, já aprovada. Ela é a referência de TUDO: reproduza a
página exatamente como está, no mesmo formato e na mesma proporção, com a mesma composição, a mesma
grade de blocos, as mesmas cores, as mesmas fotografias, ilustrações, ícones, setas, cotas, molduras,
fundos e a mesma tipografia (mesmas famílias, pesos, tamanhos relativos e alinhamentos), com cada
elemento na mesma posição. A ÚNICA diferença é o idioma: TODO o texto que aparece na imagem sai em
português do Brasil, com o texto listado abaixo, cada um no lugar exato do texto em português correspondente,
com o mesmo estilo (cor, peso, caixa alta ou baixa, tamanho). Nada de português pode sobrar em lugar
nenhum da página; nada além do texto muda. O português do Brasil costuma ficar 15 a 20%% mais comprido que o
português: reduza um pouco o corpo da fonte daquele bloco ou quebre a linha; não corte, não resuma,
não abrevie, não invada o bloco vizinho.
%(nota)s
FORMATO
Imagem %(fmt)s, %(tam)s pixels, fundo %(fundo)s: a mesma proporção e a mesma orientação da IMAGEM 1.%(extras)s

TEXTOS, POR REGIÃO DA PÁGINA, NA ORDEM DE LEITURA
Cada linha mostra o texto original entre ⟦ ⟧ (só para você localizar onde ele está na IMAGEM 1) e o
texto em português entre aspas duplas retas, que é o que vai desenhado no lugar dele:

%(regioes)s

CONTEÚDO (todo o texto que aparece na página, para conferência)
%(conteudo)s

RESTRIÇÕES
Idioma: %(idioma)s. Todo o texto desenhado em português, exatamente como listado, letra por letra,
número por número, com acentos, cedilhas, ligaduras (œ) e sinais; sem corrigir, abreviar, traduzir de
novo, completar ou reescrever. Tipografia portuguesa como está na lista: espaço antes de ; : ! ? e antes
de %% e €, milhar separado por espaço (20 000), decimal com vírgula (1,1), aspas « » quando a lista as
traz. Nenhum texto em português e nenhum texto em português, exceto siglas, códigos e nomes próprios que
estão iguais na lista (ISO, CNC, TNMG, mm, °). Nenhum texto que não esteja na lista: sem legenda extra,
sem marca d'água, sem número de página inventado, sem logotipo novo. Nenhum travessão. Os números,
unidades, símbolos (°, ', ″, ×, ÷, ≥, ≤, Ø, %%, mm, €) e códigos são copiados exatamente como escritos
na lista. Todo o texto sai legível e nítido. Não borre, não desfoque, não pixele. Não mude fotos,
ilustrações, ícones, cores, posições nem proporções. Não acrescente blocos, não remova blocos, não junte
blocos. Nenhuma pessoa identificável e nenhuma marca real além das que já estão na IMAGEM 1.
"""


def montar(p, n, total, nome_pt, nome_br, tam, tipo=u"página"):
    fmt = {"1024x1536": u"retrato 2:3", "1536x1024": u"origemagem 3:2", "1024x1024": u"quadrada 1:1"}[tam]
    peca = u"UMA PÁGINA de um material impresso" if tipo == u"página" else u"UM MOCKUP (imagem de produto) da página de vendas"
    fundo = p.get("fundo", "opaco")
    fundo_txt = (u"TRANSPARENTE (PNG com canal alfa; nenhum fundo, nenhum xadrez, nenhuma cor atrás do objeto)"
                 if fundo == "transparente" else u"opaco")
    extras = p.get("extras", [])
    extras_txt = u""
    if extras:
        extras_txt = u"\n" + u"\n".join(u"IMAGEM %d: %s. Ela já está em português: reproduza-a dentro desta peça exatamente como está, sem redesenhar e sem traduzir de novo."
                                       % (i + 2, d) for i, (_, d) in enumerate(extras))
    regs, cont, falhas = [], [], []
    for reg, pares in p["regioes"]:
        linhas = [u"  %s" % reg.upper()]
        for pt, br in pares:
            en2 = conv(br)
            if F.valores(pt) != F.valores(en2): falhas.append((u"número", pt[:50], br[:50]))
            for nome, ctx in F.riscos(en2, origem, desenhado=True): falhas.append((nome, pt[:50], br[:50]))
            if u'"' in en2: falhas.append((u"aspa reta dentro do texto BR (use « »)", pt[:50], br[:50]))
            linhas.append(u'    ⟦%s⟧ → "%s"' % (pt, en2))
            cont.append(u'  "%s"' % en2)
        regs.append(u"\n".join(linhas))
    nota = (u"\nATENÇÃO NESTA PÁGINA: %s\n" % p["nota"]) if p.get("nota") else u""
    return CORPO % dict(nome_br=nome_br, nome_pt=nome_pt, n=n, total=total, titulo=p["titulo"], nota=nota, peca=peca,
                        nimg=1 + len(extras), fundo=fundo_txt, extras=extras_txt, idioma=IDIOMA,
                        fmt=fmt, tam=tam.replace("x", " x "), regioes=u"\n\n".join(regs),
                        conteudo=u"\n".join(cont)), falhas


P = Pacote(pasta, ofertas=[importlib.import_module(m).OFERTA for m in mods])
P.limpar_prompts()
etapas, erros, total_pag = [], [], 0
for m in mods:
    mod = importlib.import_module(m)
    total = len(mod.PAGINAS)
    for n, p in enumerate(mod.PAGINAS, 1):
        ref = P.anexo(p["ref"], u"REF-%s.png" % p["id"])
        tam = p.get("tam", "1024x1536")
        tipo = getattr(mod, "TIPO", u"página")
        corpo, falhas = montar(p, n, total, mod.NOME_ORIGEM, mod.NOME_BR, tam, tipo)
        for f in falhas: erros.append((p["id"], f))
        anexos = [ref]
        for src, _ in p.get("extras", []):
            anexos.append(src if src.startswith("saida/") else P.anexo(src, os.path.basename(src)))
        P.prompt(mod.OFERTA, n, total, p["slug"], p["titulo"], anexos, tam, p.get("fundo", "opaco"), corpo,
                 prefixo=mod.OFERTA, rotulo=u"PÁGINA" if tipo == u"página" else u"MOCKUP")
        total_pag += 1
    etapas.append(u"%d. %s (%s): %d páginas, %s-01 a %s-%02d, cada uma anexa só a própria página PT (anexos/REF-*.png); nenhuma depende de outra."
                  % (len(etapas) + 1, mod.OFERTA, mod.NOME_BR, total, mod.OFERTA, mod.OFERTA, total))

if erros:
    print("ERROS DE NÚMERO, RISCO OU ASPAS (%d), abortando:" % len(erros))
    for pid, (tipo, a, b) in erros: print("  %s  [%s]  origem: %s  |  PT: %s" % (pid, tipo, a, b))
    sys.exit(1)

P.codex(
    titulo=u"Você vai gerar %d imagens: a EDIÇÃO EM FRANCÊS (%s) de páginas de material impresso, uma por prompt, "
           u"cada uma reproduzindo a página original em português (anexada) com todo o texto trocado pelo português do prompt" % (total_pag, F.ORIGEM[origem]["nome"]),
    etapas=etapas,
    anexos_desc=u"as páginas originais em português, uma por prompt (REF-<id>.png), que entram como IMAGEM 1 e são a referência de composição, cores, fotos e tipografia; NÃO são o resultado",
    conferir_extra=u"que NENHUMA palavra em português sobrou na página (compare com a lista CONTEÚDO do prompt: todo texto visível tem que estar nela, em português, com acentos e cedilhas); que os números, unidades e códigos são idênticos aos do prompt, com o espaço do milhar e a vírgula decimal; que a composição, as fotos e as cores são as da IMAGEM 1 e nenhum bloco sumiu ou foi acrescentado.",
    nao_fazer_extra=u"- Não devolva a imagem de referência como resultado, nem uma cópia dela com o texto em português: a saída tem que estar inteira em português.\n",
)
io.open(os.path.join(pasta, "LEIA-ME.txt"), "w", encoding="utf-8").write(
    u"Edição em português (%s) gerada pela rota 'página própria como referência' (traduzir_pagina.py da skill levar-oferta-portugues).\n\n"
    u"scripts/<mod>.py   inventário de cada peça: o texto PT transcrito da página e o texto BR ao lado (fonte de verdade;\n"
    u"                   corrigir aqui e rodar o script de novo)\n"
    u"anexos/REF-*.png   a página original em português, uma por prompt (IMAGEM 1)\n"
    u"prompts/           um .txt por página, fechado: reproduzir a IMAGEM 1 trocando todo o texto pelo português\n"
    u"saida/<oferta>/    onde o Codex grava as páginas em português, na ordem das páginas do PDF\n"
    u"PROMPT-CODEX.txt   o pedido para colar no Codex junto com a pasta\n\n"
    u"Conferências que passaram no script: números idênticos ao PT (milhar com espaço, decimal com vírgula), sem travessão,\n"
    u"sem palavra em português, sem regionalismo fora do país (%s).\n"
    u"Depois das imagens: abrir 3 páginas e comparar com o .txt (nenhum português sobrando, números iguais, acentos e\n"
    u"cedilhas certos, nenhum bloco perdido); depois montar o PDF de cada peça na ordem dos prompts.\n"
    u"Ofertas: %s\n" % (F.ORIGEM[origem]["nome"], F.ORIGEM[origem]["nome"],
                         u", ".join(u"%s = %s" % (importlib.import_module(m).OFERTA, importlib.import_module(m).NOME_BR) for m in mods)))
print("%d prompts em %s" % (total_pag, os.path.join(pasta, "prompts")))
sys.exit(0 if conferir(pasta, origem) else 1)
