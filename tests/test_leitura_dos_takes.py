# -*- coding: utf-8 -*-
u"""Ler os takes vira um passo próprio, e a escolha passa a citar o que foi lido.

O caso que pediu isto: no criativo de referência, a narração diz "entonces en esta dice manifold" e
a ficha na tela é a D-037, cujo campo HERRAMIENTA diz "Amperímetro de gancho". Em outro trecho a copy
lista os 8 blocos do material e a tela mostra um dedo apontando um compressor.

A causa não foi falta de evidência: os quadros têm 360x640 e nesse tamanho "D-037 · MOTOR Y ARRANQUE"
e "Amperímetro de gancho" se leem sem esforço. O agente tinha a prova e casou no nível de CATEGORIA
(uma ficha que tem campo herramienta) quando a copy exigia IDENTIDADE (a ficha cuja herramienta é
manifold). A justificativa que ele escreveu, "es la ficha que muestra arriba el campo HERRAMIENTA",
era verdadeira e não checável.

Dois consertos:

  LER ANTES DE ESCOLHER   um passo próprio passa pelos takes e escreve o que está escrito em cada um.
                          Escolher vira casar texto com texto, e a leitura fica em disco, auditável.

  CITAR O QUE SE LEU      a justificativa de cada trecho cita o texto literal da tela. "A ficha D-002
                          diz HERRAMIENTA: Manifold" é checável; "é a ficha que mostra o campo
                          HERRAMIENTA" não é.

As buscas por palavra ignoram a caixa: o prompt grita algumas delas de propósito, e o que importa é a
regra estar escrita, não como ela está grafada.
"""
import io
import json
import os
import unittest

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NOME = u"produzir-criativos.json"


def fluxo():
    with io.open(os.path.join(RAIZ, u"fluxos", NOME), encoding="utf-8") as f:
        return json.load(f)


def passo(nome):
    for p in fluxo()[u"passos"]:
        if p[u"nome"] == nome:
            return p
    raise AssertionError(u"o fluxo não tem o passo %s" % nome)


def prompt(nome):
    return passo(nome)[u"prompt"].lower()


def bruto():
    with io.open(os.path.join(RAIZ, u"fluxos", NOME), encoding="utf-8") as f:
        return f.read()


class TestPassoDeLeitura(unittest.TestCase):
    def test_o_passo_existe_e_e_de_agente(self):
        u"""Ler o que está escrito numa foto não é trabalho de script."""
        self.assertEqual(passo(u"ler-takes")[u"tipo"], u"claude")

    def test_vem_antes_da_timeline(self):
        u"""A leitura é insumo da escolha: depois dela não serve para nada."""
        nomes = [p[u"nome"] for p in fluxo()[u"passos"]]
        self.assertLess(nomes.index(u"ler-takes"), nomes.index(u"timeline"))

    def test_grava_a_leitura_no_inventario_dos_takes(self):
        u"""Fica junto dos takes, não do criativo: os takes são da oferta e servem a todos eles."""
        self.assertEqual(passo(u"ler-takes")[u"saida_esperada"],
                         [u"Criativos/takes/_inventario/leitura.json"])

    def test_o_prompt_manda_ler_o_texto_literal(self):
        t = prompt(u"ler-takes")
        self.assertIn(u"literal", t)
        self.assertIn(u"quadros", t)

    def test_o_prompt_pede_o_que_identifica_a_peca(self):
        u"""Código e título são o que distingue uma ficha de outra parecida."""
        t = prompt(u"ler-takes")
        for pedaco in (u"código", u"título", u"campo"):
            self.assertIn(pedaco, t, pedaco)

    def test_o_prompt_cobra_o_valor_do_campo_e_nao_so_o_nome(self):
        u"""Foi exatamente aqui que falhou: o agente viu que havia um campo HERRAMIENTA e não leu que
        o valor dele contradizia a narração."""
        t = prompt(u"ler-takes")
        self.assertIn(u"valor", t)

    def test_o_prompt_proibe_descrever_o_que_nao_se_le(self):
        u"""Take ilegível é resposta: inventar o texto é o erro que se está consertando."""
        self.assertIn(u"ilegível", prompt(u"ler-takes"))

    def test_nao_refaz_a_leitura_que_ja_existe(self):
        u"""O fluxo roda uma vez por criativo e os takes são os mesmos: reler todo criativo é desperdício."""
        t = prompt(u"ler-takes")
        self.assertIn(u"já", t)
        self.assertIn(u"leitura.json", t)


class TestTimelineCitaOQueLeu(unittest.TestCase):
    def test_a_timeline_le_a_leitura_antes_de_escolher(self):
        self.assertIn(u"leitura.json", prompt(u"timeline"))

    def test_a_justificativa_cita_o_texto_da_tela(self):
        u"""É o que torna a escolha conferível por outra pessoa."""
        self.assertIn(u"literal", prompt(u"timeline"))

    def test_a_regra_de_identidade_esta_escrita(self):
        u"""Detalhe específico na copy exige a peça que tem aquele detalhe, não uma parecida."""
        t = prompt(u"timeline")
        self.assertIn(u"específico", t)
        self.assertIn(u"contradiz", t)

    def test_o_exemplo_do_erro_esta_no_prompt(self):
        u"""A regra abstrata não pegou; o caso concreto que falhou é mais difícil de ignorar."""
        self.assertIn(u"manifold", prompt(u"timeline"))

    def test_trecho_sem_take_que_sustente_e_declarado(self):
        u"""Sem esta saída o agente escolhe o que se parece, que foi o que aconteceu."""
        self.assertIn(u"falta", prompt(u"timeline"))


class TestImagensSoQuandoPrecisa(unittest.TestCase):
    u"""As imagens do take custam contexto, e o passo anterior já leu o que está escrito nelas.

    O prompt mandava OLHAR a folha de contato E os 3 quadros de CADA take candidato. Com 8 a 12 takes
    por oferta são 24 a 36 imagens acumuladas no contexto ao longo de até 60 turnos, para responder o
    que leitura.json já responde por escrito, letra por letra. A folha de contato continua obrigatória,
    porque é o panorama e é uma imagem só. Os quadros de um take passam a ser o recurso da dúvida, e a
    timeline.md diz qual take exigiu abrir.

    Nada do critério de casamento muda: as travas de identidade, do texto que contradiz a fala, do
    caso de 08/10/2026 e do FALTA estão nos testes acima e continuam valendo.
    """

    def test_a_folha_de_contato_continua_obrigatoria(self):
        t = prompt(u"timeline")
        self.assertIn(u"folha de contato", t)
        self.assertIn(u"obrigatória", t)

    def test_os_quadros_do_take_sao_para_a_duvida(self):
        t = prompt(u"timeline")
        self.assertIn(u"quadros", t)
        self.assertIn(u"dúvida", t)

    def test_nao_manda_mais_abrir_os_quadros_de_cada_candidato(self):
        u"""Esta é a frase que custava as 24 a 36 imagens."""
        self.assertNotIn(u"para cada take candidato", prompt(u"timeline"))

    def test_declara_na_timeline_md_qual_take_exigiu_abrir(self):
        u"""Sem isso ninguém sabe se o agente abriu porque precisava ou porque é mais fácil olhar."""
        t = prompt(u"timeline")
        i = t.index(u"dúvida")
        self.assertIn(u"timeline.md", t[i:i + 400])


class TestImagensSoQuandoPrecisa(unittest.TestCase):
    u"""As imagens do take custam contexto, e o passo anterior já leu o que está escrito nelas.

    O prompt mandava OLHAR a folha de contato E os 3 quadros de CADA take candidato. Com 8 a 12 takes
    por oferta são 24 a 36 imagens acumuladas no contexto ao longo de até 60 turnos, para responder o
    que leitura.json já responde por escrito, letra por letra. A folha de contato continua obrigatória,
    porque é o panorama e é uma imagem só. Os quadros de um take passam a ser o recurso da dúvida, e a
    timeline.md diz qual take exigiu abrir.

    Nada do critério de casamento muda: as travas de identidade, do texto que contradiz a fala, do
    caso de 08/10/2026 e do FALTA estão nos testes acima e continuam valendo.
    """

    def test_a_folha_de_contato_continua_obrigatoria(self):
        t = prompt(u"timeline")
        self.assertIn(u"folha de contato", t)
        self.assertIn(u"obrigatória", t)

    def test_os_quadros_do_take_sao_para_a_duvida(self):
        t = prompt(u"timeline")
        self.assertIn(u"quadros", t)
        self.assertIn(u"dúvida", t)

    def test_nao_manda_mais_abrir_os_quadros_de_cada_candidato(self):
        u"""Esta é a frase que custava as 24 a 36 imagens."""
        self.assertNotIn(u"para cada take candidato", prompt(u"timeline"))

    def test_declara_na_timeline_md_qual_take_exigiu_abrir(self):
        u"""Sem isso ninguém sabe se o agente abriu porque precisava ou porque é mais fácil olhar."""
        t = prompt(u"timeline")
        i = t.index(u"dúvida")
        self.assertIn(u"timeline.md", t[i:i + 400])


class TestNadaQuebrou(unittest.TestCase):
    def test_os_outros_passos_continuam_na_ordem(self):
        nomes = [p[u"nome"] for p in fluxo()[u"passos"]]
        for a, b in ((u"inventario", u"narracao"), (u"narracao", u"limpar-respiros"),
                     (u"timeline", u"legendas"), (u"legendas", u"renderizar"),
                     (u"renderizar", u"validar"), (u"validar", u"entrega")):
            self.assertLess(nomes.index(a), nomes.index(b), u"%s deveria vir antes de %s" % (a, b))

    def test_sem_travessao_no_fluxo(self):
        b = bruto()
        for mau in (u"—", u"–"):
            self.assertNotIn(mau, b, mau)

    def test_so_usa_variavel_que_o_ticket_preenche(self):
        import re
        usadas = set(re.findall(r"\{[a-z_]+\}", bruto()))
        previstas = {u"{oferta_dir}", u"{criativo}", u"{criativo_nome}", u"{raiz}", u"{agente}",
                     u"{hook_take}", u"{voz}", u"{titulo}"}
        for v in usadas:
            self.assertIn(v, previstas, u"variável não prevista: %s" % v)


if __name__ == "__main__":
    unittest.main()
