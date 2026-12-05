# -*- coding: utf-8 -*-
"""Funcoes comuns de extrair_prompts.py e aplicar_prompts.py: como achar (e trocar) o texto que vai
desenhado na pagina dentro de um prompt.

modo "aspas"  : o conteudo esta entre aspas duplas a partir da linha CONTEUDO (cards, mapas mentais).
modo "linhas" : o conteudo esta em linhas "Rotulo: valor" e em linhas livres a partir de CONTEUDO
                (fichas visuais, mapas de poda). Linhas que terminam em ":" sao instrucao.
"""
import re
MARCA = re.compile(r"^[ \t]*CONTE[^\n]{0,3}DO", re.M)          # CONTEÚDO (aceita acento decomposto)
ASPAS = re.compile(r'"((?:[^"\\\n]|\\.)+)"')   # 1 char ou mais e sem quebra de linha: "5" nao pode engolir o texto seguinte
ROTULO_VALOR = re.compile(r'^([^:"]{3,80}): (.+)$')
SO_NUMERO = re.compile(r"[\d\s  .,%/x×:\-–]+")   # aceita o espaco duro do milhar portugues (20 000)
INSTRUCAO = re.compile(r"^(Ilustra[çc][ãa]o|Miniatura|Rodap[ée] com|Idioma|Caixa de nota .* com [íi]cone de \w+$)", re.I)
# linha de instrucao tipografica (nao e' texto desenhado): pilula, icone, fonte, setas, referencia...
INSTR_KW = re.compile(r"p[íi]lula|[íi]cone|\bsans\b|manuscrit|vinheta|SETAS?\b|cantos arredondados|imagem de refer|micro-diagrama|em letra de forma|corpo (?:pequeno|m[ée]dio|grande)|\bfundo\b|moldura|preenchid", re.I)


FIM = re.compile(r"^[ \t]*RESTRI\S{0,8}ES[ \t]*$|^[ \t]*RESTRICTIONS", re.M)   # RESTRICOES (aceita acento decomposto) ou RESTRICTIONS


def corpo(texto, tudo=False):
    """(prefixo, conteudo, sufixo): o prompt dividido na linha CONTEUDO e na secao RESTRICOES que vem
    depois dela (instrucoes, ficam fora). Com tudo=True o prefixo e o sufixo sao vazios."""
    if tudo:
        return "", texto, ""
    m = MARCA.search(texto)
    if not m:
        return "", texto, ""
    f = FIM.search(texto, m.end())
    fim = f.start() if f else len(texto)
    return texto[:m.start()], texto[m.start():fim], texto[fim:]


def e_segmento(t):
    t = t.strip()
    return bool(t) and not SO_NUMERO.fullmatch(t)


def extrair(texto, modo, tudo=False):
    """Lista de segmentos (strings PT) na ordem em que aparecem."""
    _, c, _ = corpo(texto, tudo)
    if modo == "aspas":
        return [q.strip() for q in ASPAS.findall(c) if e_segmento(q)]
    out = []
    for linha in c.split("\n")[1:]:
        l = linha.strip()
        if not l or l.endswith(":"):
            continue
        if '"' in l:                       # rotulo entre aspas dentro de instrucao: entra como segmento
            out += [q.strip() for q in ASPAS.findall(l) if e_segmento(q)]
            continue
        if INSTR_KW.search(l) and not ROTULO_VALOR.match(l):
            continue
        m = ROTULO_VALOR.match(l)
        if m and not INSTRUCAO.match(m.group(1)) and not INSTR_KW.search(m.group(1)):
            if e_segmento(m.group(2)): out.append(m.group(2).strip())
        elif INSTRUCAO.match(l) or (m and INSTR_KW.search(m.group(1))):
            continue
        elif e_segmento(l):
            out.append(l)
    return out


def aplicar(texto, modo, tr, tudo=False):
    """Devolve o prompt com cada segmento trocado por tr(segmento). tr devolve o proprio segmento se nao souber."""
    p, c, suf = corpo(texto, tudo)
    if modo == "aspas":
        c = ASPAS.sub(lambda m: '"' + (tr(m.group(1).strip()) if e_segmento(m.group(1)) else m.group(1)) + '"', c)
        return p + c + suf
    linhas = c.split("\n")
    for i in range(1, len(linhas)):
        l = linhas[i]; s = l.strip()
        if not s or s.endswith(":"):
            continue
        if '"' in s:
            linhas[i] = ASPAS.sub(lambda m: '"' + (tr(m.group(1).strip()) if e_segmento(m.group(1)) else m.group(1)) + '"', l)
            continue
        if INSTR_KW.search(s) and not ROTULO_VALOR.match(s):
            continue
        m = ROTULO_VALOR.match(s)
        ind = l[:len(l) - len(l.lstrip())]
        if m and not INSTRUCAO.match(m.group(1)) and not INSTR_KW.search(m.group(1)):
            if e_segmento(m.group(2)):
                linhas[i] = ind + m.group(1) + ": " + tr(m.group(2).strip())
        elif INSTRUCAO.match(s) or (m and INSTR_KW.search(m.group(1))):
            continue
        elif e_segmento(s):
            linhas[i] = ind + tr(s)
    return p + "\n".join(linhas) + suf
