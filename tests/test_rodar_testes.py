# -*- coding: utf-8 -*-
u"""A rodada da suite tem de levar o proprio /tmp embora.

Medido em 27/11/2026: o /tmp do servidor tinha 1.164.054 diretorios `tmp*` e 43 GB, de
`tempfile.mkdtemp()` dos testes sem remocao. O disco caiu para 18 GB livres, abaixo do piso de 20 GB
do cache de clipes do render, e o cache se desligou: todo render passou a recodificar todos os
blocos. Catorze testes de render ficaram vermelhos medindo o cache desligado.

O que estes testes fixam e o contrato do laco: tudo que a rodada criar nasce dentro de UM diretorio,
e esse diretorio vai embora mesmo quando a suite falha ou e interrompida.
"""
from __future__ import unicode_literals
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import rodar_testes as R


class Base(unittest.TestCase):
    def setUp(self):
        self.base = tempfile.mkdtemp(prefix="base-rodada-")
        self.addCleanup(shutil.rmtree, self.base, True)

    def sobrou(self):
        return sorted(os.listdir(self.base))


class TestOTemporarioDaRodada(Base):
    def test_o_comando_recebe_o_tmpdir_de_dentro_da_rodada(self):
        visto = {}

        def executar(cmd, env, cwd):
            visto.update(env=env, cwd=cwd, existe=os.path.isdir(env["TMPDIR"]))
            return 0

        R.rodar(["discover"], base_tmp=self.base, executar=executar)
        self.assertTrue(visto["existe"])
        self.assertEqual(os.path.dirname(visto["env"]["TMPDIR"]), self.base)

    def test_as_tres_variaveis_apontam_para_o_mesmo_lugar(self):
        u"""TMPDIR e a do tempfile do Python; TEMP e TMP entram porque ferramenta de terceiro le uma
        delas e nao as outras, e uma sozinha deixaria o vazamento de pe por outra porta."""
        visto = {}
        R.rodar(base_tmp=self.base, executar=lambda c, env, cwd: visto.update(env=env) or 0)
        alvos = {visto["env"][v] for v in R.VARIAVEIS}
        self.assertEqual(len(alvos), 1)

    def test_o_temporario_vai_embora_quando_a_suite_passa(self):
        R.rodar(base_tmp=self.base, executar=lambda c, env, cwd: 0)
        self.assertEqual(self.sobrou(), [])

    def test_o_temporario_vai_embora_quando_a_suite_falha(self):
        u"""O caso que mais acontece: suite vermelha. Ate 27/11/2026 era justamente a rodada que
        falhava que deixava mais lixo, porque ninguem voltava para limpar."""
        self.assertEqual(R.rodar(base_tmp=self.base, executar=lambda c, env, cwd: 1), 1)
        self.assertEqual(self.sobrou(), [])

    def test_o_temporario_vai_embora_quando_a_rodada_e_interrompida(self):
        def executar(cmd, env, cwd):
            raise KeyboardInterrupt

        self.assertRaises(KeyboardInterrupt, R.rodar, base_tmp=self.base, executar=executar)
        self.assertEqual(self.sobrou(), [])

    def test_o_que_a_suite_criou_dentro_dele_vai_embora_junto(self):
        u"""O vazamento real: um mkdtemp de nivel de modulo, que nenhum tearDown apaga."""
        def executar(cmd, env, cwd):
            tempfile.mkdtemp(dir=env["TMPDIR"])
            tempfile.mkdtemp(dir=env["TMPDIR"])
            with open(os.path.join(env["TMPDIR"], "render.mp4"), "wb") as f:
                f.write(b"0" * 4096)
            return 0

        R.rodar(base_tmp=self.base, executar=executar)
        self.assertEqual(self.sobrou(), [])

    def test_o_codigo_de_saida_e_o_dos_testes_nao_o_da_limpeza(self):
        self.assertEqual(R.rodar(base_tmp=self.base, executar=lambda c, env, cwd: 3), 3)

    def test_sem_argumento_roda_a_suite_inteira(self):
        visto = {}
        R.rodar(base_tmp=self.base, executar=lambda c, env, cwd: visto.update(cmd=c) or 0)
        self.assertEqual(visto["cmd"][-3:], ["discover", "-s", "tests"])

    def test_com_argumento_roda_so_o_que_foi_pedido(self):
        visto = {}
        R.rodar(["tests.test_garimpo_cota"], base_tmp=self.base,
                executar=lambda c, env, cwd: visto.update(cmd=c) or 0)
        self.assertEqual(visto["cmd"][-1], "tests.test_garimpo_cota")
        self.assertNotIn("discover", visto["cmd"])

    def test_a_rodada_acontece_na_raiz_do_repo(self):
        u"""O discover le `tests/` relativo ao cwd: rodar de outra pasta nao acha teste nenhum."""
        visto = {}
        R.rodar(base_tmp=self.base, executar=lambda c, env, cwd: visto.update(cwd=cwd) or 0)
        self.assertTrue(os.path.isdir(os.path.join(visto["cwd"], "tests")))

    def test_o_aviso_de_recurso_continua_virando_erro(self):
        u"""A suite roda com -W error::ResourceWarning desde sempre; perder isso aqui esconderia
        arquivo aberto sem fechar, que e vizinho deste mesmo defeito."""
        visto = {}
        R.rodar(base_tmp=self.base, executar=lambda c, env, cwd: visto.update(cmd=c) or 0)
        self.assertIn("error::ResourceWarning", visto["cmd"])


if __name__ == "__main__":
    unittest.main()
