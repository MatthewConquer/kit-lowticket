# -*- coding: utf-8 -*-
u"""A política dos upsells: o que o dono não responde duas vezes.

A primeira rodada de produção devolveu 12 perguntas a ele. Relidas por quem pode respondê-las, 5
eram política da casa (valem igual para todo app), 3 eram técnicas (o agente decide), 1 não era da
fase (conserto da oferta de entrada) e só 3 eram de produto. Com vários upsells por semana, mandar
as 12 todas as vezes é o problema crescendo sozinho.

O arquivo `docs/POLITICA-UPSELL.md` responde as da casa uma vez. O passo `concepcao` lê antes de
escrever a Parte 10.2 e classifica cada ponto em política, técnica ou produto. E o que for da casa
e a política ainda não cobrir não vira pergunta: vira proposta de política na seção 10.4, para a
rodada seguinte já não perguntar. É esta seção que faz o número cair em vez de se repetir.
"""
import io
import json
import os
import re
import shutil
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

from construcao import conferir_upsell as C
from motor import config

POLITICA = os.path.join(config.RAIZ, u"docs", u"POLITICA-UPSELL.md")
FLUXO = os.path.join(config.FLUXOS_DIR, u"projetar-upsell.json")


def passo(nome):
    with io.open(FLUXO, encoding="utf-8") as f:
        for p in json.load(f)[u"passos"]:
            if p[u"nome"] == nome:
                return p
    raise AssertionError(u"não achei o passo " + nome)


class OArquivoDaPolitica(unittest.TestCase):
    def setUp(self):
        with io.open(POLITICA, encoding="utf-8") as f:
            self.texto = f.read()

    def test_os_cinco_itens_existem(self):
        for n in range(1, 6):
            self.assertRegex(self.texto, r"(?m)^###\s+POL-%d\." % n)

    def test_cada_item_diz_a_que_pergunta_responde_e_por_que(self):
        itens = re.split(r"(?m)^###\s+POL-\d+\.", self.texto)[1:]
        self.assertEqual(len(itens), 5)
        for i, corpo in enumerate(itens, 1):
            for campo in (u"**Status:**", u"**Responde à pergunta:**", u"**Resposta:**", u"**Por quê:**"):
                self.assertIn(campo, corpo, u"POL-%d sem %s" % (i, campo))

    def test_cada_item_diz_se_quem_decidiu_foi_o_dono_ou_eu(self):
        u"""Proposta minha lida como política não pode virar "o dono decidiu" dentro do documento."""
        for corpo in re.split(r"(?m)^###\s+POL-\d+\.", self.texto)[1:]:
            status = next(l for l in corpo.splitlines() if l.startswith(u"**Status:**"))
            self.assertTrue(any(m in status for m in (u"[POLÍTICA DO DONO", u"[PROPOSTA DO CLAUDE",
                                                     u"[ABERTO")), status)

    def test_a_marca_citada_e_a_que_a_conferencia_reconhece(self):
        u"""A citação vem depois da marca fechada, senão o `conferir` do passo reprova a linha."""
        self.assertIn(u"[DECIDIDO] pela política POL-N", self.texto)
        for m in C.MARCAS:
            self.assertIn(m, (u"[DECIDIDO]", u"[PROPOSTO]", u"[ABERTO]"))


class OPassoLeAPolitica(unittest.TestCase):
    def setUp(self):
        self.p = passo(u"concepcao")

    def test_o_prompt_aponta_para_um_arquivo_que_existe(self):
        self.assertIn(u"docs/POLITICA-UPSELL.md", self.p[u"prompt"])
        self.assertTrue(os.path.exists(POLITICA), POLITICA)

    def test_o_prompt_nomeia_as_tres_classes(self):
        for classe in (u"política", u"técnica", u"produto"):
            self.assertIn(classe, self.p[u"prompt"])

    def test_o_prompt_proibe_pergunta_de_politica_na_parte_10_2(self):
        self.assertIn(u"10.2", self.p[u"prompt"])
        self.assertIn(u"10.4", self.p[u"prompt"])

    def test_o_portao_diz_que_sobe_so_o_que_e_do_produto(self):
        self.assertIn(u"produto", passo(u"validar-com-o-dono")[u"pergunta"])


class AConferenciaCobraAClassificacao(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.mkdtemp()
        os.makedirs(os.path.join(self.pasta, u"Upsell"))
        self.addCleanup(shutil.rmtree, self.pasta, True)

    def gravar(self, texto):
        with io.open(os.path.join(self.pasta, u"Upsell", u"CONCEPCAO.md"), "w", encoding="utf-8") as f:
            f.write(texto)

    def documento(self, politica=True, dez_quatro=True):
        t = u"# Concepção\n\n"
        for n in range(1, 11):
            t += u"## Parte %d. x\n\nDecisão: alguma coisa [PROPOSTO]\n\n" % n
        if politica:
            t += u"Lido antes: docs/POLITICA-UPSELL.md\n\n"
        if dez_quatro:
            t += u"### 10.4 Para a política\n\nnada novo nesta rodada\n"
        return t

    def test_sem_a_10_4_a_conferencia_reprova(self):
        self.gravar(self.documento(dez_quatro=False))
        faltas = C.concepcao(self.pasta)
        self.assertTrue(any(u"10.4" in f for f in faltas), faltas)

    def test_sem_citar_a_politica_a_conferencia_reprova(self):
        self.gravar(self.documento(politica=False))
        faltas = C.concepcao(self.pasta)
        self.assertTrue(any(u"POLITICA-UPSELL" in f for f in faltas), faltas)

    def test_com_as_duas_coisas_passa(self):
        self.gravar(self.documento())
        self.assertEqual(C.concepcao(self.pasta), [])


if __name__ == "__main__":
    unittest.main()
