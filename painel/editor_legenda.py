# -*- coding: utf-8 -*-
u"""A legenda fina do editor: a conversao de indice entre a transcricao e a grafia da copy.

O `gerar_legendas.py` ganhou `--ajustes`, um arquivo de excecoes por palavra. A ancora dele e o par
(indice da palavra na TRANSCRICAO, grafia esperada). A trilha de legenda do documento de edicao
ancora os blocos em `palavras: [de, ate]` com indice na lista ALINHADA, que e a dos tokens da grafia
da COPY, porque o texto desenhado na tela e o da copy (o Whisper erra acento e nome: "pochila",
"bobinos"). AS DUAS LISTAS PODEM TER TAMANHOS DIFERENTES, porque o Whisper junta ou separa palavras.

Converter de um lado para o outro e, por isso, obrigatorio para quem escreve o arquivo de ajustes a
partir do documento, e a conversao NAO e inventada aqui: o proprio `alinhar` do gerador ja carrega
`i_tr` em cada item alinhado (o indice da palavra da transcricao de onde o tempo daquele token
saiu), e e ele que este modulo le. Reimplementar o alinhamento seria duas verdades sobre o mesmo
eixo, e a primeira vez que alguem mexesse numa constante do gerador a tela pintaria outra palavra.

OS TRES CASOS, e o que cada um faz:

  um para um          mesmo indice nos dois lados.
  o Whisper separou   a copy tem UM token onde a transcricao tem N palavras ("cincoseis" contra
                      "cinco" "seis"). Da grafia para a transcricao: a primeira daquele trecho, que
                      e o que o `alinhar` guarda. Da transcricao para a grafia: o ultimo token cujo
                      `i_tr` nao passou do indice pedido, ou seja o token que CONTEM aquela palavra.
  o Whisper nao ouviu uma palavra da copy nao tem palavra de transcricao nenhuma (`i_tr` None), e um
                      ajuste nela e RECUSADO. Ancorar na vizinha pintaria a palavra errada e deixar
                      passar calado faria o operador perder o conserto sem saber qual.

ONDE O AJUSTE E GRAVADO, e por que nao no documento. O `legenda_ajustes.json` fica na pasta do
criativo, no formato que o `--ajustes` le, e nao dentro do `edicao-vK.json`. O motivo e o desfazer
parcial: a versao so guarda `registro` se reaplicar as operacoes sobre a versao anterior REPRODUZIR
a foto (edicao_historico), e um campo que nenhuma operacao do `aplicar` produz faria todo salvar com
ajuste de legenda sair com o registro descartado, matando o desfazer parcial em silencio. O ajuste
de legenda nao e operacao do eixo: e um arquivo que o passo de legenda le.

O `p_legendas` ainda nao passa `--ajustes` (aquele arquivo e de outro agente), entao o ajuste gravado
aqui ainda nao chega ao render. O formato e o dele, conferido por teste que carrega o proprio
`carregar_ajustes` e o proprio `ancorar`.
"""
from __future__ import unicode_literals

import os

from construcao import criativos as C
from construcao import edicao as E
from construcao import timeline_calc as TC
from painel import editor_salvar as ES

ARQUIVO = "legenda_ajustes.json"
# os campos de tratamento que o gerador entende, mais o ajuste de bloco. Escritos aqui porque a tela
# precisa saber o que oferecer; a aplicacao deles e do gerador (TRAT_CAMPOS, de lado nenhum copiado)
CAMPOS = ("cor", "cor_contorno", "tamanho", "negrito", "italico", "tags")
CAMPOS_BLOCO = ("texto", "t", "dur")


def _tokens(cd, palavras):
    u"""Os tokens da grafia: a copy.txt, ou as proprias palavras ouvidas quando ela nao existe. E a
    mesma escolha do `edicao._trilha_legenda`, e tem de ser, senao o indice de grafia que a tela
    mostra nao e o indice de grafia que o documento gravou."""
    return C._ler(os.path.join(cd, "copy.txt")).split() or [w.get("word") or "" for w in palavras]


def alinhamento(cd, _cache={}):
    u"""A lista alinhada: um item por token da grafia, com o `i_tr` da transcricao (ou None).

    Cacheada pela PROPRIA entrada (os tokens da grafia e os tempos das palavras ouvidas), e nao pela
    data do arquivo: a tela pede o alinhamento varias vezes numa requisicao (as palavras de cada
    bloco, a conversao de cada ajuste) e o difflib do `alinhar` roda sobre as 232 palavras do
    criativo real. Chavear pela entrada e o que torna o cache impossivel de envelhecer: copy
    reescrita, entrada diferente, alinhamento novo, no mesmo segundo se for o caso."""
    mod = E._mod_legendas()
    if mod is None:
        return []
    tr = C._json(os.path.join(cd, "transcricao.json"), {}) or {}
    palavras = [w for w in TC._palavras(tr) if mod.norm(w.get("word") or "")]
    tokens = _tokens(cd, palavras)
    chave = (tuple(tokens), tuple((w.get("word"), w.get("start"), w.get("end")) for w in palavras))
    if chave in _cache:
        return _cache[chave]
    # `ouvido` e a grafia que o WHISPER escreveu naquela palavra, e nao a da copy. As duas sao
    # diferentes com frequencia ("frost free" na copy e "frostfree" na transcricao, visto no criativo
    # de teste em 18/11/2026) e e a do Whisper que o `ancorar` do gerador compara com a transcricao:
    # mandar a da copy como `texto` faria o gerador procurar uma palavra que nao existe no eixo,
    # reancorar errado ou largar o ajuste com um AVISO que ninguem le.
    out = [{"texto": it["texto"], "i_tr": it["i_tr"], "t": round(float(it["start"]), 2),
            "dur": round(float(it["end"]) - float(it["start"]), 2),
            "ouvido": (palavras[it["i_tr"]].get("word") or u"").strip() if it["i_tr"] is not None else None}
           for it in mod.alinhar(palavras, tokens)]
    _cache.clear()
    _cache[chave] = out
    return out


def indice_tr(cd, i_grafia):
    u"""O indice na transcricao do token de grafia `i_grafia`, ou None quando ele nao tem palavra
    ouvida nenhuma por tras."""
    a = alinhamento(cd)
    if not 0 <= i_grafia < len(a):
        return None
    return a[i_grafia]["i_tr"]


def indice_grafia(cd, i_tr):
    u"""O indice do token de grafia que mostra a palavra `i_tr` da transcricao, ou None.

    Quando o Whisper separou uma palavra da copy em duas, as duas caem no MESMO token: a resposta e
    o ultimo token cujo `i_tr` nao passou de `i_tr`, que e o token que contem aquela palavra."""
    melhor = None
    for i, it in enumerate(alinhamento(cd)):
        if it["i_tr"] is None:
            continue
        if it["i_tr"] <= i_tr:
            melhor = i
        else:
            break
    return melhor


def palavras_do_bloco(cd, bloco):
    u"""As palavras de um bloco de legenda do documento, com o indice dos DOIS lados.

    `grafia` e o indice que o documento usa (`palavras: [de, ate]`, meio aberto, base 0) e `i_tr` e
    o que o arquivo de ajustes usa. E com esta lista que a tela desenha a palavra clicavel."""
    de, ate = (bloco.get("palavras") or [0, 0])[:2]
    a = alinhamento(cd)
    return [dict(a[i], grafia=i) for i in range(max(0, int(de)), min(len(a), int(ate)))]


def ajuste(cd, i_grafia, campos, bloco=None):
    u"""O item de `--ajustes` para o token de grafia `i_grafia`. Devolve (ajuste, erro).

    Sai com `palavra` (o indice na transcricao) e `texto` (a grafia ESPERADA, que e a do Whisper e
    nao a da copy: e com a transcricao que o `ancorar` do gerador compara), mais `palavra_grafia` e
    `grafia`, que sao o indice e o texto que a TELA usa para reencontrar o ajuste. Chave que o
    gerador nao conhece ele ignora, e e de proposito que a tela guarda as dela aqui em vez de num
    arquivo paralelo que envelheceria separado."""
    a = alinhamento(cd)
    try:
        i_grafia = int(i_grafia)
    except (TypeError, ValueError):
        return None, u"o índice da palavra do ajuste não é um número: %r" % (i_grafia,)
    if not 0 <= i_grafia < len(a):
        return None, (u"o ajuste fala da palavra %d e a legenda tem %d palavras: o criativo mudou "
                      u"depois de a tela abrir?" % (i_grafia, len(a)))
    it = a[i_grafia]
    if it["i_tr"] is None:
        return None, (u"a palavra \"%s\" está na copy e o transcritor não a ouviu: ela não tem "
                      u"palavra na transcrição para ancorar o ajuste. Ancorar na vizinha pintaria a "
                      u"palavra errada." % it["texto"])
    out = {"palavra": it["i_tr"], "texto": it.get("ouvido") or it["texto"],
           "palavra_grafia": i_grafia, "grafia": it["texto"]}
    for k in CAMPOS:
        if campos.get(k) is not None:
            out[k] = campos[k]
    b = dict((k, bloco[k]) for k in CAMPOS_BLOCO if (bloco or {}).get(k) is not None)
    if b:
        out["bloco"] = b
    return out, None


def ler(cd):
    u"""Os ajustes gravados, ou []."""
    d = C._json(os.path.join(cd, ARQUIVO)) or {}
    lista = d.get("ajustes") if isinstance(d, dict) else d
    return [a for a in (lista or []) if isinstance(a, dict)]


def gravar(oferta_dir, pasta, pedidos):
    u"""Converte os pedidos da tela (indice de grafia) e grava o arquivo. Devolve (resultado, erro).

    Recusa ANTES de escrever: um pedido que nao ancora derruba o arquivo inteiro, porque gravar os
    outros e calar sobre esse e exatamente o "sumir em silencio" que o formato do gerador existe
    para evitar."""
    cd = ES.caminho(oferta_dir, pasta)
    if not os.path.isdir(cd):
        return None, u"esse criativo não existe nesta oferta: %s" % os.path.basename(cd)
    saida = []
    for p in pedidos or []:
        if not isinstance(p, dict):
            return None, u"um ajuste de legenda veio mal formado: %r" % (p,)
        aj, erro = ajuste(cd, p.get("palavra_grafia"), p, p.get("bloco"))
        if erro:
            return None, erro
        saida.append(aj)
    C._salvar(os.path.join(cd, ARQUIVO), {"ajustes": saida})
    return {"arquivo": ARQUIVO, "ajustes": saida}, None
