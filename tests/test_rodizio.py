# -*- coding: utf-8 -*-
u"""O rodízio entre as ofertas do banco, com modelos que não podem voltar.

A regra de sempre: uma copy por oferta, da mais parecida para a menos, e só depois se volta à
primeira. Cinco copys da mesma oferta soariam todas como o mesmo anunciante.

O que este teste acrescenta (16/11/2026): quando um modelo está na lista de pulados, o rodízio tem de
andar DENTRO da mesma oferta antes de descer para a próxima. Sem isso, refazer uma copy numa oferta
cujo melhor modelo já foi usado desce direto para uma oferta muito pior: foi o que aconteceu com as
Cartilhas de Poda de Fruteiras, onde a oferta de pomar do banco tinha nota 1,37 e quatro modelos, o
primeiro já gasto pela Copy 1, e a escolha caiu numa oferta de engenharia civil com nota 0,50.
"""
import os, sys, tempfile, unittest

for k in ("FILA_DIR", "OFERTAS_DIR", "LOGS_DIR"):
    os.environ.setdefault(k, tempfile.mkdtemp())
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from construcao import copy_criativo as CC


def oferta(nome, nota):
    return {u"destino": nome, u"anunciante": nome, u"nota": nota, u"porque": u"nicho: x"}


def modelo(slug):
    return {u"slug": slug, u"palavras": 100}


# a melhor oferta tem quatro modelos; as outras, duas cada
FILAS = [
    (oferta(u"pomar", 1.37), [modelo(u"pomar-1"), modelo(u"pomar-2"), modelo(u"pomar-3"), modelo(u"pomar-4")]),
    (oferta(u"engenharia", 0.50), [modelo(u"eng-1"), modelo(u"eng-2")]),
    (oferta(u"informatica", 0.50), [modelo(u"info-1"), modelo(u"info-2")]),
]


def slugs(pares):
    return [m[u"slug"] for _, m in pares]


class Rodizio(unittest.TestCase):
    def test_uma_de_cada_oferta_antes_de_repetir_oferta(self):
        self.assertEqual(slugs(CC._rodizio(FILAS, 3, set())), [u"pomar-1", u"eng-1", u"info-1"])

    def test_na_segunda_volta_pega_o_segundo_de_cada(self):
        self.assertEqual(slugs(CC._rodizio(FILAS, 5, set())),
                         [u"pomar-1", u"eng-1", u"info-1", u"pomar-2", u"eng-2"])

    def test_uma_so_vem_da_melhor_oferta(self):
        self.assertEqual(slugs(CC._rodizio(FILAS, 1, set())), [u"pomar-1"])

    def test_com_o_melhor_gasto_vem_o_SEGUNDO_DA_MESMA_oferta(self):
        u"""O caso que fez este teste existir: não descer de 1,37 para 0,50 tendo modelo em casa."""
        self.assertEqual(slugs(CC._rodizio(FILAS, 1, {u"pomar-1"})), [u"pomar-2"])

    def test_oferta_com_tudo_gasto_sai_da_roda(self):
        r = slugs(CC._rodizio(FILAS, 2, {u"pomar-1", u"pomar-2", u"pomar-3", u"pomar-4"}))
        self.assertEqual(r, [u"eng-1", u"info-1"])

    def test_pedir_mais_do_que_o_banco_tem_devolve_o_que_ha(self):
        self.assertEqual(len(CC._rodizio(FILAS, 50, set())), 8)

    def test_tudo_gasto_devolve_nada(self):
        todos = {u"pomar-1", u"pomar-2", u"pomar-3", u"pomar-4", u"eng-1", u"eng-2", u"info-1", u"info-2"}
        self.assertEqual(CC._rodizio(FILAS, 3, todos), [])

    def test_sem_oferta_nenhuma(self):
        self.assertEqual(CC._rodizio([], 3, set()), [])


if __name__ == "__main__":
    unittest.main()
