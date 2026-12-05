# -*- coding: utf-8 -*-
u"""O keyframe das sobreposicoes: quais camadas andam, o que o operador desenhou e onde isso fica.

As camadas `caixinha`, `chip` e `pip` do `compor.py` aceitam `movimento`: uma lista de pontos no
tempo ABSOLUTO do video, cada um com `t` e qualquer subconjunto de `x`, `y` e `escala` (x e y sao a
fracao da tela onde fica o CENTRO da camada; escala e multiplicador do tamanho de hoje), com
interpolacao linear entre pontos. As outras (`fundo`, `dividida`, `moldura`, `noticia`) ocupam a tela
inteira ou tem geometria propria, e oferecer keyframe nelas seria um controle que nao faz nada.

A VALIDACAO E DO MOTOR, SEMPRE. `compor.pontos_do_movimento` e quem recusa ponto fora da janela da
camada, campo desconhecido, posicao em pixels e dois pontos do mesmo eixo no mesmo milissegundo, e a
frase dele nomeia camada, ponto e janela. Esta tela nao tem regra propria nenhuma: ela monta a
composicao com o movimento desenhado e chama `validar_movimentos`, que e exatamente o que o
`camadas_para_o_final` chama antes de qualquer encode. Ponto fora da janela e recusado ANTES de
gravar.

ONDE O MOVIMENTO FICA, e por que nao no `_composicao.json`. Aquele arquivo e REESCRITO a cada render
(o `criativo_passo.p_renderizar` chama `formatos.montar` e grava por cima), entao movimento gravado
la morreria no render seguinte, que e o mesmo defeito que o ajuste de legenda a mao tinha. E nao fica
no `edicao-vK.json` por outro motivo, o do desfazer parcial: a versao so guarda `registro` se
reaplicar as operacoes sobre a anterior reproduzir a foto, e `movimento` nao e produzido por nenhuma
operacao do `edicao_operar.aplicar`, entao gravar no documento faria todo salvar com keyframe sair
com o registro descartado. Fica num arquivo proprio, `movimentos.json`, indexado pela POSICAO da
camada na composicao, que e a identidade que o `formatos.montar` reproduz a cada render.
"""
from __future__ import unicode_literals

import json
import os

from construcao import criativos as C
from painel import editor_salvar as ES

ARQUIVO = "movimentos.json"
COMPOSICAO = "_composicao.json"


def motor(_cache=[]):
    u"""O proprio compor.py da skill, carregado por caminho, como o `edicao._mod_legendas` faz com o
    gerador de legendas. Sem ele a tela abre e diz que nao da para validar, em vez de validar com
    outra regra."""
    if _cache:
        return _cache[0]
    mod = None
    try:
        import importlib.util
        p = os.path.join(C.SCRIPTS, "compor.py")
        spec = importlib.util.spec_from_file_location("_compor_do_editor", p)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
    except Exception:
        mod = None
    _cache.append(mod)
    return mod


def _comp_do_disco(cd):
    return C._json(os.path.join(cd, COMPOSICAO)) or {}


def ler(cd):
    u"""{indice da camada (texto): [pontos]} do disco."""
    d = C._json(os.path.join(cd, ARQUIVO)) or {}
    m = d.get("movimentos") if isinstance(d, dict) else None
    return dict((u"%s" % k, v) for k, v in (m or {}).items() if isinstance(v, list))


def tipos_que_andam():
    mod = motor()
    return tuple(getattr(mod, "TIPOS_COM_MOVIMENTO", ("caixinha", "chip", "pip")))


def camadas(cd):
    u"""As camadas que andam, com a janela de cada uma e o movimento ja desenhado."""
    movs = ler(cd)
    andam = tipos_que_andam()
    out = []
    for i, c in enumerate(_comp_do_disco(cd).get("camadas") or []):
        if c.get("tipo") not in andam:
            continue
        out.append({"indice": i, "tipo": c.get("tipo"),
                    "de": round(float(c.get("de") or 0), 3),
                    "ate": None if c.get("ate") is None else round(float(c["ate"]), 3),
                    "arquivo": os.path.basename(c.get("arquivo") or c.get("path") or u""),
                    "movimento": movs.get(u"%d" % i) or []})
    return out


def porque_sem_camadas(cd):
    u"""A frase que a tela mostra quando nao ha camada para mover: dizer qual dos casos e, em vez de
    uma lista vazia que parece defeito."""
    comp = _comp_do_disco(cd)
    if not comp:
        return (u"este criativo não tem _composicao.json: o formato (caixinha, chip, tela dividida) é "
                u"montado no passo de render, e sem ele não há camada para mover")
    cs = comp.get("camadas") or []
    if not cs:
        return u"a composição deste criativo não tem camada nenhuma: o formato é tela inteira"
    if not camadas(cd):
        return (u"as %d camada(s) deste criativo são %s: tela inteira ou geometria própria, e nenhuma "
                u"delas anda. Keyframe existe em %s."
                % (len(cs), u", ".join(sorted(set((c.get("tipo") or u"?") for c in cs))),
                   u", ".join(tipos_que_andam())))
    return u""


def composicao(cd, movimentos=None):
    u"""A composicao do disco com os movimentos enxertados nas camadas, para o motor validar.

    Nao grava: e a mesma coisa que o `propor_desfazer` faz com o documento, e pelo mesmo motivo."""
    comp = json.loads(json.dumps(_comp_do_disco(cd)))
    movs = ler(cd) if movimentos is None else movimentos
    for i, c in enumerate(comp.get("camadas") or []):
        pontos = movs.get(u"%d" % i)
        if pontos:
            c["movimento"] = pontos
        else:
            c.pop("movimento", None)
    return comp


def validar(cd, movimentos):
    u"""A frase da recusa, ou None quando esta tudo certo. A regra e do motor, inteira."""
    comp = _comp_do_disco(cd)
    cs = comp.get("camadas") or []
    andam = tipos_que_andam()
    for k, pontos in sorted((movimentos or {}).items()):
        try:
            i = int(k)
        except (TypeError, ValueError):
            return u"o movimento veio indexado por %r, e o índice de uma camada é um número" % (k,)
        if not 0 <= i < len(cs):
            return (u"o movimento fala da camada %d e a composição tem %d: ela foi remontada depois "
                    u"de a tela abrir?" % (i, len(cs)))
        if cs[i].get("tipo") not in andam:
            return (u"a camada %d é do tipo %s, que ocupa a tela inteira ou tem geometria própria: "
                    u"movimento existe em %s" % (i, cs[i].get("tipo"), u", ".join(andam)))
        if not isinstance(pontos, list):
            return u"o movimento da camada %d não é uma lista de pontos" % i
    mod = motor()
    if mod is None:
        return (u"o compor.py da skill não está em %s: sem ele não dá para conferir se os pontos "
                u"caem dentro da janela da camada, e gravar sem conferir faria a camada sumir no "
                u"meio do deslize" % C.SCRIPTS)
    try:
        mod.validar_movimentos(composicao(cd, movimentos or {}))
    except ValueError as ex:
        return u"%s" % ex
    return None


def gravar(oferta_dir, pasta, movimentos):
    u"""Valida pelo motor e grava o movimentos.json. Devolve (resultado, erro).

    Camada com lista vazia perde a chave: movimento vazio e indistinguivel de ausente, pela mesma
    razao que o enquadramento neutro nao e gravado (a camada parada nao paga o `scale` com
    eval=frame, que custa 21 ms por quadro no lanczos)."""
    cd = ES.caminho(oferta_dir, pasta)
    if not os.path.isdir(cd):
        return None, u"esse criativo não existe nesta oferta: %s" % os.path.basename(cd)
    if not isinstance(movimentos, dict):
        return None, u"os movimentos vêm como {índice da camada: [pontos]}, e veio outra coisa"
    erro = validar(cd, movimentos)
    if erro:
        return None, erro
    limpos = dict((u"%s" % k, v) for k, v in movimentos.items() if v)
    C._salvar(os.path.join(cd, ARQUIVO), {"movimentos": limpos})
    return {"arquivo": ARQUIVO, "camadas": len(limpos)}, None
