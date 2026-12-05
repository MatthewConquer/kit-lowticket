# -*- coding: utf-8 -*-
u"""A copy de criativo sai da fila de construção da oferta.

A construção escrevia, em dois passos, a copy dos criativos modelada no concorrente: `criativos-fala`
baixava e transcrevia os vídeos dele, e `criativos` escrevia `docs/09-criativos.md` com 5 roteiros em
cima daquela fala. Depois, na aba Criativos, o operador colava essa copy numa caixa de texto.

O operador tirou isso da construção (07/10/2026). A copy de criativo passa a nascer na aba Criativos,
depois que ele anexa os takes da oferta e escolhe o modo (produto ou storytelling), e é modelada no
banco de copys da casa, não no concorrente desta oferta. A razão é de ofício: copy escrita antes dos
takes é copy que o material não ilustra, e foi isso que aconteceu quando a frase "são mais de 240
folhas" caiu sobre um plano de multidão porque o take do produto chegou atrasado.

Então a construção não produz mais nenhuma copy de criativo, e nada no fluxo espera o arquivo dela.
"""
import io
import json
import os
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

FLUXOS = (u"construir-oferta.json", u"construir-idioma.json")
SAIRAM = (u"criativos-fala", u"criativos")


def fluxo(nome):
    with io.open(os.path.join(RAIZ, u"fluxos", nome), encoding="utf-8") as f:
        return json.load(f)


def bruto(nome):
    with io.open(os.path.join(RAIZ, u"fluxos", nome), encoding="utf-8") as f:
        return f.read()


class TestPassosForaDoFluxo(unittest.TestCase):
    def test_os_dois_passos_nao_estao_mais_nos_fluxos(self):
        for nome in FLUXOS:
            nomes = [p[u"nome"] for p in fluxo(nome)[u"passos"]]
            for passo in SAIRAM:
                self.assertNotIn(passo, nomes, u"%s ainda tem o passo %s" % (nome, passo))

    def test_nenhum_passo_espera_o_arquivo_de_criativos(self):
        u"""saidas_esperadas com um arquivo que ninguém escreve mais faria o passo falhar."""
        for nome in FLUXOS:
            for p in fluxo(nome)[u"passos"]:
                for s in (p.get(u"saidas") or p.get(u"saida") or []):
                    self.assertNotIn(u"09-criativos", s, u"%s: %s espera %s" % (nome, p[u"nome"], s))

    def test_nenhum_prompt_manda_escrever_a_copy_do_criativo(self):
        u"""Sobrou de passo nenhum: nem o de ENTREGA.md, que listava os criativos como entregue."""
        for nome in FLUXOS:
            b = bruto(nome)
            for termo in (u"09-criativos", u"gerador-briefings-criativos", u"00-origem/criativos.json",
                          u"00-origem/criativos/"):
                self.assertNotIn(termo, b, u"%s ainda cita %s" % (nome, termo))

    def test_a_ordem_dos_outros_passos_nao_mudou(self):
        u"""Tirar dois passos não podia reordenar os vizinhos nem perder nenhum."""
        esperado_fim = [u"checkout", u"entrega"]
        for nome in FLUXOS:
            nomes = [p[u"nome"] for p in fluxo(nome)[u"passos"]]
            self.assertEqual(len(nomes), len(set(nomes)), nome)
            self.assertTrue(nomes[-1] == u"entrega", u"%s: último passo é %s" % (nome, nomes[-1]))

    def test_o_script_do_concorrente_nao_e_mais_chamado(self):
        for nome in FLUXOS:
            self.assertNotIn(u"criativos_concorrente", bruto(nome), nome)


class TestNadaMaisDependeDisso(unittest.TestCase):
    def test_nenhum_fluxo_cita_o_arquivo_de_criativos(self):
        u"""Inclusive os fluxos de fase posterior, que rodam na mesma pasta da oferta."""
        d = os.path.join(RAIZ, u"fluxos")
        for nome in sorted(os.listdir(d)):
            if not nome.endswith(u".json"):
                continue
            with io.open(os.path.join(d, nome), encoding="utf-8") as f:
                self.assertNotIn(u"09-criativos", f.read(), nome)


if __name__ == "__main__":
    unittest.main()
