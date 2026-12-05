# -*- coding: utf-8 -*-
u"""De quem o garimpo cobra frescor: do payload que alimenta o lote, e de mais ninguem.

A licao que trouxe este arquivo: a fonte antiga publicava DOIS arquivos, e o garimpo cobrava frescor
dos dois, pegando sempre a data mais velha. Um deles (o catalogo de paginas publicadas) nao
alimentava o lote, e vivia travado: o garimpo gritava "sem dado novo" todo dia com dado novo na mao.
Alarme que mente todo dia e alarme que ninguem le no dia que importa.

Na Biblioteca de Anuncios existe UM arquivo, o `escala_payload.json` que o `garimpo/fonte_meta.py`
grava, e ele e exatamente o que alimenta o lote. O catalogo de paginas publicadas nao tem
equivalente aqui (a Biblioteca so mostra o que tem anuncio no ar), entao a nota separada sobre ele
saiu junto com a fonte velha. O que fica provado aqui e o que sobrou, e que e a trava que importa:

  - a data do lote e o `meta.data` da coleta, e so ele;
  - coleta velha avisa, com a data, com quantos dias e com quem coleta;
  - coleta sem data tambem avisa, e diz o que rodar a mao (nao existe mais um clone git de onde
    chutar a data do ultimo commit);
  - a coleta da noite passada nao gera aviso na rodada da madrugada.
"""
from __future__ import unicode_literals
import os
import sys
import time
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from garimpo import selecionar as S


def t(data, mais_horas=0):
    return time.mktime(time.strptime(data, "%Y-%m-%d")) + mais_horas * 3600


def esc(data):
    return {"meta": {"data": data}, "offers": []}


class TestADataDoLote(unittest.TestCase):
    def test_a_data_e_o_meta_data_da_coleta(self):
        self.assertEqual(S.data_fonte(esc("2026-11-25")), "2026-11-25")

    def test_data_com_hora_grudada_e_cortada_no_dia(self):
        self.assertEqual(S.data_fonte({"meta": {"data": "2026-11-25T23:41:08Z"}}), "2026-11-25")

    def test_payload_sem_data_nao_inventa_data(self):
        u"""Nao existe mais clone git de onde tirar a data do ultimo commit: sem meta.data o
        garimpo diz que nao sabe, em vez de chutar um dia e escolher achando que esta em dia."""
        for p in ({"meta": {}}, {}, {"meta": {"data": ""}}, {"meta": {"data": "ontem"}}, {"meta": {"data": None}}):
            self.assertEqual(S.data_fonte(p), "", p)


class TestOAvisoDeColetaVelha(unittest.TestCase):
    def test_coleta_de_ontem_na_rodada_da_madrugada_esta_em_dia(self):
        self.assertEqual(S.aviso_velho("2026-11-25", t("2026-11-26", 1)), u"")

    def test_coleta_velha_avisa_com_a_data_os_dias_e_quem_coleta(self):
        av = S.aviso_velho("2026-11-25", t("2026-11-28"))
        self.assertIn(u"coleta velha", av)
        self.assertIn(u"2026-11-25", av)
        self.assertIn(u"3 dias", av)
        self.assertIn(u"coletor/coletar.js", av)
        self.assertIn(u"npm install", av)

    def test_a_trava_nao_pode_afrouxar_na_borda(self):
        u"""Abaixo de MAX_HORAS_FONTE nao avisa; a partir dele avisa. A conta e do inicio do dia da
        coleta, que e como a coleta chega (data sem hora)."""
        self.assertEqual(S.aviso_velho("2026-11-25", t("2026-11-25", S.MAX_HORAS_FONTE - 1)), u"")
        self.assertIn(u"coleta velha", S.aviso_velho("2026-11-25", t("2026-11-25", S.MAX_HORAS_FONTE)))

    def test_sem_data_avisa_e_diz_o_que_rodar_a_mao(self):
        av = S.aviso_velho("")
        self.assertIn(u"não achei a data da coleta", av)
        self.assertIn(u"fonte_meta.py", av)

    def test_o_aviso_nao_fala_de_maquina_de_ninguem(self):
        u"""Na fonte antiga o aviso mandava conferir um PC que publicava o dado as 21h. Aqui quem
        coleta e o proprio garimpo, e um aviso que manda olhar uma maquina que nao existe e pior
        que aviso nenhum: manda a pessoa procurar o problema no lugar errado."""
        for av in (S.aviso_velho("2026-11-25", t("2026-11-28")), S.aviso_velho("")):
            for termo in (u"21h", u"PC Windows", u"Daily", u"ligado"):
                self.assertNotIn(termo, av, termo)


if __name__ == "__main__":
    unittest.main()
