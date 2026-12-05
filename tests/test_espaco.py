# -*- coding: utf-8 -*-
u"""O espaco livre em disco, que ate 18/11 nenhuma linha do sistema olhava.

Medido em 18/11: `grep -rnE "statvfs|disk_usage|shutil.disk|df -h"` no repo inteiro nao
devolvia nada. Existiam 46 avisos de telegram, um deles para memoria, e nenhum para disco,
que era o recurso mais apertado da maquina (154 GB com 120 GB usados, 78%).
"""
from __future__ import unicode_literals
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from motor import config as K


class TestLivreGb(unittest.TestCase):
    def test_devolve_numero_positivo_na_maquina(self):
        v = K.livre_gb()
        self.assertIsInstance(v, float)
        self.assertGreater(v, 0.0)

    def test_aceita_um_caminho(self):
        u"""Quem pergunta pelo disco pergunta por UM ponto de montagem, nao pela maquina."""
        self.assertGreater(K.livre_gb(os.path.dirname(os.path.abspath(__file__))), 0.0)

    def test_caminho_que_nao_existe_nao_estoura_e_responde_pela_raiz(self):
        u"""A trava de disco roda dentro do ciclo do despachante: se ela levantar, o ciclo morre
        e a fila inteira para. Entao nao levanta nunca.

        E a resposta de um caminho absurdo nao e "nao sei": subindo os pais chega-se a /, que
        existe, e o espaco da raiz e uma resposta melhor do que um encolher de ombros para quem
        esta perguntando "tem espaco para eu escrever?". O DESCONHECIDO_GB fica como ultimo
        recurso, para a maquina em que nem / responde."""
        v = K.livre_gb("/caminho/que/nao/existe/mesmo/18-11")
        self.assertGreater(v, 0.0)
        self.assertLess(v, 1e5)

    def test_sobe_para_a_raiz_quando_o_caminho_ainda_nao_nasceu(self):
        u"""Pasta de oferta que vai ser criada agora ainda nao existe, e o disco dela e o
        mesmo do pai. Perguntar pelo pai e a resposta certa, nao o numero de 'nao sei'."""
        alvo = os.path.join(os.path.dirname(os.path.abspath(__file__)), "nao-existe-18-11")
        self.assertLess(K.livre_gb(alvo), 1e5)


if __name__ == "__main__":
    unittest.main()
