# -*- coding: utf-8 -*-
u"""Reconstrói o índice do painel (painel/dados/<lote>/<id>.json) a partir das pastas das concepções.

    python3 garimpo/reconstruir.py --dry      só conta o que faria
    python3 garimpo/reconstruir.py            escreve o que estiver faltando

Em 27/11/2026 o `painel/dados/<lote>/` foi esvaziado a pedido, para a tela abrir limpa para as
ofertas novas. As 831 pastas de concepção em `ofertas/GARIMPO` ficaram inteiras, com os três .md, a
triagem, as modelagens, os estilos e a página: o que sumiu foi o cartão que a tela monta a partir
delas.

O `publicar.py` não serve para refazer, porque ele lê o TICKET da fila e a fila está vazia (o ticket
sai quando o fluxo termina). Então aqui a leitura é da PASTA, que é de onde o próprio publicar.py
tirava quase tudo. O formato do registro é o dele, chave por chave.

O que NÃO volta, e é por isso que entra vazio em vez de chutado:

  - `decisao`, `aprovacoes`, `ideias_descartadas`: eram decisão do operador e moravam só no arquivo
    apagado. Entram vazios, do mesmo jeito que o publicar.py os cria na primeira publicação.
  - `status`, `score`, `dias`, `anunciantes`, `operador`: vinham do payload da fonte pelo ticket.
    Voltam só para a concepção que ainda está no payload de hoje; para a antiga o campo fica
    AUSENTE. Chutar "rodando" num domínio que parou seria o painel afirmando o que não sabe, e o
    filtro de status da tela do garimpo passaria a mentir.

Nunca sobrescreve: cartão que já existe fica como está, porque um cartão vivo pode ter decisão do
operador e ela não volta se for por cima.
"""
from __future__ import print_function, unicode_literals
import io
import json
import os
import re
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor import config

DADOS = os.path.join(config.RAIZ, "painel", "dados")
GARIMPO = os.path.join(config.OFERTAS_DIR, "GARIMPO")
LOTE = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def ler(p, padrao=u""):
    try:
        with io.open(p, encoding="utf-8", errors="replace") as f:
            return f.read()
    except Exception:
        return padrao


def ler_json(p, padrao=None):
    try:
        with io.open(p, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return padrao


def norm(url):
    u = (url or "").strip().lower().split("#")[0].split("?")[0]
    return re.sub(r"^https?://", "", u).rstrip("/")


def entrada_da_pasta(pasta, id_):
    u"""url, titulo, dominio e anuncios, lidos da pasta. Sem pagina.txt, o título é o id: a tela usa
    `titulo or id`, e um cartão sem nome nenhum é pior do que um cartão com o id."""
    txt = ler(os.path.join(pasta, "pagina.txt"))
    m_url = re.search(r"(?m)^URL: (.+)$", txt)
    m_tit = re.search(r"(?m)^TÍTULO: (.+)$", txt)
    url = (m_url.group(1).strip() if m_url else u"")
    titulo = (m_tit.group(1).strip()[:120] if m_tit else u"") or id_
    return {"url": url, "titulo": titulo, "dominio": norm(url).split("/")[0],
            "anuncios": ler_json(os.path.join(pasta, "anuncios.json"), []) or []}


def enriquecer(entrada, payload):
    u"""Põe de volta o que vinha da fonte, e SÓ se a oferta ainda estiver no payload de hoje."""
    o = payload.get(norm(entrada.get("url"))) if entrada.get("url") else None
    if not o:
        return entrada
    for k in ("status", "score", "dias", "anunciantes"):
        if o.get(k) is not None:
            entrada[k] = o[k]
    return entrada


def registro_da_pasta(id_, lote, pasta, payload, ofertas_dir=None):
    tri = ler_json(os.path.join(pasta, "triagem.json"), {}) or {}
    return {"id": id_, "lote": lote, "pasta": pasta,
            "entrada": enriquecer(entrada_da_pasta(pasta, id_), payload),
            "publicado": time.strftime("%Y-%m-%d %H:%M"),
            "reconstruido": time.strftime("%Y-%m-%d %H:%M") + u" (indice refeito da pasta; decisao do operador nao volta)",
            "triagem": tri, "aprovado_triagem": bool(tri.get("aprovado")), "nota": tri.get("nota"),
            "tabelas_md": ler(os.path.join(pasta, "01-tabelas.md")),
            "triagem_md": ler(os.path.join(pasta, "02-triagem.md")),
            "modelagens_md": ler(os.path.join(pasta, "03-modelagens.md")),
            "modelagens": ler_json(os.path.join(pasta, "modelagens.json"), []) or [],
            "recomendacao": ler_json(os.path.join(pasta, "estilos_recomendados.json"), {}) or {},
            "decisao": None, "ideias_descartadas": [], "aprovacoes": None}


def payload_da_fonte(caminho=None):
    u"""url normalizada -> o que a coleta da Biblioteca sabe hoje. Payload ausente devolve {}: a
    reconstrução roda sem ele, só sem os campos de status."""
    p = caminho or os.path.join(os.environ.get("FONTE_DIR") or os.path.join(config.HOME, "fonte"),
                                "02-dados", "escala_payload.json")
    d = ler_json(p, {}) or {}
    saida = {}
    for o in d.get("offers") or []:
        url = o.get("url") or ("https://%s/%s" % (o.get("d", ""), o.get("slug", "")))
        saida[norm(url)] = {"status": o.get("status"), "score": o.get("score"),
                            "dias": o.get("max_days"), "anunciantes": o.get("advertisers")}
    return saida


def reconstruir(garimpo=None, dados=None, payload=None, ofertas_dir=None, dry=False):
    garimpo = garimpo or GARIMPO
    dados = dados or DADOS
    payload = payload if payload is not None else payload_da_fonte()
    n = {"lotes": 0, "escritos": 0, "ja_existiam": 0, "sem_triagem": 0, "com_status": 0}
    if not os.path.isdir(garimpo):
        return n
    for lote in sorted(os.listdir(garimpo)):
        d = os.path.join(garimpo, lote)
        # nome que não é data nunca pode virar lote: o `registro()` do painel acha o arquivo por
        # id[:10], e um "rascunho" ali deixaria um cartão que a tela nunca abre
        if not LOTE.match(lote) or not os.path.isdir(d):
            continue
        nomes = sorted(x for x in os.listdir(d) if os.path.isdir(os.path.join(d, x)))
        if not nomes:
            continue
        n["lotes"] += 1
        destino = os.path.join(dados, lote)
        ids = []
        for nome in nomes:
            id_ = u"%s-%s" % (lote, nome)
            ids.append(id_)
            alvo = os.path.join(destino, id_ + ".json")
            if os.path.exists(alvo):
                n["ja_existiam"] += 1
                continue
            reg = registro_da_pasta(id_, lote, os.path.join(d, nome), payload, ofertas_dir)
            if not reg["triagem"]:
                n["sem_triagem"] += 1
            if reg["entrada"].get("status"):
                n["com_status"] += 1
            n["escritos"] += 1
            if dry:
                continue
            if not os.path.isdir(destino):
                os.makedirs(destino)
            with io.open(alvo, "w", encoding="utf-8") as f:
                f.write(json.dumps(reg, ensure_ascii=False, indent=1))
        arq = os.path.join(destino, "_lote.json")
        if not dry and ids and not os.path.exists(arq):
            if not os.path.isdir(destino):
                os.makedirs(destino)
            # `resumo_enviado` já preenchido: sem isso, o publicar.py do próximo ticket acharia o
            # lote "novo" e mandaria no Telegram o resumo de um garimpo de setembro
            info = {"ids": ids, "completado": time.strftime("%Y-%m-%d %H:%M"),
                    "resumo_enviado": time.strftime("%Y-%m-%d %H:%M"), "reconstruido": True}
            with io.open(arq, "w", encoding="utf-8") as f:
                f.write(json.dumps(info, ensure_ascii=False, indent=1))
    return n


if __name__ == "__main__":
    dry = "--dry" in sys.argv[1:]
    n = reconstruir(dry=dry)
    print(u"lotes %d | cartoes escritos %d | ja existiam %d | sem triagem %d | com status da fonte %d%s"
          % (n["lotes"], n["escritos"], n["ja_existiam"], n["sem_triagem"], n["com_status"],
             u"  (dry run: nada gravado)" if dry else u""))
