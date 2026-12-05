# -*- coding: utf-8 -*-
u"""A conferencia de procedencia de vocabulario de copy de criativo.

O defeito que ela existe para pegar: palavra que entra na copy sem estar na fonte, e palavra que
entra vinda do texto de analise em vez da fala da persona. Em 06/10/2026 tres copys de criativo do
RDS Rural sairam com 6 a 8 termos da fala da persona contra 41 a 48 so de analise, e uma delas
inventou "betoneira", que nao existe em nenhuma tabela.
"""
import io
import os
import shutil
import tempfile
import unittest

from construcao import procedencia_vocabulario as P


CONCEPCAO = u"""# TABELA DA CONCEPCAO: oferta de teste

**Dor Principal**
Tudo que existe pronto e urbano. Ela acha folha de canteiro de obra, de fabrica, de andaime e de
empilhadeira.

**Fala da Persona**
"Rapaz, tudo que tem pronto e de obra e de fabrica, pra roca nao tem nada."
"Eu ja falei mil vezes pra nao subir na carreta e o cara sobe do mesmo jeito."

**Pensamento Interno**
"Metade do pessoal nao le direito, se nao for desenho nao entra."
"""

OFERTA = u"""# TABELA DA OFERTA

## 4. VANTAGENS

Todo material pronto de RDS que existe hoje e urbano, de obra, andaime e empilhadeira.

## 3. COMPOSICAO DO PRODUTO PRINCIPAL

Dez guias: maquinas agricolas, animais e peconhentos, motosserra.
"""


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.concepcao = os.path.join(self.dir, u"01-concepcao.md")
        self.oferta = os.path.join(self.dir, u"02-oferta.md")
        with io.open(self.concepcao, "w", encoding="utf-8") as f:
            f.write(CONCEPCAO)
        with io.open(self.oferta, "w", encoding="utf-8") as f:
            f.write(OFERTA)

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def conferir(self, copy):
        caminho = os.path.join(self.dir, u"copy.txt")
        with io.open(caminho, "w", encoding="utf-8") as f:
            f.write(copy)
        return P.conferir(caminho, self.concepcao, self.oferta)

    def situacao(self, linhas, termo):
        for sit, palavra, onde in linhas:
            if P.radical(palavra) == P.radical(termo):
                return sit
        return None


class TestProcedencia(Base):
    def test_palavra_da_fala_da_persona_e_FALA(self):
        l = self.conferir(u"Rapaz, o cara sobe na carreta de novo.")
        self.assertEqual(u"FALA", self.situacao(l, u"carreta"))
        self.assertEqual(u"FALA", self.situacao(l, u"Rapaz"))

    def test_palavra_so_de_analise_e_ANALISE(self):
        u"""andaime so existe na Dor Principal e nas Vantagens, nunca na boca dela."""
        l = self.conferir(u"Essa folha e de andaime.")
        self.assertEqual(u"ANALISE", self.situacao(l, u"andaime"))

    def test_palavra_fora_das_tabelas_e_AUSENTE(self):
        l = self.conferir(u"No terceiro ja vem betoneira.")
        self.assertEqual(u"AUSENTE", self.situacao(l, u"betoneira"))

    def test_fala_ganha_de_analise_quando_a_palavra_esta_nos_dois(self):
        u"""obra aparece na Dor Principal e na fala dela: a fala e a procedencia melhor."""
        l = self.conferir(u"Tudo que tem pronto e de obra.")
        self.assertEqual(u"FALA", self.situacao(l, u"obra"))

    def test_plural_casa_com_singular(self):
        l = self.conferir(u"Sao varias carretas.")
        self.assertEqual(u"FALA", self.situacao(l, u"carretas"))

    def test_palavra_funcional_nao_e_cobrada(self):
        l = self.conferir(u"E que a gente fala com eles sobre isso.")
        for comum in (u"que", u"com", u"sobre", u"isso"):
            self.assertIsNone(self.situacao(l, comum),
                              u"%s e palavra funcional e nao devia ser cobrada" % comum)

    def test_cada_termo_aparece_uma_vez_so(self):
        l = self.conferir(u"carreta carreta carretas")
        achados = [p for s, p, o in l if P.radical(p) == P.radical(u"carreta")]
        self.assertEqual(1, len(achados))

    def test_resumo_conta_as_tres_situacoes(self):
        l = self.conferir(u"Rapaz, isso aqui e de andaime e tem betoneira.")
        r = P.resumo(l)
        self.assertEqual(1, r[u"FALA"])
        self.assertEqual(1, r[u"ANALISE"])
        self.assertEqual(1, r[u"AUSENTE"])

    def test_campo_de_origem_vem_junto(self):
        l = self.conferir(u"O cara sobe na carreta.")
        for sit, palavra, onde in l:
            if P.radical(palavra) == P.radical(u"carreta"):
                self.assertEqual(u"Fala da Persona", onde)
                break
        else:
            self.fail(u"carreta nao apareceu na conferencia")


class TestTeto(Base):
    u"""O teto existe para a conferencia reprovar sozinha, sem alguem ler a lista."""

    def test_copy_so_de_analise_reprova_no_teto_de_fala(self):
        l = self.conferir(u"Folha de andaime e de empilhadeira, com motosserra.")
        self.assertFalse(P.passa(l, minimo_fala=2))

    def test_copy_com_fala_suficiente_passa(self):
        l = self.conferir(u"Rapaz, o cara sobe na carreta e o pessoal nao le, tem que ser desenho.")
        self.assertTrue(P.passa(l, minimo_fala=2))

    def test_ausente_derruba_mesmo_com_fala_suficiente(self):
        l = self.conferir(u"Rapaz, o cara sobe na carreta, e o desenho tem betoneira.")
        self.assertFalse(P.passa(l, minimo_fala=2, maximo_ausente=0))


if __name__ == "__main__":
    unittest.main()
