# -*- coding: utf-8 -*-
u"""O sino do painel: o motor notifica a fase que termina ou falha; abrir a página dela fecha a notificação."""
import io
import json
import os
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

import agente
from motor import config, notificacoes as N


def ticket(id_, estado="concluido", **extra):
    t = dict({"id": id_, "estado": estado, "entrada": {"titulo": u"Cortes de Boi", "idioma": "es"}}, **extra)
    io.open(os.path.join(config.FILA_DIR, id_ + ".json"), "w", encoding="utf-8").write(json.dumps(t))
    return t


class Base(unittest.TestCase):
    def setUp(self):
        if os.path.exists(N.ARQ): os.remove(N.ARQ)
        for f in os.listdir(config.FILA_DIR): os.remove(os.path.join(config.FILA_DIR, f))

    def titulos(self):
        return [n["titulo"] for n in N.abertas()]


class TestArquivo(Base):
    def test_fechar_pelo_x_e_pelo_link(self):
        a = N.notificar(u"A", link=u"/construcao/x")
        N.notificar(u"B", link=u"/construcao/y")
        N.fechar([a])
        self.assertEqual(self.titulos(), [u"B"])
        N.fechar_por_link(u"/construcao/y")
        self.assertEqual(N.abertas(), [])

    def test_mesma_chave_nao_repete(self):
        N.notificar(u"A", chave="k"); N.notificar(u"A", chave="k")
        self.assertEqual(len(N.abertas()), 1)

    def test_linha_cortada_nao_quebra(self):
        N.notificar(u"A")
        io.open(N.ARQ, "a", encoding="utf-8").write(u'{"id": "x", "tit')
        self.assertEqual(self.titulos(), [u"A"])


class TestMotor(Base):
    def test_fase_concluida_notifica_com_link_da_pagina(self):
        ticket("constr-x")
        agente.notificar_fim(ticket("bonus-x", origem="constr-x"))
        n = N.abertas()
        self.assertEqual([x["titulo"] for x in n], [u"Bônus prontos"])
        self.assertEqual(n[0]["link"], u"/construcao/bonus-x")
        self.assertIn(u"LATAM", n[0]["texto"])

    def test_oferta_completa_quando_todas_as_fases_terminam(self):
        ticket("trad-es-x"); ticket("compl-es-x", origem="trad-es-x"); ticket("bump-es-x", estado="em_andamento", origem="trad-es-x")
        agente.notificar_fim(ticket("bonus-es-x", origem="trad-es-x"))
        self.assertNotIn(u"Oferta completa", self.titulos())
        agente.notificar_fim(ticket("bump-es-x", origem="trad-es-x"))
        self.assertIn(u"Oferta completa", self.titulos())
        agente.notificar_fim(ticket("bump-es-x", origem="trad-es-x"))      # concluir de novo não duplica
        self.assertEqual(self.titulos().count(u"Oferta completa"), 1)

    def test_garimpo_nao_notifica_ticket_a_ticket(self):
        agente.notificar_fim(ticket("2026-11-01-01-x", lote="2026-11-01"))
        agente.notificar_erro(ticket("2026-11-01-02-y", estado="falhou", lote="2026-11-01"), u"erro")
        self.assertEqual(N.abertas(), [])

    def test_erro_notifica(self):
        agente.notificar_erro(ticket("compl-x", estado="falhou"), u"passo 2 (imagens): faltam 3")
        n = N.abertas()[0]
        self.assertEqual((n["tipo"], n["link"]), ("erro", u"/construcao/compl-x"))


if __name__ == "__main__":
    unittest.main()
