# -*- coding: utf-8 -*-
u"""A chave `conferir_trava`: o passo em que a segunda reprovação derruba o ticket.

Hoje a segunda reprovação de uma conferência avisa no Telegram e segue, com o passo marcado `ok`. É
decisão do operador de 28/09/2026, escrita na docstring do `conferencia_reprovada`: "a conferência
dos order bumps nunca derruba a construção; o que ela aponta vai para ele decidir no painel". Essa
decisão não muda, e a primeira classe deste arquivo existe para provar isso a cada rodada da suíte.

O que muda é que agora um passo pode pedir o contrário. O passo da referência técnica da fase de
upsell em app não pode seguir com conteúdo sem fonte: o motor de um app que emite documento com
valor profissional é o lugar onde frase inventada custa mais caro, e é um erro que já aconteceu nos
dois produtos de origem do pacote.

Como trava: devolvendo "sem_repetir", que o laço do `executar` já trata derrubando o ticket
(`if fora or estado == "sem_repetir" or ...: t["estado"] = "falhou"`). Nenhum caminho novo no laço.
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

import agente
from motor import config

TRAVA = {u"nome": u"referencia-tecnica", u"conferir_trava": True}
SOLTO = {u"nome": u"bumps"}


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = (config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR)
        config.OFERTAS_DIR = tempfile.mkdtemp()
        config.FILA_DIR = tempfile.mkdtemp()
        config.LOGS_DIR = tempfile.mkdtemp()
        self.addCleanup(self._devolver)
        self.avisos = []
        p = mock.patch.object(agente.telegram, "avisar", lambda txt, *a, **k: self.avisos.append(txt))
        p.start()
        self.addCleanup(p.stop)

    def _devolver(self):
        config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR = self._orig

    def ticket(self, segunda=False):
        t = {u"id": u"app-x", u"oferta": u"CONSTRUCAO/x", u"fluxo": u"projetar-upsell",
             u"estado": u"em_andamento", u"passo": 6, u"entrada": {}}
        if segunda:
            t[u"conferencia"] = {u"passo": t[u"passo"], u"desde": u"agora"}
        with io.open(os.path.join(config.FILA_DIR, t[u"id"] + u".json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(t, ensure_ascii=False))
        return t


class TestSemAChaveNadaMuda(Base):
    u"""A decisão do operador de 28/09/2026 continua valendo para todos os fluxos de hoje."""

    def test_a_segunda_reprovacao_segue(self):
        estado, nota = agente.conferencia_reprovada(SOLTO, self.ticket(segunda=True), u"faltou fonte", True)
        self.assertEqual(estado, u"ok")

    def test_sem_tentativa_sobrando_segue(self):
        estado, nota = agente.conferencia_reprovada(SOLTO, self.ticket(), u"faltou fonte", False)
        self.assertEqual(estado, u"ok")

    def test_a_primeira_reprovacao_repete_como_sempre(self):
        estado, motivo = agente.conferencia_reprovada(SOLTO, self.ticket(), u"faltou fonte", True)
        self.assertEqual(estado, u"falhou")


class TestComAChave(Base):
    def test_a_segunda_reprovacao_derruba_o_ticket(self):
        estado, nota = agente.conferencia_reprovada(TRAVA, self.ticket(segunda=True), u"faltou fonte", True)
        self.assertEqual(estado, u"sem_repetir")
        self.assertIn(u"faltou fonte", nota)

    def test_a_primeira_reprovacao_ainda_repete(self):
        u"""A chave não tira a tentativa de conserto: ela tira o perdão da segunda."""
        estado, motivo = agente.conferencia_reprovada(TRAVA, self.ticket(), u"faltou fonte", True)
        self.assertEqual(estado, u"falhou")
        self.assertIn(u"faltou fonte", motivo)

    def test_sem_tentativa_sobrando_derruba_em_vez_de_seguir(self):
        u"""Contrato da função, não configuração de passo: a revisão de 09/11/2026 mostrou que
        `tentativas: 1` AINDA dá duas tentativas, porque `pode_repetir` é `0 < 1` na primeira volta.
        Só `tentativas: 0` chegaria aqui com pode_repetir falso, e nenhum passo usa isso. O que o
        teste fixa é que, se chegar, a chave derruba em vez de seguir."""
        estado, nota = agente.conferencia_reprovada(TRAVA, self.ticket(), u"faltou fonte", False)
        self.assertEqual(estado, u"sem_repetir")

    def test_a_trava_limpa_a_marca_para_a_retomada_ter_conserto(self):
        u"""A marca t["conferencia"] fica gravada quando o passo repete. Se ela sobrevivesse à
        trava, a retomada à mão cairia direto no "sem_repetir" na PRIMEIRA reprovação: o dono
        consertaria a linha 4, retomaria, e o ticket morreria na linha 7 sem a tentativa de conserto
        que a docstring promete. Cada retomada custa um claude -p de até 3 h."""
        t = self.ticket(segunda=True)
        agente.conferencia_reprovada(TRAVA, t, u"faltou fonte", True)
        self.assertNotIn(u"conferencia", t)

    def test_sem_a_chave_a_marca_continua_onde_estava(self):
        u"""O caminho de hoje não muda: lá o passo segue como ok, e a marca some pelo caminho normal."""
        t = self.ticket(segunda=True)
        agente.conferencia_reprovada(SOLTO, t, u"faltou fonte", True)
        self.assertIn(u"conferencia", t)

    def test_o_aviso_do_telegram_diz_que_o_ticket_parou(self):
        u"""O aviso de hoje diz "o fluxo segue". Com a chave ele tem que dizer o contrário, senão o
        dono lê que está tudo bem com o ticket caído."""
        agente.conferencia_reprovada(TRAVA, self.ticket(segunda=True), u"faltou fonte", True)
        self.assertTrue(any(u"parou" in a for a in self.avisos), self.avisos)
        self.assertFalse(any(u"o fluxo segue" in a for a in self.avisos), self.avisos)

    def test_o_aviso_leva_o_motivo_da_reprovacao(self):
        agente.conferencia_reprovada(TRAVA, self.ticket(segunda=True), u"a linha 4 está sem fonte", True)
        self.assertTrue(any(u"a linha 4 está sem fonte" in a for a in self.avisos), self.avisos)


if __name__ == "__main__":
    unittest.main()
