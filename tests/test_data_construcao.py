# -*- coding: utf-8 -*-
"""A oferta sobe para o dia em que trabalharam nela, não para o dia em que ela nasceu.

Construções são agrupadas por dia. O dia vinha só do histórico do ticket da própria oferta, e o
entregável completo, os bônus e os order bumps são tickets SEPARADOS (compl-, bonus-, bump-). Então o
operador produzia os bumps de nove ofertas e nenhuma se mexia na tela: continuavam no dia em que
foram construídas, semanas atrás, e ele tinha que caçar uma a uma.

A regra passa a ser a que o subtítulo da tela já prometia: o dia da última atividade, contando a
oferta e tudo que sai dela.
"""
import os, sys, tempfile, unittest

for k in ("FILA_DIR", "OFERTAS_DIR", "LOGS_DIR"):
    os.environ.setdefault(k, tempfile.mkdtemp())
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from painel import telas


def t(id_, *passos):
    """Ticket com histórico: cada passo é ('inicio', 'fim') ou só o início."""
    return {"id": id_, "oferta": "x", "entrada": {}, "fluxo": "construir-oferta", "estado": "concluido", "passo": 0,
            "historico": [{"nome": "p%d" % i, "inicio": a, "fim": b, "ok": True} for i, (a, b) in enumerate(passos)]}


OFERTA = t("constr-x", ("2026-09-17 03:00:00", "2026-09-17 09:00:00"))


class TestDataDoGrupo(unittest.TestCase):
    def test_sem_derivado_e_o_dia_da_propria_oferta(self):
        self.assertEqual(telas._data_ticket(OFERTA), "2026-09-17")

    def test_bump_produzido_hoje_traz_a_oferta_para_hoje(self):
        bump = t("bump-x", ("2026-10-01 20:00:00", "2026-10-01 23:30:00"))
        self.assertEqual(telas._data_ticket(OFERTA, [bump]), "2026-10-01")

    def test_vale_para_entregavel_bonus_e_criativo_tambem(self):
        for i in ("compl-x", "bonus-x", "criat-x-01", "rbump-x"):   # o tbump- tem teste próprio: não move
            d = t(i, ("2026-09-30 10:00:00", "2026-09-30 11:00:00"))
            self.assertEqual(telas._data_ticket(OFERTA, [d]), "2026-09-30", i)

    def test_o_derivado_mais_novo_e_quem_manda(self):
        velho = t("compl-x", ("2026-09-20 10:00:00", "2026-09-20 11:00:00"))
        novo = t("bump-x", ("2026-10-01 08:00:00", "2026-10-01 09:00:00"))
        self.assertEqual(telas._data_ticket(OFERTA, [velho, novo]), "2026-10-01")
        self.assertEqual(telas._data_ticket(OFERTA, [novo, velho]), "2026-10-01")

    def test_derivado_mais_velho_que_a_oferta_nao_puxa_para_tras(self):
        """Quem manda é a atividade mais RECENTE: um derivado antigo não rebaixa a oferta."""
        antigo = t("compl-x", ("2026-09-10 10:00:00", "2026-09-10 11:00:00"))
        self.assertEqual(telas._data_ticket(OFERTA, [antigo]), "2026-09-17")

    def test_a_traducao_dos_bumps_para_ler_nao_move_a_oferta(self):
        """tbump- só traduz a copy para o operador ler: não é produção, e uma leva dele empilhou 22
        ofertas no mesmo dia, que é o amontoado que esta regra existe para desfazer."""
        tb = t("tbump-x", ("2026-10-01 10:00:00", "2026-10-01 10:05:00"))
        self.assertEqual(telas._data_ticket(OFERTA, [tb]), "2026-09-17")

    def test_mas_o_refazer_bumps_move(self):
        """rbump- reescreve o documento de bumps, e é dele que sai a escolha que o operador faz."""
        rb = t("rbump-x", ("2026-10-01 10:00:00", "2026-10-01 11:00:00"))
        self.assertEqual(telas._data_ticket(OFERTA, [rb]), "2026-10-01")

    def test_derivado_na_fila_sem_historico_nao_conta(self):
        """Ticket criado e ainda sem rodar não é atividade: senão a oferta subiria sem nada ter acontecido."""
        self.assertEqual(telas._data_ticket(OFERTA, [{"id": "bump-x", "historico": []}]), "2026-09-17")

    def test_passo_que_comecou_e_nao_terminou_conta(self):
        rodando = {"id": "bump-x", "historico": [{"nome": "p0", "inicio": "2026-10-01 22:00:00", "fim": None}]}
        self.assertEqual(telas._data_ticket(OFERTA, [rodando]), "2026-10-01")


class TestMarcaNoCartao(unittest.TestCase):
    def test_o_cartao_diz_quando_a_oferta_e_de_outro_dia(self):
        bump = t("bump-x", ("2026-10-01 20:00:00", "2026-10-01 23:30:00"))
        html = telas._item_construcao(OFERTA, dia_do_grupo=telas._data_ticket(OFERTA, [bump]))
        self.assertIn(u"construída em 17/09", html)

    def test_sem_marca_quando_o_dia_e_o_dela(self):
        html = telas._item_construcao(OFERTA, dia_do_grupo="2026-09-17")
        self.assertNotIn(u"construída em", html)

    def test_sem_dia_do_grupo_continua_funcionando(self):
        """A tela de Início usa o mesmo cartão sem agrupar por dia."""
        self.assertNotIn(u"construída em", telas._item_construcao(OFERTA))


if __name__ == "__main__":
    unittest.main()
