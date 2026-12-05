# -*- coding: utf-8 -*-
u"""Responder a pergunta do agente sem sair do painel.

A tela já contava, listava e mostrava a pergunta (`ESPERA`, `_levantamentos`, `_item_espera`), e
mandava o dono para o celular assim mesmo: o botão da tela de construção era um span morto,
"responda ao bot no Telegram". A ação fecha esse caminho com a mesma função que o bot usa.

O ticket do passo humano é derivado (`app-...`), nunca raiz, então a ação precisa ser atendida
antes do portão `eh_raiz` do `acao_construcao`, que existe para impedir que uma fase nova seja
pedida de dentro de um derivado. Responder não é pedir fase nenhuma.
"""
import io
import json
import os
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

try:
    from unittest import mock
except ImportError:                                            # pragma: no cover
    import mock

from motor import config
from painel import dados as D, servidor

ESPERANDO = {u"id": u"app-x", u"fluxo": u"projetar-upsell", u"estado": u"aguardando_humano",
             u"passo": 11, u"origem": u"constr-x", u"oferta": u"CONSTRUCAO/x",
             u"entrada": {u"titulo": u"Oferta X"},
             u"humano": {u"passo": 11, u"pergunta": u"Aprovado?", u"resposta": None,
                         u"desde": u"2026-11-10 20:00:00"}}


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = (config.FILA_DIR, config.LOGS_DIR)
        config.FILA_DIR = tempfile.mkdtemp()
        config.LOGS_DIR = tempfile.mkdtemp()
        self.addCleanup(self._devolver)
        self.avisos = []
        p = mock.patch.object(servidor.telegram, "avisar", lambda txt, *a, **k: self.avisos.append(txt))
        p.start()
        self.addCleanup(p.stop)
        self.gravar(ESPERANDO)

    def _devolver(self):
        config.FILA_DIR, config.LOGS_DIR = self._orig

    def gravar(self, t):
        with io.open(os.path.join(config.FILA_DIR, t[u"id"] + u".json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(t, ensure_ascii=False, indent=1))

    def ler(self, id_=u"app-x"):
        return D.ticket(id_)

    def responder(self, texto, id_=u"app-x"):
        form = {u"id": [id_], u"acao": [u"responder"], u"resposta": [texto]}
        return servidor.acao(form), form


class AcaoResponder(Base):
    def test_a_resposta_do_painel_devolve_o_ticket_para_a_fila(self):
        erro, form = self.responder(u"aprovado")
        self.assertIsNone(erro)
        t = self.ler()
        self.assertEqual(t[u"estado"], u"em_andamento")
        self.assertEqual(t[u"humano"][u"resposta"], u"aprovado")
        self.assertTrue(form.get(u"_aviso"))

    def test_a_resposta_longa_cabe(self):
        u"""O teto de 4000 caracteres é do telegram.avisar, não do ticket: aqui não existe."""
        longa = u"muda o nome. " * 500
        self.responder(longa)
        self.assertEqual(self.ler()[u"humano"][u"resposta"], longa.strip())

    def test_o_chat_fica_sabendo_que_a_resposta_veio_pelo_painel(self):
        self.responder(u"aprovado")
        self.assertEqual(len(self.avisos), 1)
        self.assertIn(u"app-x", self.avisos[0])
        self.assertIn(u"painel", self.avisos[0])

    def test_resposta_vazia_e_recusada_sem_mexer_no_ticket(self):
        erro, _ = self.responder(u"   ")
        self.assertTrue(erro)
        self.assertEqual(self.ler()[u"estado"], u"aguardando_humano")
        self.assertEqual(self.avisos, [])

    def test_ticket_que_nao_espera_e_recusado(self):
        self.gravar(dict(ESPERANDO, estado=u"em_andamento"))
        erro, _ = self.responder(u"aprovado")
        self.assertIn(u"em_andamento", erro)
        self.assertIsNone(self.ler()[u"humano"][u"resposta"])


class VoltaParaOTicket(Base):
    u"""Depois do POST o dono volta para a página onde ele leu a pergunta, não para /concepcao/."""

    def test_responder_esta_na_lista_que_volta_para_a_construcao(self):
        self.assertIn(u"responder", servidor.VOLTA_PARA_A_CONSTRUCAO)

    def test_a_lista_do_destino_nao_promete_acao_que_nao_existe(self):
        for ac in servidor.VOLTA_PARA_A_CONSTRUCAO:
            self.assertIn(ac, servidor.ACOES_DA_CONSTRUCAO, ac)


if __name__ == "__main__":
    unittest.main()
