# -*- coding: utf-8 -*-
u"""A resposta do dono a um passo `humano`, venha ela do Telegram ou do painel.

Isto morava dentro do `telegram_bot.py`, e nada aqui tem a ver com Telegram: confere o estado e
escreve no ticket. Enquanto estava lá, o painel sabia mostrar a pergunta e não sabia recebê-la, e
o botão da tela de construção era um span morto mandando o dono para o celular.

Quem chamou é que avisa: o bot responde no chat, o painel avisa no chat que a resposta veio por
lá. Gravado o ticket, o despachante pega em menos de um segundo e o fluxo volta do passo parado.
"""
import io
import json
import os

from . import config


def responder(id_, resposta):
    """Grava a resposta e devolve (ok, recado). O recado é o que a tela ou o chat mostra."""
    id_ = (id_ or u"").strip().lower()
    resposta = (resposta or u"").strip()
    if not resposta:
        return False, u"escreva a resposta antes de enviar"
    caminho = os.path.join(config.FILA_DIR, id_ + ".json")
    if not os.path.exists(caminho):
        return False, u"não achei o ticket %s" % id_
    with io.open(caminho, encoding="utf-8") as f:
        t = json.load(f)
    if t.get("estado") != "aguardando_humano":
        return False, u"%s não está esperando resposta (estado: %s)" % (id_, t.get("estado"))
    t.setdefault("humano", {})["resposta"] = resposta
    t["estado"] = "em_andamento"
    with io.open(caminho, "w", encoding="utf-8") as f:
        f.write(json.dumps(t, ensure_ascii=False, indent=1) + u"\n")
    return True, u"%s: resposta recebida, retomando" % id_
