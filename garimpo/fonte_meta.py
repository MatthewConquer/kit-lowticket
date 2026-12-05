# -*- coding: utf-8 -*-
u"""A fonte do garimpo: roda o coletor da Biblioteca de Anúncios da Meta e grava o payload do dia.

    python3 garimpo/fonte_meta.py                      coleta e grava $FONTE_DIR/02-dados/escala_payload.json
    python3 garimpo/fonte_meta.py --keywords "a, b"    palavras-chave desta rodada (em vez de GARIMPO_KEYWORDS)
    python3 garimpo/fonte_meta.py --por-keyword 40     quantos anúncios por palavra-chave
    python3 garimpo/fonte_meta.py --dry                só mostra o resumo, não grava

Quem coleta é `coletor/coletar.js` (Node + playwright-core, coleta direta na Biblioteca, sem
serviço de terceiro). Ele devolve ANÚNCIO; o garimpo precisa de OFERTA. Este arquivo faz a ponte:
agrupa os anúncios pela página de destino, e de cada grupo monta uma linha de `offers[]` no mesmo
formato que o `selecionar.py` já lê (`d`, `slug`, `url`, `titulo`, `status`, `score`, `max_days`,
`advertisers[]`, `ads[]`, e `meta.data`). Nada aqui acessa a rede: a rede é do coletor.

Variáveis de ambiente: FONTE_DIR (pasta de dados, padrão ~/fonte), GARIMPO_KEYWORDS (lista separada
por vírgula), GARIMPO_POR_KEYWORD (padrão 25), GARIMPO_MIN_DIAS (0), GARIMPO_MAX_DIAS (30),
COLETOR_DIR (padrão <raiz>/coletor), NODE_BIN (padrão "node").

=============================================================================================
A HEURÍSTICA DE `status` E `score` (é heurística, e é esta)
=============================================================================================
A Biblioteca de Anúncios NÃO diz quanto a oferta gasta. Um radar pago pode cravar "escalando" porque
tem histórico de verba; aqui esse número não existe, e inventá-lo seria pior do que derivá-lo na
cara. O que a Biblioteca entrega, por oferta, é só isto:

  dias    `max_days`: há quantos dias está no ar o anúncio MAIS ANTIGO que aponta para a página
  adv     quantos anunciantes (contas/páginas diferentes) empurram a MESMA página de destino
  var     quantas variações DIFERENTES de anúncio a oferta roda (deduplicadas por criativo,
          pelo `construcao.anuncios.deduplicar`: doze vídeos com o mesmo texto são doze, não um)

Dos três, os dois que custam dinheiro são `adv` e `var`: mais de uma conta empurrando a mesma
página, ou várias variações no ar ao mesmo tempo, é alguém com verba iterando criativo. `dias` só
prova que a oferta SOBREVIVEU, não que está subindo.

  status = "escalando"  se (adv >= 2 ou var >= 3) e dias <= 21
           "rodando"    em todo o resto

    - largura (adv/var) é o sinal de verba subindo; é ela que separa os dois status.
    - o teto de 21 dias existe porque largura com 60 dias no ar é oferta ESTABELECIDA, não oferta
      subindo: ela entra como "rodando", que é o que ela é.
    - a oferta com um anunciante, uma variação e dois dias no ar é "rodando": pode ser um teste que
      morre amanhã, e chamar isso de escalando encheria a cota mais cara do garimpo de ruído.

  score = 40 * min(var, 10)/10  +  30 * min(adv, 5)/5  +  30 * min(dias, 30)/30     (0 a 100)

    - o score só ORDENA dentro do status (o `selecionar.py` usa `-score` para escolher quem entra
      na cota); não decide se entra.
    - var pesa mais (40) por ser o sinal direto de criativo sendo trocado com verba atrás; adv vem
      depois (30); dias é o mais fraco (30 e saturando em 30 dias) porque só mede sobrevivência.
    - cada termo tem teto para que um eixo só não domine: 40 variações de uma conta não valem mais
      que 10 variações de uma conta, e 90 dias no ar não compram a primeira posição.

Se um dia a coleta passar a trazer verba, impressões ou alcance, o lugar de mudar é aqui, em
`derivar()`, e os testes de `tests/test_garimpo_fonte_meta.py` dizem o que está sendo prometido.
"""
from __future__ import print_function, unicode_literals
import io
import json
import os
import re
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor import config
from construcao import anuncios

FONTE = os.environ.get("FONTE_DIR") or os.path.join(config.HOME, "fonte")
COLETOR = os.environ.get("COLETOR_DIR") or os.path.join(config.RAIZ, "coletor")
NODE = os.environ.get("NODE_BIN") or "node"
PAYLOAD = os.path.join("02-dados", "escala_payload.json")
SAIDA_COLETOR = os.path.join("02-dados", "coletor")   # consolidado do coletor, dentro do FONTE_DIR
TIMEOUT = int(os.environ.get("GARIMPO_TIMEOUT") or 3600)

PESO_VARIACOES, TETO_VARIACOES = 40.0, 10
PESO_ANUNCIANTES, TETO_ANUNCIANTES = 30.0, 5
PESO_DIAS, TETO_DIAS = 30.0, 30
ESCALANDO_MIN_ANUNCIANTES = 2     # duas contas na mesma página de destino
ESCALANDO_MIN_VARIACOES = 3       # três criativos diferentes no ar
ESCALANDO_MAX_DIAS = 21           # acima disso é oferta estabelecida, não oferta subindo

_DIAS_SEM_DATA = 9999             # o coletor usa isto quando não conseguiu ler a data de início


def keywords(texto=None):
    u"""As palavras-chave desta rodada: o argumento, senão GARIMPO_KEYWORDS."""
    bruto = texto if texto is not None else (os.environ.get("GARIMPO_KEYWORDS") or "")
    return [k.strip() for k in re.split(r"[,\n]", bruto) if k.strip()]


def _inteiro(valor, padrao):
    try:
        return int(str(valor).strip())
    except (TypeError, ValueError):
        return padrao


def opcoes(kws=None, por_keyword=None, min_dias=None, max_dias=None):
    u"""Os parâmetros da coleta, com o env como padrão de cada um."""
    return {
        "keywords": keywords(kws),
        "target": _inteiro(por_keyword if por_keyword is not None else os.environ.get("GARIMPO_POR_KEYWORD"), 25),
        "min_dias": _inteiro(min_dias if min_dias is not None else os.environ.get("GARIMPO_MIN_DIAS"), 0),
        "max_dias": _inteiro(max_dias if max_dias is not None else os.environ.get("GARIMPO_MAX_DIAS"), 30),
    }


# ----------------------------------------------------------------------------- rodar o coletor

def comando(op, coletor=None):
    coletor = coletor or COLETOR
    return [NODE, os.path.join(coletor, "coletar.js"),
            "--keywords", ", ".join(op["keywords"]),
            "--target", str(op["target"]),
            "--min-days", str(op["min_dias"]),
            "--max-days", str(op["max_dias"]),
            "--dedupe-identical", "true"]


def _relatorio_json(fonte=None):
    return os.path.join(fonte or FONTE, SAIDA_COLETOR, "biblioteca.json")


def ler_relatorio(fonte=None):
    u"""O consolidado do coletor, ou {} quando ele ainda não existe."""
    try:
        with io.open(_relatorio_json(fonte), encoding="utf-8") as f:
            return json.load(f) or {}
    except Exception:
        return {}


def coletar(op=None, fonte=None, coletor=None, rodar=None):
    u"""Roda o coletor. Devolve (relatorio, erro): erro vazio quando deu certo.

    Coletor que falha NÃO apaga o consolidado anterior: devolve o que já estava gravado junto com o
    motivo, e quem decide o que fazer com dado velho é o `selecionar.py` (que avisa)."""
    op = op or opcoes()
    fonte = fonte or FONTE
    coletor = coletor or COLETOR
    if not op["keywords"]:
        return ler_relatorio(fonte), u"nenhuma palavra-chave configurada: ponha GARIMPO_KEYWORDS no agentes.env ou passe --keywords"
    entrada = os.path.join(coletor, "coletar.js")
    if not os.path.exists(entrada):
        return ler_relatorio(fonte), u"não achei o coletor em %s (COLETOR_DIR)" % entrada
    saida = os.path.join(fonte, SAIDA_COLETOR)
    try:
        os.makedirs(saida)
    except OSError:
        pass
    amb = dict(os.environ)
    amb["BIBLIOTECA_OUTPUT_DIR"] = saida
    rodar = rodar or _rodar
    try:
        codigo, texto = rodar(comando(op, coletor), amb, coletor)
    except Exception as ex:                      # node ausente, pasta errada: motivo, nunca exceção
        return ler_relatorio(fonte), u"não consegui rodar o coletor (%s): %s" % (NODE, str(ex)[:300])
    if codigo:
        return ler_relatorio(fonte), u"o coletor saiu com erro %s: %s" % (codigo, u" ".join(texto.split())[-300:])
    return ler_relatorio(fonte), u""


def _rodar(cmd, amb, cwd):
    p = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
                       timeout=TIMEOUT, env=amb, cwd=cwd)
    return p.returncode, ((p.stdout or "") + (p.stderr or "")).strip()


# ----------------------------------------------------------------------------- anúncio -> oferta

def destino(dest):
    u"""(dominio, slug, url) da página de destino do anúncio; ('', '', '') se não der para ler."""
    u = (dest or "").strip()
    if not re.match(r"^https?://", u, re.I):
        return "", "", ""
    u = u.split("#")[0].split("?")[0]
    resto = re.sub(r"^https?://", "", u, flags=re.I)
    partes = resto.split("/", 1)
    dominio = re.sub(r"^www\.", "", partes[0].lower()).strip()
    if not dominio or "." not in dominio:
        return "", "", ""
    slug = (partes[1] if len(partes) > 1 else "").strip("/")
    return dominio, slug, "https://%s/%s" % (dominio, slug) if slug else "https://%s/" % dominio


def _dias(ad):
    d = _inteiro(ad.get("days"), 0)
    return 0 if d < 0 or d >= _DIAS_SEM_DATA else d


def para_ad_do_payload(ad):
    u"""O anúncio no formato que o `construcao.anuncios` consome (text/days/page/fbid/mtype/vurl).

    `poster` fica vazio de propósito: aquele campo é base64 e o coletor indexa a URL da mídia, não
    os bytes. Vídeo entra em `vurl`, que o anuncios.py grava e mostra no ORIGEM.md."""
    media = ad.get("media") or {}
    return {"text": ad.get("text") or "",
            "days": _dias(ad),
            "page": ad.get("page") or "",
            "fbid": str(ad.get("id") or ""),
            "mtype": "video" if media.get("type") == "video" else "image",
            "poster": "",
            "vurl": media.get("url") or "" if media.get("type") == "video" else ""}


def derivar(dias, anunciantes, variacoes):
    u"""(status, score) a partir dos três sinais da Biblioteca. A justificativa está no cabeçalho."""
    score = (PESO_VARIACOES * min(variacoes, TETO_VARIACOES) / TETO_VARIACOES
             + PESO_ANUNCIANTES * min(anunciantes, TETO_ANUNCIANTES) / TETO_ANUNCIANTES
             + PESO_DIAS * min(dias, TETO_DIAS) / TETO_DIAS)
    largo = anunciantes >= ESCALANDO_MIN_ANUNCIANTES or variacoes >= ESCALANDO_MIN_VARIACOES
    status = "escalando" if (largo and dias <= ESCALANDO_MAX_DIAS) else "rodando"
    return status, int(round(score))


def _anuncios_do_relatorio(relatorio):
    for kw in (relatorio.get("keywordOrder") or list((relatorio.get("data") or {}).keys())):
        for ad in (relatorio.get("data") or {}).get(kw) or []:
            yield ad


def payload(relatorio, data=None):
    u"""O escala_payload.json inteiro, a partir do consolidado do coletor.

    Um `offers[]` por PÁGINA DE DESTINO: anúncio de contas diferentes apontando para a mesma página
    é a mesma oferta, e é justamente isso que vira sinal de escala."""
    grupos = {}
    for ad in _anuncios_do_relatorio(relatorio):
        dominio, slug, url = destino(ad.get("dest"))
        if not url:
            continue
        g = grupos.setdefault(url, {"d": dominio, "slug": slug, "url": url, "ads": []})
        g["ads"].append(ad)
    offers = []
    for url in sorted(grupos):
        g = grupos[url]
        ads = [para_ad_do_payload(a) for a in g["ads"]]
        unicos = anuncios.deduplicar(ads)
        anunciantes = []
        for a in sorted(g["ads"], key=lambda x: -_dias(x)):
            nome = " ".join((a.get("page") or "").split())
            if nome and nome not in anunciantes:
                anunciantes.append(nome)
        dias = max([a["days"] for a in ads] or [0])
        status, score = derivar(dias, len(anunciantes), len(unicos))
        offers.append({"d": g["d"], "slug": g["slug"], "url": url,
                       # a Biblioteca não dá o título da página de vendas (ela é baixada depois, no
                       # primeiro passo do fluxo): o rótulo que existe é o anunciante
                       "titulo": (anunciantes[0] if anunciantes else g["d"])[:120],
                       "status": status, "score": score, "max_days": dias,
                       "advertisers": anunciantes, "ads": unicos})
    offers.sort(key=lambda o: (-o["score"], o["url"]))
    gerado = str(relatorio.get("generatedAt") or "")[:10]
    if not re.match(r"^\d{4}-\d{2}-\d{2}$", gerado):
        gerado = time.strftime("%Y-%m-%d") if relatorio else ""
    return {"meta": {"data": gerado, "fonte": "biblioteca-meta-ads",
                     "keywords": list(relatorio.get("keywordOrder") or []),
                     "anuncios": sum(len(o["ads"]) for o in offers)},
            "offers": offers}


def gravar(pl, fonte=None):
    u"""Grava o payload em $FONTE_DIR/02-dados/escala_payload.json (tmp + replace, nunca pela metade)."""
    alvo = os.path.join(fonte or FONTE, PAYLOAD)
    pasta = os.path.dirname(alvo)
    if not os.path.isdir(pasta):
        os.makedirs(pasta)
    tmp = alvo + ".tmp"
    with io.open(tmp, "w", encoding="utf-8") as f:
        f.write(json.dumps(pl, ensure_ascii=False, indent=1))
    os.replace(tmp, alvo)
    return alvo


def atualizar(op=None, fonte=None, coletor=None, rodar=None):
    u"""Coleta e grava o payload do dia. Devolve '' se deu certo, senão o motivo.

    Coleta que falhou ou voltou vazia NÃO sobrescreve o payload anterior: é melhor o garimpo
    escolher com o payload de ontem e avisar do que escolher com zero oferta."""
    relatorio, erro = coletar(op, fonte, coletor, rodar)
    pl = payload(relatorio)
    if erro:
        return erro
    if not pl["offers"]:
        return (u"a coleta na Biblioteca voltou sem nenhuma oferta: confira as palavras-chave"
                u" (GARIMPO_KEYWORDS) e se o coletor está instalado (npm install em coletor/)")
    gravar(pl, fonte)
    return u""


def main(argv=None):
    argv = sys.argv[1:] if argv is None else argv

    def arg(flag, padrao=None):
        return argv[argv.index(flag) + 1] if flag in argv and len(argv) > argv.index(flag) + 1 else padrao

    op = opcoes(arg("--keywords"), arg("--por-keyword"), arg("--min-dias"), arg("--max-dias"))
    print(u"coleta: %d palavra(s)-chave, %d anúncios por palavra, %d a %d dias no ar"
          % (len(op["keywords"]), op["target"], op["min_dias"], op["max_dias"]))
    relatorio, erro = coletar(op)
    pl = payload(relatorio)
    n = {s: sum(1 for o in pl["offers"] if o["status"] == s) for s in ("escalando", "rodando")}
    print(u"coleta de %s: %d ofertas (%d escalando, %d rodando), %d anúncios"
          % (pl["meta"]["data"] or u"?", len(pl["offers"]), n["escalando"], n["rodando"], pl["meta"]["anuncios"]))
    if erro:
        print(u"ERRO: " + erro, file=sys.stderr)
    if "--dry" in argv:
        print(u"(dry) nada gravado")
        return 1 if erro else 0
    if erro or not pl["offers"]:
        print(u"payload NÃO gravado (o anterior fica como está)", file=sys.stderr)
        return 1
    print(u"gravado: " + gravar(pl))
    return 0


if __name__ == "__main__":
    sys.exit(main())
