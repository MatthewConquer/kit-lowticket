# -*- coding: utf-8 -*-
u"""As vagas do UGC e a trava de disco, as duas coisas que o ciclo do despachante nao tinha.

Medido em 18/11: MAX_AGENTES=2 e MAX_CONSTRUCOES=2 (os padroes, porque nao existe agentes.env na
maquina) seguravam TODO tipo de agente nas mesmas duas vagas, inclusive o lip sync, que nao chama
Claude nenhum: e browser e ffmpeg. Subir o teto global seria pagar token nos outros tipos para
soltar um tipo que nao gasta token. Dai a vaga propria do UGC, fora de MAX_AGENTES e fora de
MAX_CONSTRUCOES.

E a trava de disco: na mesma data a maquina tinha 37 GB livres de 154 (78% usados) e nenhuma linha
do sistema olhava espaco em disco, enquanto memoria tinha vigia desde sempre. Paralelismo sem esse
freio e so uma forma mais rapida de encher o disco.
"""
import io
import json
import os
import shutil
import tempfile
import time
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

import despachante
from motor import config, telegram


class TempoSemDormir(object):
    u"""O relogio de verdade, com o sleep desligado: o ciclo dorme 3 s entre dois agentes."""
    def __init__(self):
        self.time, self.strftime = time.time, time.strftime

    def sleep(self, _s):
        pass


class Base(unittest.TestCase):
    def setUp(self):
        self._fila = config.FILA_DIR
        config.FILA_DIR = tempfile.mkdtemp()
        self._tetos = (despachante.MAX_AGENTES, despachante.MAX_CONSTRUCOES,
                       despachante.MAX_GARIMPO, despachante.MAX_UGC, despachante.DISCO_MINIMO_GB)
        self._originais = (despachante.subir, despachante.time, despachante.mem_disponivel_mb,
                           config.livre_gb, telegram.avisar)
        self.subiu, self.avisos = [], []
        despachante.subir = lambda t: self.subiu.append(t[u"id"])
        despachante.time = TempoSemDormir()
        despachante.mem_disponivel_mb = lambda: 99999
        config.livre_gb = lambda *a: 100.0        # disco folgado: cada teste de disco diz o seu
        telegram.avisar = lambda texto, prefixo=u"": self.avisos.append(texto)
        despachante.vivos.clear()
        despachante.sem_memoria_desde = None
        despachante.sem_disco_desde = None
        self.addCleanup(self._devolver)

    def _devolver(self):
        shutil.rmtree(config.FILA_DIR, ignore_errors=True)
        config.FILA_DIR = self._fila
        (despachante.MAX_AGENTES, despachante.MAX_CONSTRUCOES, despachante.MAX_GARIMPO,
         despachante.MAX_UGC, despachante.DISCO_MINIMO_GB) = self._tetos
        (despachante.subir, despachante.time, despachante.mem_disponivel_mb,
         config.livre_gb, telegram.avisar) = self._originais
        despachante.vivos.clear()
        despachante.sem_memoria_desde = None
        despachante.sem_disco_desde = None

    def ticket(self, tid, fluxo=u"produzir-criativos"):
        d = {u"id": tid, u"oferta": u"CONSTRUCAO/" + tid, u"fluxo": fluxo,
             u"estado": u"pendente", u"passo": 0, u"prioridade": 3, u"entrada": {}}
        with io.open(os.path.join(config.FILA_DIR, tid + u".json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(d, ensure_ascii=False))


class TestEhUgc(unittest.TestCase):
    u"""O ticket de UGC nasce com id de criativo: quem separa os dois e o FLUXO.

    criativos.py:397 escreve "produzir-ugc" ou "produzir-criativos" no mesmo formato de id, entao
    reconhecer por prefixo (como o rbump- e o tbump-) daria a vaga do UGC para todo criativo.
    """
    def test_reconhece_o_fluxo_do_ugc(self):
        self.assertTrue(despachante.eh_ugc({u"id": u"criat-x-01", u"fluxo": u"produzir-ugc"}))

    def test_nao_confunde_com_produzir_criativos(self):
        self.assertFalse(despachante.eh_ugc({u"id": u"criat-x-01", u"fluxo": u"produzir-criativos"}))

    def test_ticket_sem_fluxo_nao_e_ugc(self):
        u"""Ticket antigo na fila nao tem o campo: nao pode virar UGC por omissao."""
        self.assertFalse(despachante.eh_ugc({u"id": u"criat-x-01"}))


class TestVagasDoUgc(Base):
    def setUp(self):
        Base.setUp(self)
        despachante.MAX_AGENTES, despachante.MAX_CONSTRUCOES = 2, 2
        despachante.MAX_UGC = 3

    def test_tres_sobem_juntos_e_o_quarto_espera(self):
        for i in range(4):
            self.ticket(u"ugc-%02d" % i, fluxo=u"produzir-ugc")
        despachante.ciclo()
        self.assertEqual(self.subiu, [u"ugc-00", u"ugc-01", u"ugc-02"])

    def test_o_teto_do_ugc_vem_do_proprio_teto(self):
        despachante.MAX_UGC = 1
        for i in range(3):
            self.ticket(u"ugc-%02d" % i, fluxo=u"produzir-ugc")
        despachante.ciclo()
        self.assertEqual(self.subiu, [u"ugc-00"])

    def test_ugc_nao_ocupa_vaga_de_construcao(self):
        u"""Duas construcoes enchem MAX_CONSTRUCOES e MAX_AGENTES; o UGC sobe do mesmo jeito."""
        self.ticket(u"a-constr-01")
        self.ticket(u"a-constr-02")
        self.ticket(u"z-ugc-01", fluxo=u"produzir-ugc")
        self.ticket(u"z-ugc-02", fluxo=u"produzir-ugc")
        despachante.ciclo()
        self.assertEqual(self.subiu, [u"a-constr-01", u"a-constr-02", u"z-ugc-01", u"z-ugc-02"])

    def test_construcao_nao_ocupa_vaga_de_ugc(self):
        u"""E o contrario: com o teto do UGC cheio, as construcoes seguem subindo."""
        despachante.MAX_UGC = 1
        self.ticket(u"a-ugc-01", fluxo=u"produzir-ugc")
        self.ticket(u"b-ugc-02", fluxo=u"produzir-ugc")
        self.ticket(u"c-constr-01")
        self.ticket(u"d-constr-02")
        despachante.ciclo()
        self.assertEqual(self.subiu, [u"a-ugc-01", u"c-constr-01", u"d-constr-02"])

    def test_o_teto_global_nao_segura_o_ugc_que_esta_atras_na_fila(self):
        u"""O teto global era um `break`: a fila parava no primeiro ticket que nao cabia, e o UGC
        atras dele esperava por uma vaga que nao e dele. Agora o nao-UGC continua sem pular a fila
        do painel, e o UGC passa."""
        despachante.MAX_AGENTES = 1
        self.ticket(u"a-constr-01")
        self.ticket(u"b-constr-02")
        self.ticket(u"z-ugc-01", fluxo=u"produzir-ugc")
        despachante.ciclo()
        self.assertEqual(self.subiu, [u"a-constr-01", u"z-ugc-01"])

    def test_o_ugc_que_ja_esta_rodando_conta(self):
        u"""Trava com pid vivo e agente rodando: a conta sai dos ATIVOS, nao dos que subiram agora."""
        despachante.MAX_UGC = 1
        self.ticket(u"ugc-00", fluxo=u"produzir-ugc")
        self.ticket(u"ugc-01", fluxo=u"produzir-ugc")
        with io.open(os.path.join(config.FILA_DIR, u"ugc-00.json.lock"), "w") as f:
            f.write(u"ag-ugc-00 %d" % os.getpid())
        despachante.ciclo()
        self.assertEqual(self.subiu, [])


class TestTravaDeDisco(Base):
    def setUp(self):
        Base.setUp(self)
        despachante.DISCO_MINIMO_GB = 12
        self.ticket(u"criat-x-01")

    def test_disco_acima_do_minimo_sobe_normalmente(self):
        config.livre_gb = lambda *a: 40.0
        despachante.ciclo()
        self.assertEqual(self.subiu, [u"criat-x-01"])

    def test_disco_abaixo_do_minimo_nao_sobe_agente(self):
        config.livre_gb = lambda *a: 5.0
        despachante.ciclo()
        self.assertEqual(self.subiu, [])

    def test_o_ugc_tambem_para_quando_falta_disco(self):
        u"""A vaga propria do UGC e um teto de concorrencia, nao um passe livre: o MP4 cai no mesmo
        disco de todo mundo."""
        config.livre_gb = lambda *a: 5.0
        self.ticket(u"ugc-00", fluxo=u"produzir-ugc")
        despachante.ciclo()
        self.assertEqual(self.subiu, [])

    def test_o_aviso_sai_uma_vez_e_nao_a_cada_ciclo(self):
        u"""O ciclo roda a cada 20 s: avisar em todo ciclo seriam 180 mensagens por hora."""
        config.livre_gb = lambda *a: 5.0
        despachante.sem_disco_desde = time.time() - 601     # a carencia de 10 min, igual a memoria
        despachante.ciclo()
        despachante.ciclo()
        despachante.ciclo()
        self.assertEqual(len(self.avisos), 1)
        self.assertIn(u"12", self.avisos[0])

    def test_a_carencia_de_dez_minutos_segura_o_aviso(self):
        u"""Pico de disco de meio minuto (um render no meio) nao e assunto de telegram."""
        config.livre_gb = lambda *a: 5.0
        despachante.ciclo()
        self.assertEqual(self.avisos, [])
        self.assertEqual(self.subiu, [])

    def test_disco_desconhecido_nao_segura_a_fila(self):
        u"""livre_gb nunca levanta: caminho ilegivel devolve DESCONHECIDO_GB, que significa "nao
        sei". "Nao sei" nao pode ser motivo de a fila parar."""
        config.livre_gb = lambda *a: config.DESCONHECIDO_GB
        despachante.ciclo()
        self.assertEqual(self.subiu, [u"criat-x-01"])


if __name__ == "__main__":
    unittest.main()
