# -*- coding: utf-8 -*-
u"""Troca UMA copy dentro do arquivo do lote, sem encostar nas outras.

    python3 refazer_copy.py <lote.md> <n> <refeita.md>

Por que um script, e nao o proprio agente que escreveu a copy nova: o lote e um arquivo so, com as
cinco copys dentro. Agente editando arquivo no lugar e o que estraga as secoes vizinhas, e aqui o
estrago custaria as outras quatro. Entao o agente escreve SO o texto novo, num arquivo a parte, e a
troca acontece aqui, por recorte exato entre os cabecalhos `## `.

A copy rejeitada nao some: vai para `_copy/descartadas/`, numerada por tentativa, para dar para
comparar o que saiu com o que entrou.
"""
from __future__ import print_function
import io, os, re, sys

RX = re.compile(r"^##[ \t]+(.+?)[ \t]*$", re.M)
RX_MODELO = re.compile(r"^\*\*Modelo:\*\*[ \t]+([A-Za-z0-9][\w.-]*)", re.M)


def modelos(txt):
    u"""Os slugs de modelo citados no texto, na ordem. E por eles que se sabe o que o lote ja gastou."""
    return [m.group(1) for m in RX_MODELO.finditer(txt or u"")]


def secoes(txt):
    u"""(cabecalho do lote, [(titulo, corpo)]) na ordem em que estao no arquivo."""
    txt = txt or u""
    ms = list(RX.finditer(txt))
    if not ms:
        return txt.strip(), []
    cab = txt[:ms[0].start()].strip()
    out = []
    for i, m in enumerate(ms):
        fim = ms[i + 1].start() if i + 1 < len(ms) else len(txt)
        out.append((m.group(1).strip(), txt[m.end():fim].strip()))
    return cab, out


def trocar(txt, n, novo):
    u"""(texto do lote com a copy n trocada, corpo antigo).

    O titulo da secao e sempre o que ja estava no lote: o texto novo pode vir com ou sem ele, e
    numero de copy e coisa do lote, nao do agente."""
    cab, secs = secoes(txt)
    if not 1 <= n <= len(secs):
        raise ValueError(u"o lote tem %d copy(s): não existe a de número %d" % (len(secs), n))
    corpo = (novo or u"").strip()
    if corpo.startswith(u"##"):
        corpo = corpo.split(u"\n", 1)[1].strip() if u"\n" in corpo else u""
    if not corpo:
        raise ValueError(u"o texto da copy refeita veio vazio: trocar por nada apagaria a copy")
    velho = secs[n - 1][1]
    novas = list(secs)
    novas[n - 1] = (secs[n - 1][0], corpo)
    saida = u"\n\n".join([cab] + [u"## %s\n\n%s" % (t, c) for t, c in novas]) + u"\n"
    return saida, velho


def aplicar(lote, n, refeita, descartadas=None):
    u"""Faz a troca no disco e devolve o caminho onde a copy rejeitada ficou guardada.

    Grava por arquivo temporario e renomeia: o lote nunca fica pela metade, nem se faltar disco."""
    with io.open(lote, encoding="utf-8") as f:
        txt = f.read()
    with io.open(refeita, encoding="utf-8") as f:
        nova = f.read()
    saida, velho = trocar(txt, n, nova)          # levanta antes de escrever qualquer coisa

    d = descartadas or os.path.join(os.path.dirname(os.path.abspath(lote)), u"descartadas")
    if not os.path.isdir(d):
        os.makedirs(d)
    base = os.path.splitext(os.path.basename(lote))[0]
    k = 1
    while True:
        guardado = os.path.join(d, u"%s-copy-%02d-v%d.md" % (base, n, k))
        if not os.path.exists(guardado):
            break
        k += 1
    with io.open(guardado, "w", encoding="utf-8") as f:
        f.write(velho.strip() + u"\n")

    tmp = lote + u".tmp"
    with io.open(tmp, "w", encoding="utf-8") as f:
        f.write(saida)
    os.replace(tmp, lote)
    return guardado


def main():
    if len(sys.argv) < 4:
        print(u"uso: refazer_copy.py <lote.md> <n> <refeita.md>")
        return 2
    try:
        guardado = aplicar(sys.argv[1], int(sys.argv[2]), sys.argv[3])
    except Exception as ex:
        print(u"não deu para trocar a copy: %s" % ex)
        return 1
    print(u"copy %s trocada no lote; a rejeitada ficou em %s" % (sys.argv[2], guardado))
    return 0


if __name__ == "__main__":
    sys.exit(main())
