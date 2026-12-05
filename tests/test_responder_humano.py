# -*- coding: utf-8 -*-
u"""Responder um passo `humano` é escrever no ticket, e isso não tem nada de Telegram.

A função morava dentro do `telegram_bot.py`, e por isso o painel mostrava a pergunta e mandava o
dono ir para o celular: o botão da tela de construção era um span morto, "responda ao bot no
Telegram". Aqui ela passa a morar num lugar comum, e o bot e o painel chamam a mesma coisa.

Uma mudança de comportamento do bot entra junto: resposta vazia passa a ser recusada. Antes,
mandar "<id>:" sozinho devolvia o ticket para a fila com a resposta em branco, e o agente recebia
o vazio como se fosse a decisão do dono.
"""
import io
import json
import os
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

import telegram_bot
from motor import config, humano

ESPERANDO = {u"id": u"app-x", u"fluxo": u"projetar-upsell", u"estado": u"aguardando_humano", u"passo": 11,
             u"humano": {u"passo": 11, u"pergunta": u"Aprovado?", u"resposta": None,
                         u"desde": u"2026-11-10 20:00:00"}}


class Base(unittest.TestCase):
    def setUp(self):
        for f in os.listdir(config.FILA_DIR):
            os.remove(os.path.join(config.FILA_DIR, f))
        self.gravar(ESPERANDO)

    def gravar(self, t):
        caminho = os.path.join(config.FILA_DIR, t[u"id"] + ".json")
        with io.open(caminho, "w", encoding="utf-8") as f:
            f.write(json.dumps(t, ensure_ascii=False, indent=1))
        return caminho

    def ler(self, id_=u"app-x"):
        with io.open(os.path.join(config.FILA_DIR, id_ + ".json"), encoding="utf-8") as f:
            return json.load(f)


class Responder(Base):
    def test_a_resposta_volta_o_ticket_para_a_fila(self):
        ok, recado = humano.responder(u"app-x", u"  aprovado  ")
        self.assertTrue(ok, recado)
        t = self.ler()
        self.assertEqual(t[u"estado"], u"em_andamento")
        self.assertEqual(t[u"humano"][u"resposta"], u"aprovado")
        self.assertEqual(t[u"humano"][u"passo"], 11)

    def test_resposta_vazia_nao_mexe_no_ticket(self):
        ok, recado = humano.responder(u"app-x", u"   ")
        self.assertFalse(ok)
        self.assertIn(u"resposta", recado)
        t = self.ler()
        self.assertEqual(t[u"estado"], u"aguardando_humano")
        self.assertIsNone(t[u"humano"][u"resposta"])

    def test_ticket_que_nao_espera_e_recusado(self):
        self.gravar(dict(ESPERANDO, estado=u"em_andamento"))
        ok, recado = humano.responder(u"app-x", u"aprovado")
        self.assertFalse(ok)
        self.assertIn(u"em_andamento", recado)
        self.assertIsNone(self.ler()[u"humano"][u"resposta"])

    def test_ticket_que_nao_existe(self):
        ok, recado = humano.responder(u"app-nao-existe", u"aprovado")
        self.assertFalse(ok)
        self.assertIn(u"app-nao-existe", recado)


class PeloBot(Base):
    u"""O bot continua atendendo `<id>: <resposta>`, agora por cima da mesma função."""

    def test_o_bot_grava_pela_funcao_comum(self):
        recado = telegram_bot.responder(u"app-x: pode seguir")
        self.assertIn(u"app-x", recado)
        self.assertEqual(self.ler()[u"humano"][u"resposta"], u"pode seguir")

    def test_dois_pontos_no_meio_da_resposta_nao_corta(self):
        telegram_bot.responder(u"app-x: muda o nome: Ficha da Peça")
        self.assertEqual(self.ler()[u"humano"][u"resposta"], u"muda o nome: Ficha da Peça")

    def test_o_bot_tambem_recusa_resposta_vazia(self):
        recado = telegram_bot.responder(u"app-x:   ")
        self.assertIn(u"resposta", recado)
        self.assertEqual(self.ler()[u"estado"], u"aguardando_humano")


if __name__ == "__main__":
    unittest.main()
