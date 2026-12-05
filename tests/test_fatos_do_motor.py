# -*- coding: utf-8 -*-
u"""Os fatos do motor em que a fase de upsell em app se apoia, escritos como código executável.

Este arquivo não muda comportamento nenhum e não testa código novo. Ele existe porque a primeira
versão do design da fase (09/11/2026) afirmou três coisas erradas sobre o motor, por não tê-las lido
no código:

  "o conferir trava o passo"            não trava: repete uma vez e segue
  "a tabela vai num passo humano"       o telegram.avisar corta em 4000 caracteres
  "os bumps saem do 05-bumps.md"        esse arquivo é a lista de candidatos, não o checkout

O padrão do erro: foram lidos os mecanismos que o fluxo ia INVOCAR e foram assumidos aqueles cujo
comportamento o documento estava AFIRMANDO. Daqui para a frente, toda afirmação que um plano faz
sobre o motor vira teste antes de virar plano. Se alguém mudar o `agente.py` daqui a três meses, o
alicerce desta fase quebra em voz alta em vez de quebrar em silêncio.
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
from painel import dados as D


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = (config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR)
        config.OFERTAS_DIR = tempfile.mkdtemp()
        config.FILA_DIR = tempfile.mkdtemp()
        config.LOGS_DIR = tempfile.mkdtemp()
        self.addCleanup(self._devolver)
        self.pasta = os.path.join(config.OFERTAS_DIR, u"CONSTRUCAO", u"x")
        os.makedirs(self.pasta)
        self.avisos = []
        p = mock.patch.object(agente.telegram, "avisar", lambda txt, *a, **k: self.avisos.append(txt))
        p.start()
        self.addCleanup(p.stop)

    def _devolver(self):
        config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR = self._orig

    def ticket(self, respostas=None, passo=0):
        t = {u"id": u"app-x", u"oferta": u"CONSTRUCAO/x", u"fluxo": u"projetar-upsell",
             u"estado": u"em_andamento", u"passo": passo, u"entrada": {}}
        if respostas is not None:
            t[u"respostas"] = respostas
        with io.open(os.path.join(config.FILA_DIR, t[u"id"] + u".json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(t, ensure_ascii=False))
        return t

    def gravar(self, rel, texto):
        p = os.path.join(self.pasta, rel)
        if not os.path.isdir(os.path.dirname(p)):
            os.makedirs(os.path.dirname(p))
        with io.open(p, "w", encoding="utf-8") as f:
            f.write(texto)

    def gravar_json(self, rel, obj):
        self.gravar(rel, json.dumps(obj, ensure_ascii=False))


class TestAConferenciaReprovada(Base):
    u"""Decisão do operador de 28/09/2026, na docstring do conferencia_reprovada: a conferência dos
    order bumps nunca derruba a construção. Repete uma vez e, na segunda, avisa e segue."""

    def test_na_primeira_reprovacao_o_passo_repete(self):
        t = self.ticket()
        estado, motivo = agente.conferencia_reprovada({u"nome": u"x"}, t, u"faltou link", True)
        self.assertEqual(estado, u"falhou")
        self.assertIn(u"faltou link", motivo)
        self.assertEqual(t[u"conferencia"][u"passo"], t[u"passo"])

    def test_na_segunda_reprovacao_o_fluxo_SEGUE(self):
        t = self.ticket()
        t[u"conferencia"] = {u"passo": t[u"passo"], u"desde": u"agora"}
        estado, nota = agente.conferencia_reprovada({u"nome": u"x"}, t, u"faltou link", True)
        self.assertEqual(estado, u"ok")

    def test_sem_tentativa_sobrando_o_fluxo_SEGUE(self):
        t = self.ticket()
        estado, nota = agente.conferencia_reprovada({u"nome": u"x"}, t, u"faltou link", False)
        self.assertEqual(estado, u"ok")


class TestOContexto(Base):
    def test_expoe_as_respostas_dos_passos_humano(self):
        u"""É assim que um passo depois lê o que o dono respondeu: {respostas[nome-do-passo]}."""
        t = self.ticket(respostas={u"regras-do-dono": u"pagamento único"})
        self.assertEqual(agente.contexto(t)[u"respostas"][u"regras-do-dono"], u"pagamento único")

    def test_o_oferta_dir_aponta_para_a_pasta_da_oferta(self):
        self.assertEqual(agente.contexto(self.ticket())[u"oferta_dir"], self.pasta)


class TestACondicao(Base):
    u"""O condicao_ok lê UM campo booleano de UM json. Não faz conta, não faz OU, não lê lista."""

    def test_le_um_booleano_do_json_na_pasta_da_oferta(self):
        self.gravar_json(u"filtro.json", {u"passou": True})
        c = agente.contexto(self.ticket())
        self.assertTrue(agente.condicao_ok({u"arquivo": u"filtro.json", u"campo": u"passou"}, c))

    def test_campo_falso_da_condicao_falsa(self):
        self.gravar_json(u"filtro.json", {u"passou": False})
        c = agente.contexto(self.ticket())
        self.assertFalse(agente.condicao_ok({u"arquivo": u"filtro.json", u"campo": u"passou"}, c))

    def test_arquivo_que_nao_existe_da_condicao_falsa(self):
        u"""Condição falsa em silêncio: o passo é PULADO, não falha. Por isso o portão de um campo."""
        c = agente.contexto(self.ticket())
        self.assertFalse(agente.condicao_ok({u"arquivo": u"nada.json", u"campo": u"passou"}, c))

    def test_json_de_lista_da_condicao_falsa(self):
        u"""Se o arquivo do portão fosse uma lista, a condição viraria falsa sem avisar ninguém."""
        self.gravar_json(u"candidatos.json", [{u"passou": True}])
        c = agente.contexto(self.ticket())
        self.assertFalse(agente.condicao_ok({u"arquivo": u"candidatos.json", u"campo": u"passou"}, c))


class TestSaidasOk(Base):
    def test_arquivo_vazio_nao_conta_como_saida(self):
        self.gravar(u"Upsell/ficha.md", u"")
        c = agente.contexto(self.ticket())
        ok, falta = agente.saidas_ok({u"saida_esperada": [u"Upsell/ficha.md"]}, c)
        self.assertFalse(ok)
        self.assertIn(u"ficha.md", falta)

    def test_arquivo_com_conteudo_conta(self):
        self.gravar(u"Upsell/ficha.md", u"# ficha\n")
        c = agente.contexto(self.ticket())
        ok, falta = agente.saidas_ok({u"saida_esperada": [u"Upsell/ficha.md"]}, c)
        self.assertTrue(ok, falta)


class TestIdDerivado(Base):
    def test_leva_o_idioma_junto_na_oferta_traduzida(self):
        u"""trad-fr-x é raiz tanto quanto constr-x: a fase de upsell tem que abrir nas duas."""
        self.assertEqual(D.id_derivado(u"app-", u"trad-fr-x"), u"app-fr-x")
        self.assertEqual(D.id_derivado(u"app-", u"constr-x"), u"app-x")

    def test_a_traducao_e_raiz_tanto_quanto_a_construcao(self):
        self.assertTrue(D.eh_raiz(u"trad-fr-x"))
        self.assertTrue(D.eh_raiz(u"constr-x"))
        self.assertFalse(D.eh_raiz(u"compl-x"))


if __name__ == "__main__":
    unittest.main()
