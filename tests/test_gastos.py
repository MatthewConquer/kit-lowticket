# -*- coding: utf-8 -*-
u"""Que modelos o refazer tem de pular.

O caso que fez este teste existir (16/11/2026, primeira vez que o botão rodou de verdade): a copy 3
foi refeita em cima de `120-olavo-colmeano`; ao pedir para refazer DE NOVO, o sistema escolheu
`120-olavo-colmeano` outra vez. A lista de pulados saía só do pedido ORIGINAL do lote, e o
modelo que uma refeita anterior gastou não estava lá.

Gasto é tudo o que esta oferta já queimou naquele lote: o pedido original, o que está escrito no lote
agora, e o que foi para `descartadas/` (modelo que o operador rejeitou não volta).
"""
import io, json, os, shutil, sys, tempfile, unittest

for k in ("FILA_DIR", "OFERTAS_DIR", "LOGS_DIR"):
    os.environ.setdefault(k, tempfile.mkdtemp())
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from construcao import refazer_copy as RC
from construcao import copy_criativo as CC

LOTE = u"""# Copys de criativo 01

cabeçalho do lote.

## Copy 1

Primeira.

**Modelo:** 03-cantinho-do-estudante-770432, oferta saudebem.exemplo.com (Cantinho do Estudante)

## Copy 2

Segunda.

**Modelo:** 120-olavo-colmeano-325463, oferta atlas-de-manejo-de-colmeias
"""

DESCARTADA = u"""Texto rejeitado.

**Modelo:** 11-nestor-pomarez-836063, oferta atlas-de-poda-de-fruteiras
"""


class Slugs(unittest.TestCase):
    def test_tira_o_slug_da_linha_de_modelo(self):
        self.assertEqual(RC.modelos(u"**Modelo:** 120-olavo-colmeano-325463, oferta x"),
                         [u"120-olavo-colmeano-325463"])

    def test_um_por_secao_na_ordem(self):
        self.assertEqual(RC.modelos(LOTE),
                         [u"03-cantinho-do-estudante-770432", u"120-olavo-colmeano-325463"])

    def test_texto_sem_modelo_nenhum(self):
        self.assertEqual(RC.modelos(u"copy solta, sem procedência"), [])

    def test_linha_de_modelo_vazia_nao_vira_slug(self):
        self.assertEqual(RC.modelos(u"**Modelo:**\n"), [])


class Gastos(unittest.TestCase):
    def setUp(self):
        self.od = tempfile.mkdtemp()
        self.cp = os.path.join(self.od, "Criativos", "_copy")
        os.makedirs(os.path.join(self.cp, "descartadas"))
        self.lote = os.path.join(self.cp, "copys-01.md")
        with io.open(self.lote, "w", encoding="utf-8") as f:
            f.write(LOTE)
        with io.open(os.path.join(self.cp, "descartadas", "copys-01-copy-02-v1.md"), "w", encoding="utf-8") as f:
            f.write(DESCARTADA)

    def tearDown(self):
        shutil.rmtree(self.od, ignore_errors=True)

    def test_junta_pedido_lote_e_descartadas(self):
        ped = {"modelos": [{"slug": u"24-obra-descomplicada-465771"}]}
        g = CC.modelos_gastos(self.od, self.lote, ped)
        self.assertIn(u"24-obra-descomplicada-465771", g, u"o que o pedido original usou")
        self.assertIn(u"03-cantinho-do-estudante-770432", g, u"o que está no lote agora")
        self.assertIn(u"120-olavo-colmeano-325463", g, u"a refeita anterior também gastou")
        self.assertIn(u"11-nestor-pomarez-836063", g, u"modelo rejeitado não volta")

    def test_sem_pedido_ainda_le_o_lote(self):
        g = CC.modelos_gastos(self.od, self.lote, None)
        self.assertIn(u"120-olavo-colmeano-325463", g)

    def test_sem_descartadas_nao_quebra(self):
        shutil.rmtree(os.path.join(self.cp, "descartadas"))
        self.assertIn(u"03-cantinho-do-estudante-770432", CC.modelos_gastos(self.od, self.lote, None))

    def test_lote_que_nao_existe_devolve_o_do_pedido(self):
        g = CC.modelos_gastos(self.od, os.path.join(self.cp, "copys-99.md"),
                              {"modelos": [{"slug": u"x-1"}]})
        self.assertEqual(g, {u"x-1", u"11-nestor-pomarez-836063"})


if __name__ == "__main__":
    unittest.main()
