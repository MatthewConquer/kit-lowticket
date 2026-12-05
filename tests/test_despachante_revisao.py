# -*- coding: utf-8 -*-
u"""A vaga propria da revisao de criativo: ela nao chama Claude, entao nao disputa as vagas de quem chama.

Medido em 18/11/2026, na primeira vez que o fluxo revisar-criativo rodou ao vivo (os dois primeiros
tickets desse fluxo que existiram: nenhum dos 908 de fila/ tinha esse fluxo): legendas, renderizar,
validar e entrega, 261 s e 268 s, dos quais 251 s e 258 s sao o render. Os quatro passos sao
`tipo: "script"`, e EXECUTORES["script"] nunca chama claude_cli.rodar: zero token.

Mesmo assim o ticket de revisao caia na conta das construcoes (o despachante classifica por exclusao:
nao era garimpo, nem UGC, nem rbump-, nem tbump-), disputava MAX_CONSTRUCOES e MAX_AGENTES com quem
gasta token, e uma revisao rodando seus 4 minutos de ffmpeg impedia a construcao de uma oferta de
subir. E o mesmo erro que o UGC tinha ate 18/11, e o conserto e o mesmo: classificar pelo FLUXO
(o id da revisao e criat-...-rK, com prefixo de criativo, entao um prefixo daria a vaga a todo
criativo), com teto proprio, contado fora de rodando_c.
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
        self._tetos = (despachante.MAX_AGENTES, despachante.MAX_CONSTRUCOES, despachante.MAX_GARIMPO,
                       despachante.MAX_UGC, despachante.MAX_REVISAO, despachante.DISCO_MINIMO_GB)
        self._originais = (despachante.subir, despachante.time, despachante.mem_disponivel_mb,
                           config.livre_gb, telegram.avisar)
        self.subiu = []
        despachante.subir = lambda t: self.subiu.append(t[u"id"])
        despachante.time = TempoSemDormir()
        despachante.mem_disponivel_mb = lambda: 99999
        config.livre_gb = lambda *a: 100.0
        telegram.avisar = lambda texto, prefixo=u"": None
        despachante.vivos.clear()
        despachante.sem_memoria_desde = None
        despachante.sem_disco_desde = None
        despachante.MAX_AGENTES, despachante.MAX_CONSTRUCOES, despachante.MAX_GARIMPO = 2, 2, 2
        despachante.MAX_UGC, despachante.MAX_REVISAO = 3, 2
        self.addCleanup(self._devolver)

    def _devolver(self):
        shutil.rmtree(config.FILA_DIR, ignore_errors=True)
        config.FILA_DIR = self._fila
        (despachante.MAX_AGENTES, despachante.MAX_CONSTRUCOES, despachante.MAX_GARIMPO,
         despachante.MAX_UGC, despachante.MAX_REVISAO, despachante.DISCO_MINIMO_GB) = self._tetos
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

    def rodando(self, tid):
        u"""Trava com pid vivo: o ticket conta como agente em andamento, como depois de um reinicio."""
        with io.open(os.path.join(config.FILA_DIR, tid + u".json.lock"), "w") as f:
            f.write(u"ag-%s %d" % (tid, os.getpid()))


class TestEhRevisao(unittest.TestCase):
    u"""O id da revisao e criat-<oferta>-NN-rK: prefixo de criativo, igual ao de produzir-criativos.
    Quem separa os dois e o FLUXO, como no UGC."""
    def test_reconhece_o_fluxo_da_revisao(self):
        self.assertTrue(despachante.eh_revisao({u"id": u"criat-x-01-r1", u"fluxo": u"revisar-criativo"}))

    def test_nao_confunde_com_produzir_criativos(self):
        self.assertFalse(despachante.eh_revisao({u"id": u"criat-x-01", u"fluxo": u"produzir-criativos"}))

    def test_nao_confunde_com_produzir_ugc(self):
        self.assertFalse(despachante.eh_revisao({u"id": u"criat-x-02", u"fluxo": u"produzir-ugc"}))

    def test_id_de_revisao_sem_o_fluxo_nao_e_revisao(self):
        u"""Por fluxo e nao por id: um criativo cujo id termine em -r1 nao ganha a vaga."""
        self.assertFalse(despachante.eh_revisao({u"id": u"criat-x-01-r1", u"fluxo": u"produzir-criativos"}))

    def test_ticket_sem_fluxo_nao_e_revisao(self):
        u"""Ticket antigo na fila nao tem o campo: nao pode virar revisao por omissao."""
        self.assertFalse(despachante.eh_revisao({u"id": u"criat-x-01-r1"}))

    def test_a_revisao_nao_e_ugc_nem_o_contrario(self):
        self.assertFalse(despachante.eh_ugc({u"id": u"criat-x-01-r1", u"fluxo": u"revisar-criativo"}))
        self.assertFalse(despachante.eh_revisao({u"id": u"criat-x-02", u"fluxo": u"produzir-ugc"}))


class TestVagasDaRevisao(Base):
    def test_duas_sobem_juntas_e_a_terceira_espera(self):
        for i in range(3):
            self.ticket(u"rev-%02d" % i, fluxo=u"revisar-criativo")
        despachante.ciclo()
        self.assertEqual(self.subiu, [u"rev-00", u"rev-01"])

    def test_o_teto_da_revisao_vem_do_proprio_teto(self):
        u"""Com as vagas de construcao e o teto global em 1, duas revisoes sobem do mesmo jeito: a
        conta delas nao passa por MAX_CONSTRUCOES nem por MAX_AGENTES."""
        despachante.MAX_AGENTES = despachante.MAX_CONSTRUCOES = 1
        for i in range(3):
            self.ticket(u"rev-%02d" % i, fluxo=u"revisar-criativo")
        despachante.ciclo()
        self.assertEqual(self.subiu, [u"rev-00", u"rev-01"])

    def test_o_teto_da_revisao_e_configuravel(self):
        despachante.MAX_REVISAO = 1
        for i in range(2):
            self.ticket(u"rev-%02d" % i, fluxo=u"revisar-criativo")
        despachante.ciclo()
        self.assertEqual(self.subiu, [u"rev-00"])

    def test_a_revisao_nao_ocupa_vaga_de_construcao(self):
        u"""Duas construcoes enchem MAX_CONSTRUCOES e MAX_AGENTES; a revisao sobe do mesmo jeito."""
        self.ticket(u"a-constr-01")
        self.ticket(u"a-constr-02")
        self.ticket(u"z-rev-01", fluxo=u"revisar-criativo")
        self.ticket(u"z-rev-02", fluxo=u"revisar-criativo")
        despachante.ciclo()
        self.assertEqual(self.subiu, [u"a-constr-01", u"a-constr-02", u"z-rev-01", u"z-rev-02"])

    def test_a_revisao_rodando_nao_tira_a_vaga_da_construcao(self):
        u"""O que o ao vivo mostrou: a revisao ja estava rodando, e a conta de construcoes a incluia.
        Das duas vagas, sobrava uma para a construcao."""
        self.ticket(u"rev-00", fluxo=u"revisar-criativo")
        self.rodando(u"rev-00")
        self.ticket(u"constr-01")
        self.ticket(u"constr-02")
        despachante.ciclo()
        self.assertEqual(self.subiu, [u"constr-01", u"constr-02"])

    def test_construcao_nao_ocupa_vaga_de_revisao(self):
        u"""E o contrario: com o teto da revisao cheio, as construcoes seguem subindo."""
        despachante.MAX_REVISAO = 1
        self.ticket(u"a-rev-01", fluxo=u"revisar-criativo")
        self.ticket(u"b-rev-02", fluxo=u"revisar-criativo")
        self.ticket(u"c-constr-01")
        self.ticket(u"d-constr-02")
        despachante.ciclo()
        self.assertEqual(self.subiu, [u"a-rev-01", u"c-constr-01", u"d-constr-02"])

    def test_a_construcao_rodando_nao_tira_a_vaga_da_revisao(self):
        self.ticket(u"constr-00")
        self.rodando(u"constr-00")
        self.ticket(u"rev-01", fluxo=u"revisar-criativo")
        self.ticket(u"rev-02", fluxo=u"revisar-criativo")
        despachante.MAX_CONSTRUCOES = 1
        despachante.ciclo()
        self.assertEqual(self.subiu, [u"rev-01", u"rev-02"])

    def test_o_teto_global_nao_segura_a_revisao_que_esta_atras_na_fila(self):
        u"""O teto global e a fila do painel valem para quem gasta token, e a revisao passa."""
        despachante.MAX_AGENTES = 1
        self.ticket(u"a-constr-01")
        self.ticket(u"b-constr-02")
        self.ticket(u"z-rev-01", fluxo=u"revisar-criativo")
        despachante.ciclo()
        self.assertEqual(self.subiu, [u"a-constr-01", u"z-rev-01"])

    def test_a_revisao_que_ja_esta_rodando_conta(self):
        u"""A conta sai dos ATIVOS (trava com pid vivo), nao so dos que subiram neste ciclo."""
        despachante.MAX_REVISAO = 1
        self.ticket(u"rev-00", fluxo=u"revisar-criativo")
        self.ticket(u"rev-01", fluxo=u"revisar-criativo")
        self.rodando(u"rev-00")
        despachante.ciclo()
        self.assertEqual(self.subiu, [])

    def test_revisao_e_ugc_tem_vagas_separadas(self):
        despachante.MAX_REVISAO = despachante.MAX_UGC = 1
        self.ticket(u"a-ugc-01", fluxo=u"produzir-ugc")
        self.ticket(u"b-ugc-02", fluxo=u"produzir-ugc")
        self.ticket(u"c-rev-01", fluxo=u"revisar-criativo")
        self.ticket(u"d-rev-02", fluxo=u"revisar-criativo")
        despachante.ciclo()
        self.assertEqual(self.subiu, [u"a-ugc-01", u"c-rev-01"])

    def test_a_revisao_tambem_para_quando_falta_disco(self):
        u"""A vaga propria e um teto de concorrencia, nao um passe livre: o render escreve uns 250 MB
        de clipes intermediarios no mesmo disco de todo mundo."""
        config.livre_gb = lambda *a: 5.0
        despachante.DISCO_MINIMO_GB = 12
        self.ticket(u"rev-00", fluxo=u"revisar-criativo")
        despachante.ciclo()
        self.assertEqual(self.subiu, [])

    def test_o_padrao_e_dois_e_o_motivo_esta_escrito_no_codigo(self):
        u"""Sem o porque escrito, a primeira limpeza de codigo poe a revisao de volta na conta das
        construcoes."""
        with io.open(despachante.__file__.replace(u".pyc", u".py"), encoding="utf-8") as f:
            fonte = f.read()
        for trecho in (u'MAX_REVISAO = int(os.environ.get("MAX_REVISAO", "2"))', u"261 s", u"zero token"):
            self.assertTrue(trecho in fonte, u"falta no despachante.py: " + trecho)


if __name__ == "__main__":
    unittest.main()
