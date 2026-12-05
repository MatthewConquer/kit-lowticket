# -*- coding: utf-8 -*-
u"""A limpeza diaria deixou de apagar historico por nada: os dias dependem do espaco livre.

Medido em 18/11/2026: a rodada diaria liberou 0,02 GB num disco com 35 GB livres. Pagou
historico (a transcricao do `claude -p`, o rollout do Codex) por nada, e esse historico e a
unica pista de uma falha de dias atras: foi o que faltou em 18/11 para saber por que o DreamFace
recusou um trabalho. Os prazos velhos (2, 7 e 7 dias) vinham de 20/09/2026, com o ~/.codex
sozinho em 12 GB, e agora so valem quando o disco aperta.

Um achado que mora aqui: o limpar.py rodava a limpeza INTEIRA no import (nao tinha main), e o
tests/test_tudo_importa.py importa todo modulo de manutencao/. Conclusao: cada rodada da suite
apagava historico de verdade do HOME de quem a rodava. Por isso o teste de que importar nao apaga.
"""
from __future__ import unicode_literals
import contextlib
import io
import os
import shutil
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)

from manutencao import limpar as L

SCRIPT = os.path.join(RAIZ, "manutencao", "limpar.py")
FOLGA = (30, 90, 30)
APERTO = (2, 7, 7)


class TestDiasEfetivos(unittest.TestCase):
    def test_disco_folgado_guarda_30_90_30(self):
        self.assertEqual(L.dias_efetivos(35.0), FOLGA)
        self.assertEqual(L.dias_efetivos(500.0), FOLGA)

    def test_disco_apertado_volta_aos_padroes_velhos_2_7_7(self):
        self.assertEqual(L.dias_efetivos(5.0), APERTO)
        self.assertEqual(L.dias_efetivos(0.0), APERTO)

    def test_a_fronteira_nao_oscila(self):
        u"""Aperto e MENOS de 15 GB livres: exatamente 15 ainda e folga. A convencao esta aqui
        para que mexer nela seja uma decisao, nao um acidente de < por <=."""
        self.assertEqual(L.APERTO_GB, 15)
        self.assertEqual(L.dias_efetivos(14.99), APERTO)
        self.assertEqual(L.dias_efetivos(15.0), FOLGA)
        self.assertEqual(L.dias_efetivos(15.01), FOLGA)

    def test_nao_saber_o_espaco_nao_vira_aperto(self):
        u"""livre_gb nunca levanta e, no escuro, devolve DESCONHECIDO_GB (1e6), que cai em folga:
        sem leitura do disco a limpeza guarda o historico em vez de apagar as cegas."""
        self.assertEqual(L.dias_efetivos(L.config.DESCONHECIDO_GB), FOLGA)

    def test_devolve_tres_inteiros(self):
        for livre in (1.0, 100.0):
            r = L.dias_efetivos(livre)
            self.assertEqual(len(r), 3)
            for d in r:
                self.assertIsInstance(d, int)


class TestVariaveisDeAmbiente(unittest.TestCase):
    TUDO = {"LIMPAR_DIAS_CODEX": "5", "LIMPAR_DIAS_CLAUDE": "6", "LIMPAR_DIAS_REPROVADAS": "8"}

    def test_a_variavel_vence_com_o_disco_folgado(self):
        self.assertEqual(L.dias_da_rodada(35.0, self.TUDO), (5, 6, 8))

    def test_a_variavel_vence_com_o_disco_apertado(self):
        self.assertEqual(L.dias_da_rodada(3.0, self.TUDO), (5, 6, 8))

    def test_cada_variavel_vence_sozinha_e_as_outras_seguem_o_disco(self):
        so_claude = {"LIMPAR_DIAS_CLAUDE": "1"}
        self.assertEqual(L.dias_da_rodada(35.0, so_claude), (30, 1, 30))
        self.assertEqual(L.dias_da_rodada(3.0, so_claude), (2, 1, 7))

    def test_sem_variavel_decide_o_disco(self):
        self.assertEqual(L.dias_da_rodada(35.0, {}), FOLGA)
        self.assertEqual(L.dias_da_rodada(3.0, {}), APERTO)

    def test_sem_informar_o_espaco_pergunta_ao_livre_gb_do_motor(self):
        u"""A pergunta ao disco e uma so, a que o motor ja tem e ja testa: nao ha statvfs aqui."""
        with mock.patch.object(L.config, "livre_gb", return_value=3.0) as espiao:
            self.assertEqual(L.dias_da_rodada(ambiente={}), APERTO)
        espiao.assert_called_once_with(L.HOME)
        with mock.patch.object(L.config, "livre_gb", return_value=35.0):
            self.assertEqual(L.dias_da_rodada(ambiente={}), FOLGA)


class _ComCasa(unittest.TestCase):
    u"""Um HOME de mentira com uma peca velha e uma de meia-idade de cada coisa que a limpeza apaga.

    "Velha" passa dos prazos da folga (30, 90 e 30 dias); "meia" so dos do aperto (2, 7 e 7)."""

    def setUp(self):
        self.casa = tempfile.mkdtemp(prefix="limpar_")
        self.addCleanup(shutil.rmtree, self.casa, True)
        self.ofertas = os.path.join(self.casa, "ofertas")
        self.codex_velho = self._arquivo(".codex/sessions/2026/velho.jsonl", 40)
        self.codex_meio = self._arquivo(".codex/sessions/2026/meio.jsonl", 10)
        self.claude_velho = self._arquivo(".claude/projects/p/velho.jsonl", 100)
        self.claude_meio = self._arquivo(".claude/projects/p/meio.jsonl", 20)
        self.reprov_velha = self._pasta("ofertas/a/saida/_reprovadas", 40)
        self.reprov_meia = self._pasta("ofertas/b/saida/_reprovadas", 10)
        self.velhos = (self.codex_velho, self.claude_velho, self.reprov_velha)
        self.meios = (self.codex_meio, self.claude_meio, self.reprov_meia)

    @staticmethod
    def _envelhecer(caminho, dias):
        t = time.time() - dias * 86400
        os.utime(caminho, (t, t))

    def _arquivo(self, rel, dias):
        p = os.path.join(self.casa, *rel.split("/"))
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with io.open(p, "w", encoding="utf-8") as f:
            f.write("x" * 1000)
        self._envelhecer(p, dias)
        return p

    def _pasta(self, rel, dias):
        p = os.path.join(self.casa, *rel.split("/"))
        os.makedirs(p)
        with io.open(os.path.join(p, "peca.png"), "w", encoding="utf-8") as f:
            f.write("x" * 1000)
        self._envelhecer(p, dias)              # depois de criar o conteudo, que mexe no mtime da pasta
        return p

    def existem(self, caminhos):
        return [os.path.exists(c) for c in caminhos]


class TestNaRodada(_ComCasa):
    def rodar(self, livre, ver):
        u"""Roda o main() de verdade, no HOME de mentira, com o disco que o teste mandar."""
        saida = io.StringIO()
        with mock.patch.dict(os.environ), \
                mock.patch.object(L, "HOME", self.casa), \
                mock.patch.object(L, "OFERTAS", self.ofertas), \
                mock.patch.object(L, "VER", ver), \
                mock.patch.object(L.config, "livre_gb", return_value=livre), \
                contextlib.redirect_stdout(saida):
            for v in L.VARIAVEIS_DIAS:
                os.environ.pop(v, None)
            self.assertEqual(L.HOME, self.casa)    # a trava: nada daqui toca no HOME de verdade
            L.main()
        return saida.getvalue()

    def test_folgado_so_aponta_o_que_passa_de_30_90_e_30_dias(self):
        saida = self.rodar(35.0, ver=True)
        for p in self.velhos:
            self.assertIn(p, saida)
        for p in self.meios:
            self.assertNotIn(p, saida)

    def test_apertado_aponta_tudo_o_que_ja_apontava(self):
        saida = self.rodar(5.0, ver=True)
        for p in self.velhos + self.meios:
            self.assertIn(p, saida)

    def test_o_modo_ver_nao_apaga_nada(self):
        for livre in (35.0, 5.0):
            self.rodar(livre, ver=True)
            self.assertEqual(self.existem(self.velhos + self.meios), [True] * 6)

    def test_folgado_apagando_leva_so_o_velho(self):
        self.rodar(35.0, ver=False)
        self.assertEqual(self.existem(self.velhos), [False] * 3)
        self.assertEqual(self.existem(self.meios), [True] * 3)

    def test_apertado_apagando_leva_tudo(self):
        self.rodar(5.0, ver=False)
        self.assertEqual(self.existem(self.velhos + self.meios), [False] * 6)

    def test_o_log_diz_o_espaco_e_os_dias_que_usou(self):
        u"""Quando alguem procurar no limpeza.log por que o historico de uma data sumiu (ou ficou),
        a primeira linha da rodada responde: quanto havia livre e quantos dias isso deu."""
        saida = self.rodar(35.0, ver=True)
        primeira = saida.splitlines()[0]
        self.assertIn("35.0 GB", primeira)
        for dias in ("30", "90"):
            self.assertIn(dias, primeira)
        self.assertIn("5.0 GB", self.rodar(5.0, ver=True).splitlines()[0])


class TestPontaAPonta(_ComCasa):
    u"""O script como o systemd o chama: processo novo, HOME de mentira, sem nada herdado."""

    def ambiente(self, **extra):
        env = {"HOME": self.casa, "PATH": os.environ.get("PATH", ""), "PYTHONIOENCODING": "utf-8",
               "OFERTAS_DIR": self.ofertas, "FILA_DIR": os.path.join(self.casa, "fila"),
               "LOGS_DIR": os.path.join(self.casa, "logs")}
        env.update(extra)
        return env

    def rodar(self, *args, **extra):
        r = subprocess.run([sys.executable, SCRIPT] + list(args), env=self.ambiente(**extra),
                           capture_output=True, cwd=self.casa, timeout=120)
        return r.returncode, r.stdout.decode("utf-8"), r.stderr.decode("utf-8")

    def test_ver_roda_de_ponta_a_ponta_e_nao_apaga_nada(self):
        rc, saida, erro = self.rodar("--ver")
        self.assertEqual(rc, 0, erro)
        self.assertEqual(erro, "")
        self.assertIn("liberaria", saida)
        self.assertIn("espaço livre", saida.splitlines()[0])
        self.assertEqual(self.existem(self.velhos + self.meios), [True] * 6)

    def test_a_variavel_vence_qualquer_que_seja_o_disco(self):
        rc, saida, erro = self.rodar("--ver", LIMPAR_DIAS_CODEX="5", LIMPAR_DIAS_CLAUDE="15",
                                     LIMPAR_DIAS_REPROVADAS="5")
        self.assertEqual(rc, 0, erro)
        for p in self.velhos + self.meios:           # 10, 20 e 10 dias passam de 5, 15 e 5
            self.assertIn(p, saida)

    def test_a_variavel_pode_guardar_tudo_mesmo_com_o_disco_apertado(self):
        rc, saida, erro = self.rodar("--ver", LIMPAR_DIAS_CODEX="1000", LIMPAR_DIAS_CLAUDE="1000",
                                     LIMPAR_DIAS_REPROVADAS="1000")
        self.assertEqual(rc, 0, erro)
        for p in self.velhos + self.meios:
            self.assertNotIn(p, saida)

    def test_importar_o_modulo_nao_roda_a_limpeza(self):
        u"""O que a suite fazia a cada rodada, via test_tudo_importa: import sem --ver apagava."""
        r = subprocess.run([sys.executable, "-c", "import manutencao.limpar"], env=self.ambiente(),
                           capture_output=True, cwd=RAIZ, timeout=120)
        self.assertEqual(r.returncode, 0, r.stderr.decode("utf-8"))
        self.assertEqual(self.existem(self.velhos + self.meios), [True] * 6)


if __name__ == "__main__":
    unittest.main()
