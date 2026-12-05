# -*- coding: utf-8 -*-
u"""Fase do upsell em app: a ficha do dono e o ticket `app-<slug>`.

Quem escolhe a oferta que vai ter upsell é o dono, a dedo, pelo botão na tela da construção. A fase
não ranqueia, não compara e não recomenda: a decisão dele é a entrada dela. Este módulo é a ponte
entre o formulário do painel e o fluxo `projetar-upsell`.

O ticket é uma derivada como as outras (`compl-`, `bonus-`, `bump-`): `origem` no ticket da oferta e
`oferta` na pasta dela, então o `{oferta_dir}` entrega ao agente a página, o `docs/`, o
`persona.json` e o material do entregável sem nenhum passo de cópia.

Os quatro campos do formulário são o que nenhuma leitura do repositório deduz. O resto já está em
disco.
"""
import datetime
import io
import json
import os
import re
import shutil
import sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from motor import config

PREFIXO = "app-"
FLUXO = "projetar-upsell"
PRIORIDADE = 3          # a mesma dos criativos: sai quando o dono pede, não num calendário

# Espelha o agente.MERCADO. Não é importado de lá para não puxar o motor inteiro (e o ciclo com
# construcao/) só por quatro linhas; o teste do idioma da oferta cobre as duas pontas.
MERCADOS = {"pt": "BR", "es": "LATAM", "fr": "FR", "en": "EN"}


def _bumps_do_documento(pasta):
    """Os nossos bumps do `docs/05-bumps.md`, pelos cabeçalhos da seção "Bumps nossos".

    É RESERVA, não a fonte: esse arquivo é a lista de candidatos, com os bumps do concorrente em
    número variável mais os nossos três, e quem escolhe o que vai ao checkout é o operador. Os do
    concorrente ficam de fora porque o app sai de um bump nosso, que é o que tem material aqui."""
    # errors="replace" como o painel/dados.ler: um byte inválido aqui subia pelo bumps_sugeridos e
    # pelo _bloco_upsell e devolvia 500 na tela INTEIRA da oferta, não só neste bloco
    try:
        texto = io.open(os.path.join(pasta, "docs", "05-bumps.md"), encoding="utf-8",
                        errors="replace").read()
    except (OSError, IOError):
        return []
    i = texto.find(u"## Bumps nossos")
    if i < 0:
        return []
    fim = texto.find(u"\n## ", i + 1)
    trecho = texto[i:fim if fim > 0 else len(texto)]
    return re.findall(r'^###\s+ORDER BUMP\s+\d+:\s*"(.+?)"', trecho, re.M)


def bumps_sugeridos(t):
    """Os bumps desta oferta, para o formulário oferecer como ponto de partida do que o app faz.

    Vem do `bumps_escolhidos` do ticket `bump-<slug>`, que é o que o operador marcou e foi ao
    checkout. Existe para 23 das 111 pastas; nas outras vale a reserva do documento. Em quem não tem
    nem um nem outro, a lista é vazia e o formulário abre do mesmo jeito."""
    from painel import dados as D
    bt = D.ticket(D.id_derivado("bump-", t["id"]))
    if bt:
        nomes = [original for _, original in D.nomes_bumps(bt)]
        if nomes:
            return nomes
    return _bumps_do_documento(D.pasta_oferta(t))


def mercados(form, t=None):
    """Os mercados marcados no formulário; sem nenhum, o da própria oferta."""
    marcados = [m.strip() for m in (form.get("mercados") or []) if m.strip()]
    if marcados:
        return marcados
    if t is None:
        return [MERCADOS["pt"]]
    from construcao import idiomas as I
    return [MERCADOS.get(I.de_entrada(t.get("entrada") or {}), "BR")]


def texto_da_ficha(form, t=None):
    """A "ficha da decisão" que a skill `projetar-micro-saas` espera como item 1 dos pré-requisitos.

    Na skill original essa ficha vinha de uma fase de decisão que ranqueava candidatos. Aqui ela vem
    do dono, e o documento diz isso com todas as letras: sem essa linha o agente procura uma nota e
    uma comparação que não existem."""
    f = lambda k: (form.get(k, [u""])[0] or u"").strip()
    entrada = (t or {}).get("entrada") or {}
    return (
        u"# Ficha da decisão: upsell em app\n\n"
        u"**Oferta:** %s\n"
        u"**Ticket da construção:** %s\n"
        u"**Decidido por:** o dono, a dedo, no formulário do painel\n"
        u"**Data:** %s\n\n"
        u"## O que o app faz\n\n%s\n\n"
        u"## Mercados da v1\n\n%s\n\n"
        u"## Regras fixas do produto (o que ele nunca pode fazer)\n\n%s\n\n"
        u"## Forma de venda\n\n%s\n"
        % (entrada.get("titulo") or (t or {}).get("oferta") or u"(não informada)",
           (t or {}).get("id") or u"(não informado)",
           datetime.date.today().strftime(u"%d/%m/%Y"),
           f("app_faz") or u"(não informado)",
           u", ".join(mercados(form, t)),
           f("regras_fixas") or u"nenhuma informada pelo dono",
           f("forma_venda") or u"(não informada)"))


FERRAMENTAS = ("yt-dlp", "pdftotext")


def preparar(tid, pasta):
    """Passo 1 do fluxo: cria `Upsell/`, grava a ficha do ticket e confere as ferramentas.

    Devolve a lista do que falta; vazia quer dizer pronto. A ficha vem da entrada do ticket, que é
    onde o `criar` a pôs: assim o agente a lê como arquivo, do mesmo jeito que lê o resto da pasta.

    Confere só se as ferramentas respondem, não se o YouTube deixa baixar. O plano pedia uma baixada
    de verdade aqui, mas o IP desta VPS leva 429 no segundo pedido (medido em 09/11/2026): gastar um
    pedido no passo 1 tira um do passo que precisa dele, e o 429 nem é falha, porque aquele passo
    declara o que não abriu e segue."""
    from painel import dados as D
    faltam = [f for f in FERRAMENTAS if not shutil.which(f)]
    if faltam:
        return [u"falta a ferramenta %s no PATH" % f for f in faltam]
    t = D.ticket(tid)
    if not t:
        return [u"ticket não encontrado: " + tid]
    ficha = (t.get("entrada") or {}).get("ficha")
    if not ficha:
        return [u"o ticket %s não traz a ficha do formulário na entrada" % tid]
    d = os.path.join(pasta, "Upsell")
    if not os.path.isdir(d):
        os.makedirs(d)
    io.open(os.path.join(d, "ficha.md"), "w", encoding="utf-8").write(ficha)
    return []


def criar(t, form):
    """Cria o ticket `app-<slug>` a partir do formulário. Devolve (id, None) ou (None, erro).

    As recusas vêm nesta ordem porque é a ordem em que o operador as entende: de quem não é oferta,
    de oferta sem página, de formulário incompleto, e de ticket que já existe. A última vem antes de
    qualquer escrita, senão o segundo clique sobrescreveria um ticket em andamento."""
    from painel import dados as D
    if not D.eh_raiz(t["id"]):
        return None, u"isto sai da oferta, não de %s: abra a construção dela" % t["id"]
    if not D.construcao_pronta(t):
        return None, u"a página desta oferta ainda não está pronta"
    if not (form.get("app_faz", [u""])[0] or u"").strip():
        return None, u'preencha "o que o app faz": é a frase que a fase inteira persegue'
    tid = D.id_derivado(PREFIXO, t["id"])
    caminho = os.path.join(config.FILA_DIR, tid + ".json")
    if os.path.exists(caminho):
        return None, u"já existe: " + tid
    D.salvar_json(caminho, {
        "id": tid, "oferta": t["oferta"], "fluxo": FLUXO, "prioridade": PRIORIDADE,
        "entrada": dict(t.get("entrada") or {}, ficha=texto_da_ficha(form, t)),
        "estado": "pendente", "passo": 0, "origem": t["id"]})
    return tid, None


def main(argv):
    """`python3 construcao/upsell.py preparar <id do ticket> <pasta da oferta>`, do passo 1."""
    if len(argv) < 4 or argv[1] != "preparar":
        print(u"uso: upsell.py preparar <id do ticket> <pasta da oferta>")
        return 1
    faltas = preparar(argv[2], argv[3])
    for f in faltas:
        print(u"  - %s" % f)
    return 1 if faltas else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
