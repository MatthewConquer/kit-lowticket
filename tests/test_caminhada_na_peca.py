# -*- coding: utf-8 -*-
u"""Quando a copy caminha pelas partes de UMA peça, a câmera fica nela.

O operador assistiu o criativo e disse: na frase "abre la ficha", e nas que seguem percorrendo as
partes dela, era para continuar mostrando a MESMA ficha, com a caneta apontando cada ponto destacado.
O que saiu foi, nos 26 segundos dessa passagem, um corte a cada 3 ou 4 segundos entre três fichas
diferentes e dois vídeos de campo.

A regra que eu tinha escrito antes mandava casar cada FRASE com a peça que ela cita. Ela consertou o
caso em que a tela contradizia a narração, e criou este: frases vizinhas que falam da mesma ficha
ganharam cada uma a sua, como se fossem assuntos diferentes.

Nenhuma conta sabe que duas frases falam da mesma ficha, então esta regra vive no prompt. O que o
código checa é o efeito mecânico dela (os pedaços do take em ordem, sem sobreposição), e isso está em
test_repetir_take.
"""
import io
import json
import os
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def prompt_timeline():
    with io.open(os.path.join(RAIZ, u"fluxos", u"produzir-criativos.json"), encoding="utf-8") as f:
        fl = json.load(f)
    for p in fl[u"passos"]:
        if p[u"nome"] == u"timeline":
            return p[u"prompt"].lower()
    raise AssertionError(u"o fluxo não tem o passo timeline")


class TestRegraDaCaminhada(unittest.TestCase):
    def test_a_regra_de_ficar_na_peca_esta_escrita(self):
        t = prompt_timeline()
        self.assertIn(u"caminha", t)
        self.assertIn(u"mesma peça", t)

    def test_o_exemplo_concreto_esta_no_prompt(self):
        u"""A regra abstrata de identidade não bastou; o caso que falhou é mais difícil de ignorar."""
        t = prompt_timeline()
        self.assertIn(u"abre la ficha", t)

    def test_manda_deixar_o_take_correr(self):
        u"""O take da demonstração já tem o apontamento: o que ele precisa é de tempo, não de corte."""
        t = prompt_timeline()
        self.assertIn(u"correr", t)

    def test_proibe_cortar_para_cena_de_campo_no_meio_da_caminhada(self):
        u"""A palavra "campo" ja aparecia no prompt por outro motivo: este teste passava antes da regra
        existir, e teste que passa sem a feature nao e teste. Procura a proibicao, nao a palavra."""
        self.assertIn(u"não corte para cena de campo", prompt_timeline())

    def test_a_regra_da_ordem_cronologica_esta_escrita(self):
        u"""O código recusa, mas o agente tem de saber antes de montar, e não descobrir na recusa."""
        t = prompt_timeline()
        self.assertIn(u"ordem", t)
        self.assertIn(u"para trás", t)


class TestAsDuasRegrasConvivem(unittest.TestCase):
    def test_a_regra_de_identidade_continua(self):
        u"""Ficar na peça não desfaz o conserto anterior: a peça em que se fica é a peça certa."""
        t = prompt_timeline()
        self.assertIn(u"manifold", t)
        self.assertIn(u"contradiz", t)

    def test_a_regra_de_declarar_falta_continua(self):
        self.assertIn(u"falta", prompt_timeline())


if __name__ == "__main__":
    unittest.main()
