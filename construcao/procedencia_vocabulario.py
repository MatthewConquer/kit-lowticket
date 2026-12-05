# -*- coding: utf-8 -*-
u"""De onde veio cada palavra de uma copy de criativo.

O problema que isto resolve: a copy sai com o vocabulario de quem escreveu o briefing, e nao com o
das tabelas da oferta. Em 06/10/2026, tres copys de criativo do RDS Rural sairam com 6 a 8 termos
vindos da fala da persona contra 41 a 48 vindos so de texto de analise, e uma delas usou "betoneira",
que nao existe em nenhuma das duas tabelas. A palavra "andaime", que apareceu nas tres e virou o
gancho dos tres criativos, e exemplo do analista na Dor Principal e nas Vantagens: a persona, nos
campos em que ela fala, diz sempre "de obra e de fabrica".

Cada termo distintivo da copy cai em uma de tres situacoes:

    FALA     esta num campo de fala literal da persona. E a melhor procedencia que existe, porque e
             palavra que ela usa, nao palavra que alguem usou para descreve-la.
    ANALISE  esta so em texto de analise (Dor Principal, Vantagens, Beneficios, composicao). Serve
             de argumento, nao de palavra.
    AUSENTE  nao esta em lugar nenhum das duas tabelas. Ou e invencao, ou e palavra de uso geral que
             escapou da lista de funcionais.

Uso:
    python3 -m construcao.procedencia_vocabulario <copy.txt> <01-concepcao.md> <02-oferta.md>
"""
import io
import os
import re
import sys
import unicodedata

# Os campos da concepcao que sao fala literal da pessoa, e nao prosa do analista.
CAMPOS_DE_FALA = (u"Pensamento Interno", u"Fala da Persona")

# Palavra funcional e verbo de uso geral nao tem procedencia a cobrar: cobrar isso enche a lista de
# ruido e esconde o termo que importa.
COMUNS = set(u"""
a as o os um uma uns umas de do da dos das em no na nos nas por pra pro para com sem sobre ate
e ou mas que se como quando onde quem qual quais porque entao assim ja nao nem so tambem mais menos
muito pouco todo toda todos todas cada outro outra outros outras mesmo mesma esse essa esses essas
este esta isso isto aquele aquela aquilo ele ela eles elas eu voce tu nos vos me te lhe seu sua seus
suas meu minha meus minhas dele dela ser estar ter haver fazer ir vir dar ver poder querer saber
dizer ficar passar chegar sair entrar levar trazer pegar comecar acabar deixar
tem ta vai vou foi era sao estao tinha fica la aqui ali hoje amanha ontem agora depois
antes sempre nunca nada tudo alguma algum coisa jeito vez vezes dia dias ano anos hora horas
primeiro segundo terceiro bem mal grande pequeno novo velho bom ruim certo errado
""".split())

RX_CAMPO = re.compile(r"^\*\*(.+?)\*\*\s*$", re.M)
RX_SECAO = re.compile(r"^#{1,3}\s*(.+?)\s*$", re.M)
RX_PALAVRA = re.compile(r"[A-Za-zÀ-ÿ0-9]+")

_SUFIXOS = (u"zinhos", u"zinhas", u"zinho", u"zinha", u"coes", u"oes", u"aes",
            u"ais", u"eis", u"ois", u"ris", u"res", u"ns", u"s")


def sem_acento(t):
    t = unicodedata.normalize("NFKD", t.lower())
    return u"".join(c for c in t if not unicodedata.combining(c))


def radical(palavra):
    u"""Corta plural e diminutivo, para 'folhas' casar com 'folha'.

    E deliberadamente burro: nao e lematizador, e so o suficiente para plural nao virar termo novo.
    """
    p = sem_acento(palavra).strip(u".,!?:;\"'()[]")
    for suf in _SUFIXOS:
        if len(p) > len(suf) + 3 and p.endswith(suf):
            return p[:-len(suf)]
    return p


def campos_concepcao(caminho):
    u"""[(nome, texto, eh_fala)] da tabela da concepcao, um por campo em negrito."""
    with io.open(caminho, encoding="utf-8") as f:
        t = f.read()
    marcas = [(m.start(), m.end(), m.group(1)) for m in RX_CAMPO.finditer(t)]
    out = []
    for i, (inicio, fim_marca, nome) in enumerate(marcas):
        fim = marcas[i + 1][0] if i + 1 < len(marcas) else len(t)
        eh_fala = any(sem_acento(c) == sem_acento(nome) for c in CAMPOS_DE_FALA)
        out.append((nome, t[fim_marca:fim], eh_fala))
    return out


def secoes_oferta(caminho):
    u"""[(nome, texto, False)] da tabela da oferta. Nenhuma secao dela e fala da persona."""
    with io.open(caminho, encoding="utf-8") as f:
        t = f.read()
    marcas = [(m.start(), m.end(), m.group(1)) for m in RX_SECAO.finditer(t)]
    out = []
    for i, (inicio, fim_marca, nome) in enumerate(marcas):
        fim = marcas[i + 1][0] if i + 1 < len(marcas) else len(t)
        out.append((nome, t[fim_marca:fim], False))
    return out


def indexar(blocos):
    u"""radical -> (campos de fala onde aparece, campos de analise onde aparece)"""
    idx = {}
    for nome, texto, eh_fala in blocos:
        for p in RX_PALAVRA.findall(texto):
            r = radical(p)
            if len(r) < 3 or r in COMUNS:
                continue
            fala, analise = idx.setdefault(r, (set(), set()))
            (fala if eh_fala else analise).add(nome)
    return idx


def conferir(copy_txt, concepcao, oferta):
    u"""[(situacao, palavra como aparece na copy, campo de origem)], um por termo distintivo."""
    idx = indexar(campos_concepcao(concepcao) + secoes_oferta(oferta))
    with io.open(copy_txt, encoding="utf-8") as f:
        texto = f.read()
    vistos, linhas = set(), []
    for p in RX_PALAVRA.findall(texto):
        r = radical(p)
        if len(r) < 3 or r in COMUNS or r in vistos:
            continue
        vistos.add(r)
        fala, analise = idx.get(r, (set(), set()))
        if fala:
            # A fala ganha da analise quando a palavra esta nos dois: a procedencia melhor manda.
            linhas.append((u"FALA", p, sorted(fala)[0]))
        elif analise:
            linhas.append((u"ANALISE", p, sorted(analise)[0]))
        else:
            linhas.append((u"AUSENTE", p, u""))
    return linhas


def resumo(linhas):
    r = {u"FALA": 0, u"ANALISE": 0, u"AUSENTE": 0}
    for situacao, palavra, onde in linhas:
        r[situacao] += 1
    return r


def passa(linhas, minimo_fala=1, maximo_ausente=None):
    u"""A copy tem procedencia suficiente para subir.

    `minimo_fala` existe porque uma copy que nao usa nenhuma palavra da boca da pessoa esta escrita
    sobre a analise, e e a analise que soa a escritorio. `maximo_ausente` fica aberto por padrao
    porque palavra de uso geral escapa da lista de funcionais o tempo todo e nem toda ausencia e
    invencao: quem aperta esse teto decide caso a caso.
    """
    r = resumo(linhas)
    if r[u"FALA"] < minimo_fala:
        return False
    if maximo_ausente is not None and r[u"AUSENTE"] > maximo_ausente:
        return False
    return True


def imprimir(linhas, nome=u""):
    ordem = {u"AUSENTE": 0, u"ANALISE": 1, u"FALA": 2}
    linhas = sorted(linhas, key=lambda x: (ordem[x[0]], sem_acento(x[1])))
    r = resumo(linhas)
    if nome:
        print(nome)
    print(u"  %d termos distintivos: %d da fala da persona, %d so de analise, %d ausentes"
          % (sum(r.values()), r[u"FALA"], r[u"ANALISE"], r[u"AUSENTE"]))
    for situacao in (u"AUSENTE", u"ANALISE", u"FALA"):
        ps = [(p, onde) for s, p, onde in linhas if s == situacao]
        if not ps:
            continue
        print(u"\n  %s (%d)" % (situacao, len(ps)))
        for p, onde in ps:
            print(u"    %-20s %s" % (p, onde))


def main(argv):
    if len(argv) != 4:
        print(__doc__)
        return 2
    linhas = conferir(argv[1], argv[2], argv[3])
    imprimir(linhas, os.path.basename(argv[1]))
    return 0 if passa(linhas) else 1


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv))
