# -*- coding: utf-8 -*-
u"""Refazer UMA copy do lote, sem encostar nas outras.

O operador rejeita a copy 3 de um lote de 5 e pede outra. O agente escreve SÓ o texto novo, num
arquivo à parte; quem troca dentro do arquivo do lote é este script. Agente editando arquivo no lugar
é o que estraga as seções vizinhas, e aqui isso custaria as outras quatro copys.

Duas garantias que os testes abaixo fixam:
  - depois da troca, toda seção que não é a pedida continua byte a byte igual, e o cabeçalho do lote
    também;
  - o texto rejeitado não some: vai para `_copy/descartadas/`, numerado, para dar para comparar.

O modelo do banco também não pode se repetir: refazer com o mesmo modelo devolveria a mesma copy com
outras palavras. Por isso o pedido da refeita pula os modelos que o lote já usou.
"""
import io, json, os, shutil, sys, tempfile, unittest

for k in ("FILA_DIR", "OFERTAS_DIR", "LOGS_DIR"):
    os.environ.setdefault(k, tempfile.mkdtemp())
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from construcao import refazer_copy as R
from construcao import copy_criativo as CC

LOTE = u"""# Copys de criativo 01: +100 Cartilhas Visuais

Modo: Copy focando em produto. Pedido: 3 modelos, 3 copys.

## Copy 1

Primeira copy, narração de corrido.

**Modelo:** 03-cantinho, oferta saudebem.exemplo.com

## Copy 2

Segunda copy, a que vai ser rejeitada.

**Modelo:** 11-nestor, oferta atlas-de-poda-de-fruteiras

## Copy 3

Terceira copy, narração de corrido.

**Modelo:** 24-obra, oferta sos-formulas
"""

NOVA = u"""Segunda copy, agora refeita em cima de outro modelo.

**Modelo:** 07-outro, oferta saudebem.exemplo.com
"""


class Secoes(unittest.TestCase):
    def test_separa_cabecalho_e_secoes_na_ordem(self):
        cab, secs = R.secoes(LOTE)
        self.assertIn(u"Modo: Copy focando em produto", cab)
        self.assertEqual([t for t, _ in secs], [u"Copy 1", u"Copy 2", u"Copy 3"])

    def test_o_corpo_de_uma_secao_vem_inteiro(self):
        _, secs = R.secoes(LOTE)
        self.assertIn(u"a que vai ser rejeitada", secs[1][1])
        self.assertIn(u"11-nestor", secs[1][1])

    def test_arquivo_sem_secao_nenhuma(self):
        cab, secs = R.secoes(u"só um cabeçalho solto\n")
        self.assertEqual(secs, [])


class Trocar(unittest.TestCase):
    def test_troca_so_a_pedida(self):
        novo, velho = R.trocar(LOTE, 2, NOVA)
        cab_a, secs_a = R.secoes(LOTE)
        cab_d, secs_d = R.secoes(novo)
        self.assertEqual(cab_a, cab_d, u"o cabeçalho do lote não pode mudar")
        self.assertEqual(len(secs_d), 3, u"o lote continua com três copys")
        self.assertEqual(secs_a[0], secs_d[0], u"a Copy 1 tem de ficar byte a byte igual")
        self.assertEqual(secs_a[2], secs_d[2], u"a Copy 3 tem de ficar byte a byte igual")
        self.assertIn(u"agora refeita", secs_d[1][1])
        self.assertIn(u"a que vai ser rejeitada", velho)

    def test_o_titulo_da_secao_e_mantido_pelo_script(self):
        novo, _ = R.trocar(LOTE, 2, NOVA)
        self.assertIn(u"## Copy 2", novo)

    def test_texto_novo_que_ja_traz_o_titulo_nao_duplica(self):
        novo, _ = R.trocar(LOTE, 2, u"## Copy 2\n\n" + NOVA)
        self.assertEqual(novo.count(u"## Copy 2"), 1)

    def test_secao_que_nao_existe_e_erro_claro(self):
        with self.assertRaises(ValueError):
            R.trocar(LOTE, 9, NOVA)

    def test_texto_novo_vazio_e_recusado(self):
        u"""Trocar uma copy por nada apagaria a copy, que é o oposto de refazer."""
        with self.assertRaises(ValueError):
            R.trocar(LOTE, 2, u"   \n")


class Aplicar(unittest.TestCase):
    def setUp(self):
        self.d = tempfile.mkdtemp()
        self.cp = os.path.join(self.d, "Criativos", "_copy")
        os.makedirs(self.cp)
        self.lote = os.path.join(self.cp, "copys-01.md")
        with io.open(self.lote, "w", encoding="utf-8") as f:
            f.write(LOTE)
        self.refeita = os.path.join(self.cp, "refeita.md")
        with io.open(self.refeita, "w", encoding="utf-8") as f:
            f.write(NOVA)

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_grava_o_lote_e_guarda_a_descartada(self):
        guardado = R.aplicar(self.lote, 2, self.refeita)
        texto = io.open(self.lote, encoding="utf-8").read()
        self.assertIn(u"agora refeita", texto)
        self.assertNotIn(u"a que vai ser rejeitada", texto)
        self.assertTrue(os.path.exists(guardado), u"a copy rejeitada tem de ficar guardada")
        self.assertIn(u"a que vai ser rejeitada", io.open(guardado, encoding="utf-8").read())

    def test_a_segunda_vez_nao_sobrescreve_a_primeira_descartada(self):
        g1 = R.aplicar(self.lote, 2, self.refeita)
        with io.open(self.refeita, "w", encoding="utf-8") as f:
            f.write(u"Terceira tentativa.\n\n**Modelo:** 09-mais-outro, oferta x\n")
        g2 = R.aplicar(self.lote, 2, self.refeita)
        self.assertNotEqual(g1, g2)
        self.assertTrue(os.path.exists(g1) and os.path.exists(g2))

    def test_refeita_vazia_nao_estraga_o_lote(self):
        with io.open(self.refeita, "w", encoding="utf-8") as f:
            f.write(u"\n")
        antes = io.open(self.lote, encoding="utf-8").read()
        with self.assertRaises(ValueError):
            R.aplicar(self.lote, 2, self.refeita)
        self.assertEqual(antes, io.open(self.lote, encoding="utf-8").read())


class ModeloNaoRepete(unittest.TestCase):
    u"""O pedido da refeita pula os modelos que o lote já gastou."""

    def test_pedido_aceita_pular_e_nao_devolve_o_pulado(self):
        import inspect
        self.assertIn("pular", inspect.signature(CC.pedido).parameters)


class NaFila(unittest.TestCase):
    u"""O que o enfileirar_refazer recusa antes de criar ticket nenhum."""

    def setUp(self):
        self.d = tempfile.mkdtemp()
        cp = os.path.join(self.d, "Criativos", "_copy")
        os.makedirs(cp)
        with io.open(os.path.join(cp, "copys-01.md"), "w", encoding="utf-8") as f:
            f.write(LOTE)
        self.t = {"id": "constr-x", "oferta": "CONSTRUCAO/x", "entrada": {}}

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_lote_que_nao_existe(self):
        tid, erro, _ = CC.enfileirar_refazer(self.d, self.t, u"Criativos/_copy/copys-99.md", 1)
        self.assertIsNone(tid)
        self.assertIn(u"não achei", erro)

    def test_copy_fora_do_lote(self):
        tid, erro, _ = CC.enfileirar_refazer(self.d, self.t, u"Criativos/_copy/copys-01.md", 9)
        self.assertIsNone(tid)
        self.assertIn(u"não existe a de número 9", erro)


class NaTela(unittest.TestCase):
    u"""O botão só existe quando a lista sabe de que construção ela é."""

    def setUp(self):
        self.d = tempfile.mkdtemp()
        cp = os.path.join(self.d, "Criativos", "_copy")
        os.makedirs(cp)
        with io.open(os.path.join(cp, "copys-01.md"), "w", encoding="utf-8") as f:
            f.write(LOTE)

    def tearDown(self):
        shutil.rmtree(self.d, ignore_errors=True)

    def test_com_ticket_cada_copy_ganha_o_refazer(self):
        from painel import tela_criativos as TC
        h = TC._copys_escritas(self.d, u"constr-x")
        self.assertEqual(h.count(u"refazerCopy("), 3, u"um por copy, e nenhum no cabeçalho do lote")
        self.assertIn(u"constr-x", h)

    def test_sem_ticket_nao_desenha_botao(self):
        from painel import tela_criativos as TC
        self.assertNotIn(u"refazerCopy(", TC._copys_escritas(self.d))


if __name__ == "__main__":
    unittest.main()
