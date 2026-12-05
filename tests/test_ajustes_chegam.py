# -*- coding: utf-8 -*-
u"""O ajuste fino de legenda tem de chegar ao gerador, senao ele morre no caminho.

Medido em 18/11/2026: o `gerar_legendas.py` ganhou a flag `--ajustes` e a tela ganhou o editor de
palavra, que grava o `legenda_ajustes.json` no formato certo. Faltava o meio: o `p_legendas`
montava a linha de comando sem nunca olhar esse arquivo.

O efeito e o pior tipo: o operador clica na palavra, escolhe a cor, salva, ve a confirmacao, o
render roda inteiro e o video sai sem a cor. Nenhum erro em lugar nenhum, porque do ponto de vista
de cada peca esta tudo certo.
"""
from __future__ import unicode_literals
import io
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from construcao import criativo_passo as P


class TestOsAjustesChegamAoGerador(unittest.TestCase):
    def setUp(self):
        self.cd = tempfile.mkdtemp(prefix="ajuste-chega-")
        self.addCleanup(shutil.rmtree, self.cd, True)
        self._gravar("meta.json", {"legenda": "redonda", "legenda_opts": {}})
        with io.open(os.path.join(self.cd, "chaves.txt"), "w", encoding="utf-8") as f:
            f.write(u"voltaje\n")
        self.cmd = []
        P.sh = lambda *c: (self.cmd.append(list(c)), 0)[1]

    def _gravar(self, nome, obj):
        with io.open(os.path.join(self.cd, nome), "w", encoding="utf-8") as f:
            f.write(json.dumps(obj, ensure_ascii=False))

    def test_sem_arquivo_de_ajustes_a_flag_nao_aparece(self):
        u"""Criativo que ninguem ajustou tem de produzir o comando de sempre: e o que mantem o
        `.ass` dos 113 criativos byte a byte igual."""
        P.p_legendas(self.cd, self.cd)
        self.assertNotIn("--ajustes", self.cmd[0])

    def test_com_arquivo_de_ajustes_a_flag_aparece_com_o_caminho(self):
        alvo = os.path.join(self.cd, "legenda_ajustes.json")
        self._gravar("legenda_ajustes.json", {"ajustes": [{"palavra": 20, "texto": "voltaje",
                                                           "cor": "#FF2200"}]})
        P.p_legendas(self.cd, self.cd)
        self.assertIn("--ajustes", self.cmd[0])
        self.assertEqual(self.cmd[0][self.cmd[0].index("--ajustes") + 1], alvo)

    def test_arquivo_de_ajustes_vazio_nao_passa_a_flag(self):
        u"""Lista vazia e o mesmo que nao ter ajuste nenhum, e passar a flag faria o gerador abrir
        um arquivo para nada."""
        self._gravar("legenda_ajustes.json", {"ajustes": []})
        P.p_legendas(self.cd, self.cd)
        self.assertNotIn("--ajustes", self.cmd[0])

    def test_arquivo_quebrado_nao_derruba_o_passo(self):
        u"""Legenda e passo de 1 s no meio de um render de 500 s: um JSON meio escrito nao pode
        derrubar o criativo inteiro. O gerador ja ignora ajuste ilegivel; aqui so nao passamos."""
        with io.open(os.path.join(self.cd, "legenda_ajustes.json"), "w", encoding="utf-8") as f:
            f.write(u"{isto nao e json")
        self.assertEqual(P.p_legendas(self.cd, self.cd), 0)
        self.assertNotIn("--ajustes", self.cmd[0])

    def test_o_resto_do_comando_continua_igual(self):
        self._gravar("legenda_ajustes.json", {"ajustes": [{"palavra": 1, "texto": "a"}]})
        P.p_legendas(self.cd, self.cd)
        c = self.cmd[0]
        self.assertIn("--chaves", c)
        self.assertEqual(c[c.index("--estilo") + 1], "redonda")


if __name__ == "__main__":
    unittest.main()
