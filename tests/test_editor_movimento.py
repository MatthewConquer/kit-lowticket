# -*- coding: utf-8 -*-
u"""O keyframe de sobreposicao na tela: os pontos no tempo de uma camada que anda.

As camadas `caixinha`, `chip` e `pip` aceitam `movimento`, uma lista de pontos no tempo absoluto do
video com qualquer subconjunto de `x`, `y` e `escala`. A validacao e do motor
(`compor.pontos_do_movimento` e `compor.validar_movimentos`), e e ele que recusa ponto fora da
janela da camada com a frase que nomeia camada, ponto e janela. O que esta suite guarda e a tela:

  - as camadas que andam aparecem para o operador, com a janela de cada uma;
  - um ponto fora da janela e RECUSADO ANTES de gravar, com a frase do motor;
  - o que foi desenhado fica no disco de um jeito que o render consiga ler.

Nenhum teste daqui toca /home/agentes/ofertas.
"""
from __future__ import unicode_literals
import json
import os
import unittest

from construcao import criativos as C
from painel import editor_movimento as MV
from painel import servidor
from tests.test_editor_salvar import Base, _gravar

CAMADAS = [{u"tipo": u"caixinha", u"de": 0.0, u"ate": 4.0, u"arquivo": u"cx.png"},
           {u"tipo": u"fundo", u"de": 0.0, u"ate": 6.0},
           {u"tipo": u"chip", u"de": 2.0, u"ate": 5.0}]


class BaseMov(Base):
    def setUp(self):
        Base.setUp(self)
        _gravar(os.path.join(self.cd, u"_composicao.json"),
                {u"camadas": CAMADAS, u"hook_fim": 3.0, u"total": 6.0})

    def acao(self, **kw):
        f = {u"id": [self.id], u"acao": [u"edicao_movimentos"], u"pasta": [u"01-um"], u"_json": [u"1"]}
        f.update({k: [v] for k, v in kw.items()})
        return servidor.acao(f), f


class TestAsCamadasQueAndam(BaseMov):
    def test_so_as_camadas_que_andam_aparecem(self):
        u"""fundo, dividida, moldura e noticia sao tela inteira ou tem geometria propria: oferecer
        keyframe nelas seria um controle que nao faz nada."""
        cs = MV.camadas(self.cd)
        self.assertEqual([c[u"tipo"] for c in cs], [u"caixinha", u"chip"])
        self.assertEqual([c[u"indice"] for c in cs], [0, 2])
        self.assertEqual((cs[1][u"de"], cs[1][u"ate"]), (2.0, 5.0))

    def test_criativo_sem_composicao_diz_por_que_a_lista_esta_vazia(self):
        os.remove(os.path.join(self.cd, u"_composicao.json"))
        self.assertEqual(MV.camadas(self.cd), [])
        self.assertTrue(MV.porque_sem_camadas(self.cd))

    def test_a_camada_abre_com_o_movimento_que_ja_foi_desenhado(self):
        self.assertIsNone(self.acao(movimentos=json.dumps(
            {u"0": [{u"t": 0.0, u"x": 0.2}, {u"t": 4.0, u"x": 0.8}]}))[0])
        cs = MV.camadas(self.cd)
        self.assertEqual(len(cs[0][u"movimento"]), 2)
        self.assertEqual(cs[0][u"movimento"][1][u"x"], 0.8)
        self.assertEqual(cs[1][u"movimento"], [])


class TestAJanelaDaCamada(BaseMov):
    def test_ponto_fora_da_janela_e_recusado_antes_de_salvar(self):
        u"""A caixinha vai de 0 a 4 s: um ponto em 5 s nao e encaixado, e recusado. Encaixar mudaria
        o tempo que o operador desenhou sem avisar."""
        erro, _ = self.acao(movimentos=json.dumps({u"0": [{u"t": 5.0, u"x": 0.5}]}))
        self.assertTrue(erro)
        self.assertIn(u"caixinha", erro)
        self.assertIn(u"janela", erro)
        self.assertFalse(os.path.exists(os.path.join(self.cd, MV.ARQUIVO)))

    def test_a_frase_da_recusa_e_a_do_motor(self):
        movs = {u"0": [{u"t": 5.0, u"x": 0.5}]}
        esperada = MV.validar(self.cd, movs)
        erro, _ = self.acao(movimentos=json.dumps(movs))
        self.assertEqual(erro, esperada)

    def test_posicao_em_pixels_e_recusada(self):
        u"""x e y sao fracao da tela: 540 aqui e quase certamente pixel, e a camada sumiria calada."""
        erro, _ = self.acao(movimentos=json.dumps({u"0": [{u"t": 1.0, u"x": 540}]}))
        self.assertTrue(erro)
        self.assertIn(u"fracao" if u"fracao" in erro else u"fração", erro)

    def test_campo_desconhecido_e_recusado(self):
        erro, _ = self.acao(movimentos=json.dumps({u"0": [{u"t": 1.0, u"tamanho": 2}]}))
        self.assertTrue(erro)

    def test_ponto_dentro_da_janela_passa(self):
        self.assertIsNone(MV.validar(self.cd, {u"0": [{u"t": 0.0, u"x": 0.2, u"escala": 1.0},
                                                      {u"t": 4.0, u"x": 0.8, u"escala": 1.6}]}))

    def test_camada_que_nao_anda_e_recusada(self):
        erro, _ = self.acao(movimentos=json.dumps({u"1": [{u"t": 1.0, u"x": 0.5}]}))
        self.assertTrue(erro)
        self.assertIn(u"fundo", erro)


class TestOQueFicaNoDisco(BaseMov):
    def test_o_arquivo_guarda_o_movimento_por_camada(self):
        self.assertIsNone(self.acao(movimentos=json.dumps(
            {u"0": [{u"t": 0.0, u"x": 0.2}, {u"t": 4.0, u"x": 0.8}],
             u"2": [{u"t": 2.0, u"escala": 1.0}, {u"t": 5.0, u"escala": 1.5}]}))[0])
        d = C._json(os.path.join(self.cd, MV.ARQUIVO))
        self.assertEqual(sorted(d[u"movimentos"]), [u"0", u"2"])
        self.assertEqual(d[u"movimentos"][u"2"][1][u"escala"], 1.5)

    def test_a_composicao_com_o_movimento_passa_pelo_motor(self):
        u"""E a prova de que o que gravamos serve: a composicao montada com os movimentos do disco
        passa pelo `validar_movimentos`, que e o que o render chama antes de qualquer encode."""
        self.assertIsNone(self.acao(movimentos=json.dumps(
            {u"0": [{u"t": 0.0, u"x": 0.2}, {u"t": 4.0, u"x": 0.8}]}))[0])
        mod = MV.motor()
        if mod is None:
            self.skipTest(u"o compor.py da skill nao esta instalado")
        comp = MV.composicao(self.cd)
        self.assertEqual(comp[u"camadas"][0][u"movimento"][1][u"x"], 0.8)
        mod.validar_movimentos(comp)
        pontos = mod.pontos_do_movimento(comp[u"camadas"][0])
        self.assertEqual(pontos[u"x"], [(0.0, 0.2), (4.0, 0.8)])

    def test_apagar_o_movimento_de_uma_camada_tira_a_chave(self):
        self.assertIsNone(self.acao(movimentos=json.dumps({u"0": [{u"t": 0.0, u"x": 0.2},
                                                                  {u"t": 4.0, u"x": 0.8}]}))[0])
        self.assertIsNone(self.acao(movimentos=json.dumps({u"0": []}))[0])
        self.assertEqual(C._json(os.path.join(self.cd, MV.ARQUIVO))[u"movimentos"], {})
        self.assertEqual(MV.camadas(self.cd)[0][u"movimento"], [])

    def test_a_tela_mostra_as_camadas_que_andam(self):
        from painel import tela_editor
        html = tela_editor.tela(pasta=self.cd, ticket=self.id, criativo=u"Criativos/01-um")
        self.assertIn(u"</html>", html)
        self.assertIn(u'"camadas"', html)
        self.assertIn(u"caixinha", html)


if __name__ == "__main__":
    unittest.main()
