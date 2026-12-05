# -*- coding: utf-8 -*-
u"""O fluxo que escreve a copy do criativo, na aba, depois dos takes e com um modo escolhido.

Um passo só, de agente. O que se decide por código já foi decidido antes dele: o painel rodou a busca
no banco do modo escolhido e gravou o pedido, com UMA copy do banco apontada por criativo a escrever.
O agente lê a copy inteira de cada modelo, olha a folha de contato dos takes para saber o que o
material mostra, e reescreve frase a frase.

O que o prompt não pode perder, porque cada uma destas regras já custou um erro:

  OLHAR os takes       copy escrita sem ver o material é copy que o material não ilustra. A frase
                       "são mais de 240 folhas" caiu sobre um plano de multidão por causa disso.
  UMA copy por vez     modelar é reescrever UMA copy frase a frase, nunca escrever sobre a média de
                       várias. Regra do operador, e é o que separa modelagem de paráfrase.
  o tamanho do modelo  a mediana de palavras vai de 72 a 315 POR OFERTA: mirar na média do banco erra
                       nas duas pontas.
  nada reconhecível    nenhuma sequência longa da copy do banco pode sobreviver.
  nenhum número novo   volume, prova e prazo são os da nossa oferta, não os do modelo.
"""
import io
import json
import os
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOME = u"escrever-copy-criativo.json"


def fluxo():
    with io.open(os.path.join(RAIZ, u"fluxos", NOME), encoding="utf-8") as f:
        return json.load(f)


def bruto():
    with io.open(os.path.join(RAIZ, u"fluxos", NOME), encoding="utf-8") as f:
        return f.read()


class TestFluxo(unittest.TestCase):
    def test_existe_e_tem_um_passo_de_agente(self):
        fl = fluxo()
        self.assertEqual(fl[u"nome"], u"escrever-copy-criativo")
        self.assertEqual(len(fl[u"passos"]), 1)
        self.assertEqual(fl[u"passos"][0][u"tipo"], u"claude")

    def test_espera_o_arquivo_das_copys(self):
        p = fluxo()[u"passos"][0]
        self.assertEqual(p[u"saida_esperada"], [u"{saida_copys}"])

    def test_o_prompt_manda_olhar_a_folha_de_contato_dos_takes(self):
        u"""É o que o operador mandou mudar: a copy nasce depois dos takes, cabendo neles."""
        t = fluxo()[u"passos"][0][u"prompt"]
        self.assertIn(u"folha-contato", t)
        self.assertIn(u"_inventario", t)
        self.assertIn(u"OLHE", t)

    def test_o_prompt_manda_modelar_uma_copy_por_vez(self):
        u"""A regra do operador: modelar e reescrever UMA copy frase a frase, nunca escrever sobre a
        media de varias. O prompt tem de dizer as duas metades, a que manda e a que proibe."""
        t = fluxo()[u"passos"][0][u"prompt"]
        self.assertIn(u"UMA copy", t)
        self.assertIn(u"frase a frase", t)
        self.assertIn(u"Não escreva sobre a média", t)
        self.assertIn(u"não o parafraseie", t)

    def test_o_prompt_amarra_o_tamanho_ao_modelo(self):
        t = fluxo()[u"passos"][0][u"prompt"]
        self.assertIn(u"palavras_alvo", t)

    def test_o_prompt_proibe_sobrar_frase_reconhecivel(self):
        t = fluxo()[u"passos"][0][u"prompt"]
        self.assertIn(u"5 palavras seguidas", t)

    def test_o_prompt_proibe_numero_novo(self):
        t = fluxo()[u"passos"][0][u"prompt"]
        self.assertIn(u"número", t)
        self.assertIn(u"nossa oferta", t)

    def test_o_prompt_proibe_falar_de_valor(self):
        t = fluxo()[u"passos"][0][u"prompt"]
        self.assertIn(u"não fala de preço", t)
        self.assertIn(u"almoço", t)

    def test_o_prompt_nao_manda_mais_tirar_preco_da_oferta(self):
        u"""Antes a regra do número novo mandava usar o preço da NOSSA oferta. Agora não há preço na
        narração nenhuma, então mandar ler o preço era mandar escrever o que vai ser apontado."""
        t = fluxo()[u"passos"][0][u"prompt"]
        self.assertNotIn(u"prazo e preço são os da", t)

    def test_o_prompt_exige_cta_no_fim(self):
        t = fluxo()[u"passos"][0][u"prompt"]
        self.assertIn(u"CTA", t)
        self.assertIn(u"Saiba Mais", t)
        self.assertIn(u"destino", t)

    def test_cada_copy_diz_de_onde_veio(self):
        u"""Sem a procedência eu não consigo defender a escolha do modelo nem ver quando ela errou."""
        t = fluxo()[u"passos"][0][u"prompt"]
        self.assertIn(u"de qual criativo do banco", t)

    def test_sem_travessao_no_prompt_nem_no_aviso(self):
        u"""Regra da casa, e o prompt que usa travessão ensina o agente a usar."""
        b = bruto()
        for mau in (u"—", u"–"):
            self.assertNotIn(mau, b, mau)

    def test_o_aviso_diz_o_que_esta_acontecendo(self):
        p = fluxo()[u"passos"][0]
        self.assertTrue(p.get(u"aviso"))
        self.assertIn(u"copy", p[u"aviso"].lower())

    def test_o_preambulo_situa_o_agente_sem_contar_a_historia_toda(self):
        fl = fluxo()
        self.assertIn(u"{oferta_dir}", fl[u"preambulo"])
        self.assertLess(len(fl[u"preambulo"]), 1800)


class TestVariaveis(unittest.TestCase):
    u"""O que o fluxo lê do ticket. Variável sem quem a preencha vira texto cru no prompt."""

    ESPERADAS = (u"{oferta_dir}", u"{pedido}", u"{saida_copys}", u"{quantas}", u"{nome_modo}")

    def test_so_usa_variavel_que_o_painel_preenche(self):
        import re
        b = bruto()
        usadas = set(re.findall(r"\{[a-z_]+\}", b))
        self.assertTrue(usadas)
        for v in usadas:
            self.assertIn(v, self.ESPERADAS, u"variável não prevista no fluxo: %s" % v)

    def test_usa_todas_as_que_precisa(self):
        b = bruto()
        for v in (u"{pedido}", u"{saida_copys}", u"{oferta_dir}"):
            self.assertIn(v, b, v)


if __name__ == "__main__":
    unittest.main()
