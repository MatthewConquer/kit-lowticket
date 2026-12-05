# -*- coding: utf-8 -*-
u"""Encurtar o criativo pela tela: o corte por palavra, a previa do que sai e a ponta solta da copy.

E a capacidade mais delicada das sete, e a razao e uma frase: encurtar o criativo e REMOVER FALA. O
motor (construcao/corte_narracao.py) ja recusa cortar no meio de uma palavra e ja devolve o texto
removido e o aviso sobre a copy.txt; o que faltava era a tela deixar isso obvio ANTES de confirmar.
Entao o que este arquivo guarda nao e a mecanica do corte, que tem suite propria
(tests/test_corte_narracao.py), e sim o que o operador ve:

  - a previa mostra AS PALAVRAS QUE VAO SAIR, com o texto, antes de qualquer escrita;
  - depois do corte, o aviso sobre a copy.txt aparece, e com ele a chance de editar a frase;
  - um intervalo que cai no meio de uma palavra e recusado na previa, sem tocar em arquivo nenhum.

A copy.txt nao e ajustada sozinha: tirar os tokens no meio da frase deixaria espanhol quebrado. A
tela mostra o texto removido e oferece a copy para o operador editar.

O criativo sintetico vem da fixture do tests/test_editor_salvar.py e ganha aqui um
narracao_limpa.wav de verdade (modulo `wave`), porque o corte le a duracao pelo ffprobe e remonta o
audio pelo ffmpeg. Nenhum teste toca /home/agentes/ofertas.
"""
from __future__ import unicode_literals
import array
import io
import json
import math
import os
import unittest
import wave

from motor import config
from construcao import criativos as C
from construcao import edicao as E
from painel import editor_corte as CT
from painel import servidor
from tests.test_editor_salvar import Base, PALAVRAS, PASSO, NARRACAO

TAXA = 44100


def _wav(caminho, segundos):
    u"""Uma senoide de 220 Hz: o corte precisa de audio de verdade (ffprobe le a duracao, o ffmpeg
    remonta), e silencio nao provaria que a juncao ficou no lugar."""
    n = int(round(segundos * TAXA))
    a = array.array("h", (int(8000 * math.sin(2 * math.pi * 220 * i / TAXA)) for i in range(n)))
    with wave.open(caminho, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(TAXA)
        w.writeframes(a.tobytes())


class BaseCorte(Base):
    def setUp(self):
        Base.setUp(self)
        _wav(os.path.join(self.cd, u"narracao_limpa.wav"), NARRACAO)

    def previa(self, **kw):
        return CT.previa(self.cd, [kw])

    def acao(self, ac, **kw):
        f = {u"id": [self.id], u"acao": [ac], u"pasta": [u"01-um"], u"_json": [u"1"]}
        f.update({k: [v] for k, v in kw.items()})
        return servidor.acao(f), f


class TestPreviaMostraAsPalavras(BaseCorte):
    def test_a_previa_diz_quais_palavras_saem_com_o_texto(self):
        p = self.previa(de_palavra=4, ate_palavra=6)
        self.assertIsNone(p[u"erro"])
        self.assertEqual([w[u"i"] for w in p[u"palavras"]], [4, 5, 6])
        self.assertEqual([w[u"texto"] for w in p[u"palavras"]], PALAVRAS[3:6])
        self.assertEqual(p[u"texto"], u" ".join(PALAVRAS[3:6]))

    def test_a_previa_diz_quanto_o_criativo_encurta(self):
        p = self.previa(de_palavra=4, ate_palavra=6)
        self.assertAlmostEqual(p[u"removido_s"], 3 * PASSO, places=2)
        self.assertEqual(p[u"palavras_antes"], len(PALAVRAS))
        self.assertEqual(p[u"palavras_depois"], len(PALAVRAS) - 3)

    def test_a_previa_aceita_segundos_e_converte_para_palavra_inteira(self):
        u"""O operador marca na linha do tempo, que esta em segundos; a unidade do eixo e a palavra."""
        p = CT.previa(self.cd, [{u"de": 1.5, u"ate": 3.0}])
        self.assertIsNone(p[u"erro"])
        self.assertEqual([w[u"i"] for w in p[u"palavras"]], [4, 5, 6])

    def test_a_previa_nao_escreve_nada(self):
        antes = self.arquivos()
        self.previa(de_palavra=4, ate_palavra=6)
        self.assertEqual(self.arquivos(), antes)

    def test_cortar_no_meio_de_uma_palavra_e_recusado_na_previa(self):
        p = CT.previa(self.cd, [{u"de": 1.75, u"ate": 3.0}])
        self.assertTrue(p[u"erro"])
        self.assertIn(u"meio da palavra", p[u"erro"])
        self.assertEqual(p[u"palavras"], [])

    def test_a_previa_diz_quais_blocos_perdem_imagem(self):
        u"""Tirar palavras encurta o bloco de video que as cobria: o operador tem de ver qual."""
        p = self.previa(de_palavra=1, ate_palavra=3)
        self.assertEqual(p[u"blocos"], [u"c01"])


class TestOCorteDeVerdade(BaseCorte):
    def test_a_acao_corta_e_devolve_o_texto_removido_e_o_aviso(self):
        erro, f = self.acao(u"edicao_cortar", intervalos=json.dumps([{u"de_palavra": 4, u"ate_palavra": 6}]))
        self.assertIsNone(erro)
        d = json.loads(f[u"_dados"][0])
        self.assertEqual(d[u"texto_removido"], u" ".join(PALAVRAS[3:6]))
        self.assertIn(u"copy.txt", d[u"aviso"])
        tr = C._json(os.path.join(self.cd, u"transcricao.json"))
        self.assertEqual(len([w for s in tr[u"segments"] for w in s[u"words"]]), len(PALAVRAS) - 3)

    def test_o_aviso_sobre_a_copy_aparece_depois_do_corte(self):
        u"""A copy.txt continua com as palavras removidas, e o alinhamento as devolve comprimidas na
        juncao: 12 palavras de copy contra 9 transcritas. O aviso nao pode ficar escondido."""
        erro, f = self.acao(u"edicao_cortar", intervalos=json.dumps([{u"de_palavra": 4, u"ate_palavra": 6}]))
        self.assertIsNone(erro)
        d = json.loads(f[u"_dados"][0])
        self.assertTrue(d[u"copy_precisa_ajuste"])
        self.assertIn(u" ".join(PALAVRAS[3:6]), d[u"aviso"])
        # e a copy continua como estava: tirar os tokens sozinho deixaria a frase quebrada
        self.assertIn(PALAVRAS[4], CT.copy_atual(self.cd))

    def test_o_corte_enfileira_um_render(self):
        self.assertIsNone(self.acao(u"edicao_cortar", intervalos=json.dumps([{u"de_palavra": 4, u"ate_palavra": 6}]))[0])
        novos = self.tickets_novos()
        self.assertEqual(len(novos), 1)
        t = C._json(os.path.join(config.FILA_DIR, novos[0]))
        self.assertEqual(t[u"fluxo"], u"revisar-criativo")

    def test_um_corte_recusado_nao_escreve_nada(self):
        antes = self.arquivos()
        erro, f = self.acao(u"edicao_cortar", intervalos=json.dumps([{u"de": 1.75, u"ate": 3.0}]))
        self.assertTrue(erro)
        self.assertIn(u"meio da palavra", erro)
        self.assertEqual(self.arquivos(), antes)
        self.assertEqual(self.tickets_novos(), [])

    def test_a_timeline_sai_do_lugar_para_o_render_recalcular(self):
        self.assertIsNone(self.acao(u"edicao_cortar", intervalos=json.dumps([{u"de_palavra": 4, u"ate_palavra": 6}]))[0])
        self.assertNotIn(u"timeline.json", self.arquivos())
        self.assertIn(u"timeline-v1.json", self.arquivos())


class TestEditarACopy(BaseCorte):
    def test_a_tela_entrega_a_copy_para_o_operador_editar(self):
        self.assertIn(PALAVRAS[0], CT.copy_atual(self.cd))

    def test_gravar_a_copy_guarda_a_anterior(self):
        nova = u" ".join(PALAVRAS[:3] + PALAVRAS[6:])
        erro, f = self.acao(u"edicao_copy", copy=nova)
        self.assertIsNone(erro)
        self.assertEqual(CT.copy_atual(self.cd).strip(), nova)
        guardadas = [a for a in self.arquivos() if a.startswith(u"copy-v")]
        self.assertEqual(len(guardadas), 1, self.arquivos())
        self.assertIn(PALAVRAS[4], C._ler(os.path.join(self.cd, guardadas[0])))

    def test_cortar_e_ajustar_a_copy_deixa_um_render_so(self):
        u"""Os dois enfileiram, e os dois usam o mesmo K (nem o corte nem a copy criam revisao de
        edicao): o segundo escreve por cima do primeiro e sobra o render que ja viu a copy
        ajustada, em vez de dois do mesmo criativo."""
        self.assertIsNone(self.acao(u"edicao_cortar", intervalos=json.dumps([{u"de_palavra": 4, u"ate_palavra": 6}]))[0])
        self.assertEqual(len(self.tickets_novos()), 1)
        erro, f = self.acao(u"edicao_copy", copy=u" ".join(PALAVRAS[:3] + PALAVRAS[6:]))
        self.assertIsNone(erro)
        self.assertEqual(len(self.tickets_novos()), 1, self.tickets_novos())
        self.assertIn(u"r1", f[u"_ticket"][0])

    def test_copy_vazia_e_recusada(self):
        erro, _ = self.acao(u"edicao_copy", copy=u"   ")
        self.assertTrue(erro)
        self.assertIn(PALAVRAS[0], CT.copy_atual(self.cd))


class TestATelaMostraOModoDeCorte(BaseCorte):
    def test_a_tela_traz_o_modo_de_selecao_e_a_confirmacao(self):
        from painel import tela_editor
        html = tela_editor.tela(pasta=self.cd, ticket=self.id, criativo=u"Criativos/01-um")
        self.assertIn(u"</html>", html)
        self.assertIn(u"edCorte", html)
        self.assertIn(u"edCorteVer", html)
        self.assertIn(u"edCorteOk", html)
        # as palavras do eixo vao para o navegador: e com elas que a previa mostra o que sai
        self.assertIn(u'"palavras"', html)


if __name__ == "__main__":
    unittest.main()
