# -*- coding: utf-8 -*-
u"""A pergunta do agente na tela: inteira, e com onde responder.

Três lugares mostravam a pergunta e nenhum deixava responder. O da tela da construção era um span
morto ("responda ao bot no Telegram"); o item da lista de espera repetia o mesmo recado e nem era
link; o destaque do topo mandava para `/?tipo=perguntas`, que é a lista, que mandava para o
celular. Os três passam a levar ao mesmo lugar: a página do ticket, com o campo.

E a pergunta vai inteira. Cortada em 220 caracteres, a da primeira fase de produção parava em
"Leia a frase do sistema, o fluxo em toques, o exemplo do resultado preen", sem a palavra
"Aprovado?" que é o que se está pedindo ao dono.
"""
import io
import json
import os
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

from motor import config
from painel import dados as D, telas

PERGUNTA = (u"A concepcao do upsell em app esta pronta em Upsell/CONCEPCAO.md. "
            u"Leia a frase do sistema, o fluxo em toques, o exemplo do resultado preenchido, os "
            u"complementos escolhidos e os descartados, e os riscos que precisam de confirmacao de "
            u"um profissional ou de um advogado. Aprovado? Responda aprovado ou diga o que mudar.")

ESPERANDO = {u"id": u"app-x", u"fluxo": u"projetar-upsell", u"estado": u"aguardando_humano",
             u"passo": 11, u"origem": u"constr-x", u"oferta": u"CONSTRUCAO/x",
             u"entrada": {u"titulo": u"Oferta X"},
             u"humano": {u"passo": 11, u"pergunta": PERGUNTA, u"resposta": None,
                         u"desde": u"2026-11-10 20:00:00"}}


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = (config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR, D.DADOS)
        config.OFERTAS_DIR = tempfile.mkdtemp()
        config.FILA_DIR = tempfile.mkdtemp()
        config.LOGS_DIR = tempfile.mkdtemp()
        D.DADOS = tempfile.mkdtemp()
        self.addCleanup(self._devolver)
        os.makedirs(os.path.join(config.OFERTAS_DIR, u"CONSTRUCAO", u"x"))
        with io.open(os.path.join(config.FILA_DIR, u"app-x.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(ESPERANDO, ensure_ascii=False, indent=1))

    def _devolver(self):
        config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR, D.DADOS = self._orig


class TelaDaConstrucao(Base):
    def test_tem_campo_de_resposta_no_lugar_do_span_morto(self):
        html = telas.construcao(u"app-x")
        self.assertIn(u'name="resposta"', html)
        self.assertIn(u'value="responder"', html)
        self.assertNotIn(u"responda ao bot no Telegram", html)

    def test_a_pergunta_aparece_inteira(self):
        html = telas.construcao(u"app-x")
        self.assertIn(u"Aprovado?", html)
        self.assertIn(PERGUNTA[-40:], html)


class ListaDeEspera(Base):
    def test_o_item_leva_para_a_pagina_do_ticket(self):
        item = telas._item_espera(u"perguntas", D.ticket(u"app-x"))
        self.assertIn(u'href="/construcao/app-x"', item)
        self.assertNotIn(u"Telegram", item)

    def test_o_destaque_leva_para_a_pagina_do_ticket(self):
        html = telas._destaque(telas.inventario_de_espera())
        self.assertIn(u"/construcao/app-x", html)
        self.assertNotIn(u"/?tipo=perguntas", html)


if __name__ == "__main__":
    unittest.main()
