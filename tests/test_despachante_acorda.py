# -*- coding: utf-8 -*-
u"""O despachante acorda quando um ticket entra na fila, em vez de dormir o ciclo inteiro.

O laço era `ciclo()` e `time.sleep(20)`. Entre o clique no painel e o agente subir havia, por isso
só, de 0 a 20 segundos de nada: o ticket já estava no disco e o despachante dormindo. Para quem
clicou, era o segundo pedaço de silêncio depois do clique (o primeiro, o aviso desenhado fora da
vista, saiu em 09/11/2026 com a barra do andamento).

A espera passa a olhar a pasta da fila de meio em meio segundo e volta assim que ela muda. Olhar os
NOMES dos arquivos, e não só a hora da pasta, pega as duas coisas que importam:

  um ticket novo     o arquivo <id>.json aparece: é o clique do operador.
  uma vaga que abre  o <id>.json.lock some quando o agente termina, e o próximo da fila pode subir
                     agora em vez de esperar o resto do ciclo.

Custa um `os.listdir` a cada meio segundo numa pasta de umas 60 entradas: uma chamada de sistema.
"""
import io
import json
import os
import shutil
import tempfile
import threading
import time
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

import despachante
from motor import config


class Base(unittest.TestCase):
    def setUp(self):
        self._fila = config.FILA_DIR
        self._espia, self._ciclo = despachante.ESPIA, despachante.CICLO
        config.FILA_DIR = tempfile.mkdtemp()
        despachante.ESPIA = 0.02          # o teste não espera meio segundo por volta
        despachante.CICLO = 5             # teto curto: se a espera não acordar, o teste falha em 5 s
        despachante.vivos.clear()
        self.addCleanup(self._devolver)

    def _devolver(self):
        shutil.rmtree(config.FILA_DIR, ignore_errors=True)
        config.FILA_DIR = self._fila
        despachante.ESPIA, despachante.CICLO = self._espia, self._ciclo
        despachante.vivos.clear()

    def arquivo(self, nome, texto=u"{}"):
        with io.open(os.path.join(config.FILA_DIR, nome), "w", encoding="utf-8") as f:
            f.write(texto)

    def ticket(self, tid=u"criat-x-01"):
        self.arquivo(tid + u".json", json.dumps(
            {u"id": tid, u"oferta": u"CONSTRUCAO/x", u"fluxo": u"produzir-criativos",
             u"estado": u"pendente", u"passo": 0, u"prioridade": 3, u"entrada": {}},
            ensure_ascii=False))

    def depois(self, atraso, fn):
        t = threading.Thread(target=lambda: (time.sleep(atraso), fn()), daemon=True)
        t.start()
        self.addCleanup(t.join)
        return t


class TestORetratoDaFila(Base):
    def test_o_retrato_sao_os_nomes_da_pasta(self):
        self.arquivo(u"a.json")
        self.arquivo(u"b.json.lock")
        self.assertEqual(despachante.retrato_da_fila(), (u"a.json", u"b.json.lock"))

    def test_pasta_que_nao_existe_nao_quebra(self):
        u"""O despachante sobe antes do painel na primeira instalação."""
        shutil.rmtree(config.FILA_DIR)
        self.assertEqual(despachante.retrato_da_fila(), ())

    def test_o_retrato_nao_depende_da_ordem_do_disco(self):
        self.arquivo(u"z.json")
        self.arquivo(u"a.json")
        self.assertEqual(despachante.retrato_da_fila(), (u"a.json", u"z.json"))


class TestAEspera(Base):
    def test_sem_mudanca_a_espera_vai_ate_o_fim(self):
        u"""Fila parada é o caso comum: nada de acordar à toa a noite inteira."""
        a = time.time()
        despachante.esperar(0.3, despachante.retrato_da_fila())
        self.assertGreaterEqual(time.time() - a, 0.3)

    def test_um_ticket_novo_acorda_a_espera(self):
        antes = despachante.retrato_da_fila()
        self.depois(0.1, self.ticket)
        a = time.time()
        despachante.esperar(5, antes)
        self.assertLess(time.time() - a, 1.0, u"a espera dormiu o ciclo inteiro com ticket na fila")

    def test_uma_trava_que_some_tambem_acorda(self):
        u"""O agente terminou e a vaga abriu: o proximo da fila sobe agora, nao no resto do ciclo."""
        self.arquivo(u"criat-y-01.json.lock", u"ag 1")
        antes = despachante.retrato_da_fila()
        self.depois(0.1, lambda: os.remove(os.path.join(config.FILA_DIR, u"criat-y-01.json.lock")))
        a = time.time()
        despachante.esperar(5, antes)
        self.assertLess(time.time() - a, 1.0)

    def test_a_espera_de_zero_volta_na_hora(self):
        a = time.time()
        despachante.esperar(0, despachante.retrato_da_fila())
        self.assertLess(time.time() - a, 0.2)


class TestOLacoSobeLogo(Base):
    u"""O teste que vale: do arquivo cair na fila ate o agente subir."""

    def setUp(self):
        Base.setUp(self)
        self.subiu = []
        self._subir = despachante.subir
        despachante.subir = lambda t: self.subiu.append((t[u"id"], time.time()))
        self.addCleanup(self._devolver_subir)

    def _devolver_subir(self):
        despachante.subir = self._subir

    def test_o_agente_sobe_em_menos_de_um_segundo_depois_do_ticket(self):
        # volta() = um ciclo (sem nada a fazer) mais a espera; o ciclo() que vem depois e o que sobe.
        # Duas voltas deixariam a suite 5 s mais lenta so para dormir a espera da segunda.
        laco = threading.Thread(target=lambda: (despachante.volta(), despachante.ciclo()), daemon=True)
        laco.start()
        time.sleep(0.2)                       # a primeira volta ja entrou na espera
        quando = time.time()
        self.ticket()
        laco.join(timeout=8)
        self.assertEqual([x[0] for x in self.subiu], [u"criat-x-01"])
        self.assertLess(self.subiu[0][1] - quando, 1.0,
                        u"o despachante dormiu o ciclo inteiro com o ticket no disco")


if __name__ == "__main__":
    unittest.main()
