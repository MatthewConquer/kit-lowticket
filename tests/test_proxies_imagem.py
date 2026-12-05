# -*- coding: utf-8 -*-
u"""O proxy tem de envelhecer quando o enquadramento, a velocidade ou a cor do bloco mudam.

Medido em 18/11/2026, logo depois de os tres campos de imagem entrarem: o
`proxies.assinatura_do_clipe` chamava `edicao.assinatura` com QUATRO argumentos, sem a imagem.
Resultado: mudar o enquadramento de um bloco (por exemplo tirar a tarja preta de um take
horizontal) deixava a assinatura identica, o editor dizia que o proxy continuava valendo, e a
previa mostrava com confianca o quadro velho, com a tarja, enquanto o render ja entregava o novo.

O render estava certo o tempo todo; quem mentia era a previa, que e justamente onde o operador
decide se gostou do enquadramento.
"""
from __future__ import unicode_literals
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from construcao import edicao as E
from construcao import proxies as P


def seg(**extra):
    d = {"path": "IMG_3942.MOV", "start": 10.5, "duration": 5.92, "hdr": False}
    d.update(extra)
    return d


class TestAImagemEntraNaAssinaturaDoProxy(unittest.TestCase):
    def setUp(self):
        self.inv = {"IMG_3942.MOV": {"hdr": False, "duracao": 28.0}}
        self.base = P.assinatura_do_clipe(seg(), self.inv)

    def test_o_enquadramento_muda_a_assinatura(self):
        u"""O caso real: take 1920x1080 num programa vertical, que hoje entra com tarja."""
        outro = P.assinatura_do_clipe(
            seg(enquadramento={"modo": "encher", "foco": [0.5, 0.5], "ampliacao": 1.0}), self.inv)
        self.assertNotEqual(self.base, outro)

    def test_a_velocidade_muda_a_assinatura(self):
        self.assertNotEqual(self.base, P.assinatura_do_clipe(seg(velocidade=0.5), self.inv))

    def test_a_cor_muda_a_assinatura(self):
        outro = P.assinatura_do_clipe(seg(cor={"saturacao": 1.4}), self.inv)
        self.assertNotEqual(self.base, outro)

    def test_sem_imagem_nenhuma_a_assinatura_nao_muda(self):
        u"""Neutro tem de ser indistinguivel de ausente: abrir o painel e nao mexer em nada nao
        pode envelhecer 47 proxies e obrigar a regerar a pasta inteira."""
        self.assertEqual(self.base, P.assinatura_do_clipe(seg(), self.inv))

    def test_e_a_mesma_que_o_documento_grava_no_clipe(self):
        u"""Se as duas divergirem, o editor e o render discordam sobre o que mudou, e essa
        discordancia e silenciosa: ninguem levanta erro, a previa so passa a mentir."""
        s = seg(enquadramento={"modo": "encher", "foco": [0.3, 0.7], "ampliacao": 1.2})
        esperada = E.assinatura(s["path"], round(s["start"], 2), round(s["duration"], 2),
                                False, E.imagem_do_segmento(s))
        self.assertEqual(P.assinatura_do_clipe(s, self.inv), esperada)


if __name__ == "__main__":
    unittest.main()
