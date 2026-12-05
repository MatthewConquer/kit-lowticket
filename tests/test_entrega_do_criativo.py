# -*- coding: utf-8 -*-
u"""O ENTREGA.md tem UMA linha por criativo, e a revisao troca a linha em vez de empilhar outra.

Medido em 18/11/2026, na primeira vez que o fluxo revisar-criativo rodou ao vivo (dois tickets, 261 s
e 268 s): o p_entrega sempre acrescentava a linha e nunca olhava se ela ja existia. Em
"TESTE - Criativos/ENTREGA.md" o criativo 90-fase0-trocar-take saiu com a MESMA linha duas vezes,
byte por byte, e cada revisao nova poe mais uma. O ENTREGA.md e o que o operador le para saber o que
entregar: num editor que revisa o mesmo criativo dez vezes, sao dez linhas iguais e nenhuma diz qual
valeu.

Estes testes montam pasta sintetica em tempfile.mkdtemp(): nenhum toca /home/agentes/ofertas.
"""
import contextlib
import io
import json
import os
import shutil
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

from construcao import criativo_passo as P


class Base(unittest.TestCase):
    def setUp(self):
        self.od = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.od, ignore_errors=True)
        self._dur = P._dur
        P._dur = lambda caminho: 10.0
        self.addCleanup(self._devolver)

    def _devolver(self):
        P._dur = self._dur

    def criativo(self, pasta, nome):
        cd = os.path.join(self.od, u"Criativos", pasta)
        os.makedirs(cd)
        with io.open(os.path.join(cd, u"meta.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps({u"nome": nome}, ensure_ascii=False))
        with io.open(os.path.join(cd, u"final.mp4"), "w", encoding="utf-8") as f:
            f.write(u"x")
        return cd

    def qa(self, cd, observacoes):
        with io.open(os.path.join(cd, u"_qa.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps({u"duracao": 10.0, u"observacoes": observacoes}, ensure_ascii=False))

    def entregar(self, cd):
        with contextlib.redirect_stdout(io.StringIO()):
            self.assertEqual(P.p_entrega(self.od, cd), 0)

    def entrega_md(self):
        with io.open(os.path.join(self.od, u"ENTREGA.md"), encoding="utf-8") as f:
            return f.read()

    def linhas(self):
        u"""Só as linhas de criativo, na ordem em que estão no arquivo."""
        return [l for l in self.entrega_md().split(u"\n") if l.startswith(u"- Criativo ")]

    def do_criativo(self, pasta):
        return [l for l in self.linhas() if u": Criativos/%s/" % pasta in l]


class TestUmaLinhaPorCriativo(Base):
    def test_duas_entregas_do_mesmo_criativo_deixam_uma_linha(self):
        cd = self.criativo(u"01-um", u"Um")
        self.entregar(cd)
        self.entregar(cd)
        self.assertEqual(len(self.do_criativo(u"01-um")), 1, self.entrega_md())

    def test_tres_entregas_tambem_deixam_uma(self):
        u"""O que a revisao faz de verdade: producao, revisao 1, revisao 2."""
        cd = self.criativo(u"01-um", u"Um")
        for _ in range(3):
            self.entregar(cd)
        self.assertEqual(len(self.do_criativo(u"01-um")), 1, self.entrega_md())

    def test_a_linha_que_fica_e_a_nova(self):
        cd = self.criativo(u"01-um", u"Um")
        self.qa(cd, [])
        self.entregar(cd)
        self.qa(cd, [u"bloco longo", u"resolucao errada"])
        self.entregar(cd)
        linha = self.do_criativo(u"01-um")
        self.assertEqual(len(linha), 1, self.entrega_md())
        self.assertIn(u"2 observação(ões)", linha[0])
        self.assertNotIn(u"sem observações", linha[0])

    def test_a_primeira_entrega_continua_acrescentando(self):
        cd = self.criativo(u"01-um", u"Um")
        self.entregar(cd)
        self.assertEqual(len(self.do_criativo(u"01-um")), 1)
        self.assertIn(u"## Criativos", self.entrega_md())


class TestNaoMexeNosOutros(Base):
    def test_a_entrega_de_um_criativo_nao_mexe_na_linha_de_outro(self):
        a = self.criativo(u"01-a", u"A")
        b = self.criativo(u"02-b", u"B")
        self.entregar(a)
        self.entregar(b)
        linha_b = self.do_criativo(u"02-b")
        self.qa(a, [u"uma observacao"])
        self.entregar(a)
        self.assertEqual(self.do_criativo(u"02-b"), linha_b)
        self.assertEqual(len(self.do_criativo(u"01-a")), 1)

    def test_a_ordem_das_linhas_e_preservada_ao_substituir(self):
        a, b, c = (self.criativo(p, n) for p, n in ((u"01-a", u"A"), (u"02-b", u"B"), (u"03-c", u"C")))
        for cd in (a, b, c):
            self.entregar(cd)
        self.qa(b, [u"x"])
        self.entregar(b)
        self.assertEqual([l.split(u":")[0] for l in self.linhas()],
                         [u"- Criativo A", u"- Criativo B", u"- Criativo C"])
        self.assertIn(u"Criativos/02-b/", self.linhas()[1])
        self.assertIn(u"1 observação(ões)", self.linhas()[1])
        self.entregar(a)
        self.assertEqual([u"Criativos/01-a/" in self.linhas()[0], u"Criativos/02-b/" in self.linhas()[1],
                          u"Criativos/03-c/" in self.linhas()[2]], [True, True, True])

    def test_o_resto_do_arquivo_fica_como_estava(self):
        u"""O ENTREGA.md tambem tem o cabecalho e secoes que o agente da construcao escreveu."""
        cd = self.criativo(u"01-um", u"Um")
        with io.open(os.path.join(self.od, u"ENTREGA.md"), "w", encoding="utf-8") as f:
            f.write(u"# ENTREGA: oferta\n\ntexto do agente\n\n## Criativos\n"
                    u"- Criativo Um: Criativos/01-um/final.mp4 (9.0 s, sem observações)\n"
                    u"- Criativo Dois: Criativos/02-dois/final.mp4 (8.0 s, sem observações)\n\n## Outra secao\nfim\n")
        self.entregar(cd)
        txt = self.entrega_md()
        self.assertTrue(txt.startswith(u"# ENTREGA: oferta\n\ntexto do agente\n\n## Criativos\n"), txt)
        self.assertIn(u"- Criativo Dois: Criativos/02-dois/final.mp4 (8.0 s, sem observações)\n", txt)
        self.assertIn(u"\n## Outra secao\nfim\n", txt)
        self.assertEqual(len(self.do_criativo(u"01-um")), 1, txt)
        self.assertIn(u"(10.0 s,", self.do_criativo(u"01-um")[0])
        self.assertLess(txt.index(u"Criativos/01-um/"), txt.index(u"Criativos/02-dois/"))

    def test_slug_que_e_prefixo_de_outro_nao_se_confunde(self):
        a = self.criativo(u"01-a", u"A")
        ab = self.criativo(u"01-a-b", u"AB")
        self.entregar(ab)
        self.entregar(a)
        self.assertEqual(len(self.do_criativo(u"01-a")), 1)
        self.assertEqual(len(self.do_criativo(u"01-a-b")), 1)
        self.qa(a, [u"x"])
        self.entregar(a)
        self.assertEqual(len(self.do_criativo(u"01-a-b")), 1)
        self.assertIn(u"sem observações", self.do_criativo(u"01-a-b")[0])

    def test_nome_com_dois_pontos_tambem_e_reconhecido(self):
        cd = self.criativo(u"01-um", u"Antes: depois")
        self.entregar(cd)
        self.entregar(cd)
        self.assertEqual(len(self.do_criativo(u"01-um")), 1, self.entrega_md())


class TestLixoQueJaExiste(Base):
    def test_a_pilha_de_linhas_iguais_do_passado_vira_uma(self):
        u"""O estrago de antes do conserto: 18/11 deixou duas, a producao mais duas revisoes deixa tres."""
        cd = self.criativo(u"01-um", u"Um")
        b = self.criativo(u"02-b", u"B")
        velha = u"- Criativo Um: Criativos/01-um/final.mp4 (74.2 s, 1 observação(ões), ver _qa.md)\n"
        with io.open(os.path.join(self.od, u"ENTREGA.md"), "w", encoding="utf-8") as f:
            f.write(u"## Criativos\n" + velha + u"- Criativo B: Criativos/02-b/final.mp4 (8.0 s, sem observações)\n" + velha + velha)
        self.entregar(cd)
        self.assertEqual(len(self.do_criativo(u"01-um")), 1, self.entrega_md())
        self.assertEqual(len(self.do_criativo(u"02-b")), 1)
        self.assertEqual(self.linhas()[0][:14], u"- Criativo Um:", self.entrega_md())

    def test_o_ugc_tambem_e_uma_linha_so(self):
        cd = os.path.join(self.od, u"Criativos", u"06-ugc")
        os.makedirs(cd)
        with io.open(os.path.join(cd, u"ugc.mp4"), "w", encoding="utf-8") as f:
            f.write(u"x")
        self.entregar(cd)
        self.entregar(cd)
        self.assertEqual(len(self.do_criativo(u"06-ugc")), 1, self.entrega_md())
        self.assertIn(u"/ugc.mp4", self.do_criativo(u"06-ugc")[0])


if __name__ == "__main__":
    unittest.main()
