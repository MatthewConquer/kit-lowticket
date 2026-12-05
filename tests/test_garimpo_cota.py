# -*- coding: utf-8 -*-
u"""A cota diaria do garimpo: 30 concepcoes, e a cota vazia de um status completa com o outro.

Antes a cota era 5 escalando + 15 rodando, e o `falta` so completava para o lado do rodando. Com um
payload de 52 ofertas ESCALANDO ainda nao avaliadas e nenhuma rodando nova, o lote saiu com 14 em
vez de 20: as 52 ficaram na prateleira porque a cota de escalando era 5 e a sobra de rodando nunca
era preenchida com escalando. O que segurava o garimpo quase nunca era o teto: era esse desvio de um
lado so.

Os dois status desta fonte sao `escalando` e `rodando`, derivados pelo `garimpo/fonte_meta.py`. A
Biblioteca de Anuncios nao tem catalogo de pagina publicada, entao nao existe aqui pagina sem
anuncio: o antigo terceiro status saiu junto com a fonte velha.
"""
from __future__ import unicode_literals
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from garimpo import selecionar as S


def oferta(i, status, score=None):
    return {"url": "https://of%03d.exemplo.com/p" % i, "d": "of%03d.exemplo.com" % i,
            "slug": "p", "titulo": "Oferta %03d" % i, "status": status,
            "score": 1000 - i if score is None else score, "max_days": 10,
            "advertisers": ["Anunciante %d" % i], "ads": [], "op": "1"}


def payload(n_esc, n_rod):
    offers = [oferta(i, "escalando") for i in range(n_esc)]
    offers += [oferta(100 + i, "rodando") for i in range(n_rod)]
    return {"meta": {"data": "2026-12-03"}, "offers": offers}


class TestACotaDiaria(unittest.TestCase):
    def test_a_cota_total_e_30(self):
        self.assertEqual(sum(S.COTAS.values()), 30)

    def test_so_existem_os_dois_status_da_fonte(self):
        u"""So oferta com anuncio no ar entra, e esta fonte so tem essas duas. Mexer no teto nao
        reabre um terceiro status: o `escolher` e o aviso do Telegram iterariam sobre ele."""
        self.assertEqual(sorted(S.COTAS), ["escalando", "rodando"])

    def test_com_estoque_dos_dois_o_lote_sai_com_30(self):
        esc = payload(40, 40)
        escolha, _ = S.escolher(esc, {})
        self.assertEqual(len(escolha), 30)

    def test_so_escalando_no_estoque_ainda_da_30(self):
        u"""O caso real de 27/11/2026: 52 escalando novas, zero rodando nova."""
        esc = payload(52, 0)
        escolha, _ = S.escolher(esc, {})
        self.assertEqual(len(escolha), 30)
        self.assertEqual({c["status"] for c in escolha}, {"escalando"})

    def test_so_rodando_no_estoque_ainda_da_30(self):
        u"""O lado que ja funcionava antes: a cota vazia de escalando completava com rodando."""
        esc = payload(0, 52)
        escolha, _ = S.escolher(esc, {})
        self.assertEqual(len(escolha), 30)
        self.assertEqual({c["status"] for c in escolha}, {"rodando"})

    def test_estoque_menor_que_a_cota_leva_tudo_sem_repetir(self):
        esc = payload(4, 7)
        escolha, _ = S.escolher(esc, {})
        self.assertEqual(len(escolha), 11)
        self.assertEqual(len({c["url"] for c in escolha}), 11)

    def test_o_que_ja_foi_avaliado_nunca_volta(self):
        esc = payload(40, 40)
        ja = dict((S.norm(o["url"]), 1) for o in esc["offers"][:35])
        escolha, _ = S.escolher(esc, ja)
        self.assertEqual(len(escolha), 30)
        self.assertFalse([c for c in escolha if S.norm(c["url"]) in ja])

    def test_escalando_tem_preferencia_quando_sobra_dos_dois(self):
        u"""Escalando e o estoque mais caro: se a sobra tem dos dois, ela entra antes do rodando."""
        esc = payload(40, 40)
        escolha, _ = S.escolher(esc, {})
        n_esc = len([c for c in escolha if c["status"] == "escalando"])
        self.assertGreaterEqual(n_esc, S.COTAS["escalando"])

    def test_dentro_de_cada_status_a_ordem_e_por_score(self):
        esc = payload(40, 0)
        esc["offers"][7]["score"] = 99999
        escolha, _ = S.escolher(esc, {})
        self.assertEqual(escolha[0]["url"], esc["offers"][7]["url"])

    def test_os_disponiveis_contam_o_estoque_inteiro_nao_a_cota(self):
        u"""O aviso do Telegram explica a falta com este numero: ele e o estoque, nao o escolhido."""
        esc = payload(52, 3)
        _, disp = S.escolher(esc, {})
        self.assertEqual(disp["escalando"], 52)
        self.assertEqual(disp["rodando"], 3)


if __name__ == "__main__":
    unittest.main()
