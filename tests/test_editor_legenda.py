# -*- coding: utf-8 -*-
u"""A legenda fina na tela: a conversao de indice entre a transcricao e a grafia da copy.

ESTA E A ARMADILHA DESTA PASSAGEM, e ela e real. A trilha de legenda do documento ancora os blocos
em `palavras: [de, ate]` com indice na lista ALINHADA (os tokens da grafia da copy, porque o texto
desenhado e o da copy: o Whisper erra acento e nome). O `--ajustes` do gerar_legendas.py ancora na
palavra da TRANSCRICAO. As duas listas podem ter tamanhos diferentes, porque o Whisper junta ou
separa palavras: quem escrever o arquivo de ajustes a partir do documento TEM de converter.

A conversao nao e inventada aqui: o proprio `alinhar` do gerador ja carrega `i_tr` em cada item (o
indice da palavra da transcricao de onde o tempo daquele token saiu). Este modulo le aquele
alinhamento e o usa nos dois sentidos. Os tres casos que importam, todos cobertos abaixo:

  - um para um: as listas tem o mesmo tamanho e o indice e o mesmo;
  - o Whisper separou (copy "cincoseis", transcricao "cinco" "seis"): a copy tem UM token para DUAS
    palavras, entao duas transcritas caem no mesmo indice de grafia;
  - o transcritor nao ouviu uma palavra da copy: aquele token nao tem palavra de transcricao
    nenhuma, e um ajuste nele e RECUSADO em vez de ancorado na vizinha, que pintaria a palavra errada.

Nenhum teste daqui toca /home/agentes/ofertas.
"""
from __future__ import unicode_literals
import json
import os
import unittest

from construcao import criativos as C
from construcao import edicao as E
from painel import editor_legenda as LG
from painel import servidor
from tests.test_editor_salvar import Base, PALAVRAS, _escrever


class BaseLegenda(Base):
    def copy(self, texto):
        _escrever(os.path.join(self.cd, u"copy.txt"), texto + u"\n")

    def acao(self, ac, **kw):
        f = {u"id": [self.id], u"acao": [ac], u"pasta": [u"01-um"], u"_json": [u"1"]}
        f.update({k: [v] for k, v in kw.items()})
        return servidor.acao(f), f


class TestUmParaUm(BaseLegenda):
    def test_as_listas_do_mesmo_tamanho_tem_o_mesmo_indice(self):
        a = LG.alinhamento(self.cd)
        self.assertEqual(len(a), len(PALAVRAS))
        for i in range(len(PALAVRAS)):
            self.assertEqual(LG.indice_tr(self.cd, i), i)
            self.assertEqual(LG.indice_grafia(self.cd, i), i)

    def test_o_texto_desenhado_e_o_da_copy_e_nao_o_do_whisper(self):
        self.copy(u" ".join(PALAVRAS[:4] + [u"CINCO"] + PALAVRAS[5:]))
        a = LG.alinhamento(self.cd)
        self.assertEqual(a[4][u"texto"], u"CINCO")
        self.assertEqual(a[4][u"i_tr"], 4)


class TestListasDeTamanhoDiferente(BaseLegenda):
    u"""O Whisper juntou duas palavras numa: a copy tem 11 tokens e a transcricao 12 palavras."""

    def setUp(self):
        BaseLegenda.setUp(self)
        self.copy(u" ".join(PALAVRAS[:4] + [u"cincoseis"] + PALAVRAS[6:]))

    def test_as_listas_tem_tamanhos_diferentes(self):
        a = LG.alinhamento(self.cd)
        self.assertEqual(len(a), len(PALAVRAS) - 1)
        self.assertEqual(a[4][u"texto"], u"cincoseis")

    def test_da_grafia_para_a_transcricao(self):
        self.assertEqual(LG.indice_tr(self.cd, 3), 3)        # antes da juncao: um para um
        self.assertEqual(LG.indice_tr(self.cd, 4), 4)        # o token junto ancora na primeira
        self.assertEqual(LG.indice_tr(self.cd, 5), 6)        # depois da juncao: desloca um
        self.assertEqual(LG.indice_tr(self.cd, 10), 11)

    def test_da_transcricao_para_a_grafia(self):
        self.assertEqual(LG.indice_grafia(self.cd, 3), 3)
        self.assertEqual(LG.indice_grafia(self.cd, 4), 4)
        self.assertEqual(LG.indice_grafia(self.cd, 5), 4)    # "seis" saiu dentro de "cincoseis"
        self.assertEqual(LG.indice_grafia(self.cd, 6), 5)
        self.assertEqual(LG.indice_grafia(self.cd, 11), 10)

    def test_a_volta_da_ida_cai_no_mesmo_lugar(self):
        for i in range(len(LG.alinhamento(self.cd))):
            self.assertEqual(LG.indice_grafia(self.cd, LG.indice_tr(self.cd, i)), i,
                             u"a grafia %d nao volta para ela mesma" % i)

    def test_o_ajuste_sai_ancorado_na_palavra_da_transcricao(self):
        u"""E e por isso que a conversao existe: o arquivo que o gerador le fala transcricao."""
        aj, erro = LG.ajuste(self.cd, 5, {u"cor": u"#FF2200"})
        self.assertIsNone(erro)
        self.assertEqual(aj[u"palavra"], 6)
        self.assertEqual(aj[u"texto"], PALAVRAS[6])
        self.assertEqual(aj[u"cor"], u"#FF2200")


class TestAGrafiaEsperadaEADoWhisper(BaseLegenda):
    u"""A ancora do gerador compara `texto` com a palavra da TRANSCRICAO, nao com a da copy.

    No criativo de teste real a copy diz "frost free" e o Whisper ouviu "frostfree" numa palavra so.
    Mandar a grafia da copy como ancora faria o `ancorar` procurar uma palavra que nao existe no
    eixo e largar o ajuste com um AVISO, que e o "sumir em silencio" que o formato existe para
    evitar. Visto usando a tela em 18/11/2026."""

    def setUp(self):
        BaseLegenda.setUp(self)
        # a copy escreve certo o que o transcritor ouviu errado, que e o caso de sempre
        self.copy(u" ".join(PALAVRAS[:3] + [u"mochila"] + PALAVRAS[4:]))

    def test_o_texto_do_ajuste_e_a_palavra_da_transcricao(self):
        aj, erro = LG.ajuste(self.cd, 3, {u"cor": u"#FF2200"})
        self.assertIsNone(erro)
        self.assertEqual(aj[u"palavra"], 3)
        self.assertEqual(aj[u"texto"], PALAVRAS[3])        # o que o Whisper ouviu
        self.assertEqual(aj[u"grafia"], u"mochila")        # o que a legenda desenha

    def test_e_o_gerador_ancora_esse_ajuste_sem_aviso(self):
        mod = E._mod_legendas()
        if mod is None:
            self.skipTest(u"o gerador de legendas nao esta instalado")
        aj, _ = LG.ajuste(self.cd, 3, {u"cor": u"#FF2200"})
        avisos = []
        ws = [{u"word": w} for w in PALAVRAS]
        self.assertEqual(mod.ancorar(aj, ws, avisos), 3)
        self.assertEqual(avisos, [], u"o gerador reclamou da ancora: %s" % avisos)

    def test_com_a_grafia_da_copy_o_gerador_largaria_o_ajuste(self):
        u"""O contraprova do defeito: e assim que ele se manifestava."""
        mod = E._mod_legendas()
        if mod is None:
            self.skipTest(u"o gerador de legendas nao esta instalado")
        avisos = []
        ws = [{u"word": w} for w in PALAVRAS]
        self.assertIsNone(mod.ancorar({u"palavra": 3, u"texto": u"mochila"}, ws, avisos))
        self.assertTrue(avisos)


class TestPalavraQueOTranscritorNaoOuviu(BaseLegenda):
    def setUp(self):
        BaseLegenda.setUp(self)
        self.copy(u" ".join(PALAVRAS + [u"trece"]))

    def test_o_token_sem_palavra_de_transcricao_nao_tem_ancora(self):
        a = LG.alinhamento(self.cd)
        self.assertEqual(len(a), len(PALAVRAS) + 1)
        self.assertIsNone(a[-1][u"i_tr"])
        self.assertIsNone(LG.indice_tr(self.cd, len(PALAVRAS)))

    def test_um_ajuste_nela_e_recusado_com_o_motivo(self):
        u"""Ancorar na vizinha pintaria a palavra errada, e sumir calado faria o operador perder o
        conserto sem saber."""
        aj, erro = LG.ajuste(self.cd, len(PALAVRAS), {u"cor": u"#FF2200"})
        self.assertIsNone(aj)
        self.assertTrue(erro)
        self.assertIn(u"trece", erro)


class TestOsAjustesChegamAoDisco(BaseLegenda):
    def test_gravar_escreve_o_arquivo_no_formato_que_o_gerador_le(self):
        erro, f = self.acao(u"edicao_ajustes", ajustes=json.dumps(
            [{u"palavra_grafia": 4, u"cor": u"#FF2200", u"tamanho": 130, u"negrito": True}]))
        self.assertIsNone(erro)
        d = C._json(os.path.join(self.cd, LG.ARQUIVO))
        self.assertEqual(len(d[u"ajustes"]), 1)
        a = d[u"ajustes"][0]
        self.assertEqual((a[u"palavra"], a[u"texto"]), (4, PALAVRAS[4]))
        self.assertEqual((a[u"cor"], a[u"tamanho"], a[u"negrito"]), (u"#FF2200", 130, True))

    def test_o_ajuste_de_bloco_entra_junto(self):
        erro, _ = self.acao(u"edicao_ajustes", ajustes=json.dumps(
            [{u"palavra_grafia": 1, u"bloco": {u"texto": u"en orden claro", u"t": 0.5, u"dur": 1.6}}]))
        self.assertIsNone(erro)
        a = C._json(os.path.join(self.cd, LG.ARQUIVO))[u"ajustes"][0]
        self.assertEqual(a[u"bloco"][u"texto"], u"en orden claro")

    def test_o_gerador_de_legendas_le_o_arquivo_que_gravamos(self):
        u"""A prova de que o formato e o dele: o proprio `carregar_ajustes` le o arquivo e o
        `ancorar` acha a palavra pelo par (indice, grafia)."""
        mod = E._mod_legendas()
        if mod is None:
            self.skipTest(u"o gerador de legendas nao esta instalado")
        self.assertIsNone(self.acao(u"edicao_ajustes", ajustes=json.dumps(
            [{u"palavra_grafia": 4, u"cor": u"#FF2200"}]))[0])
        avisos = []
        lista = mod.carregar_ajustes(os.path.join(self.cd, LG.ARQUIVO), avisos)
        self.assertEqual(avisos, [])
        self.assertEqual(len(lista), 1)
        ws = [{u"word": w} for w in PALAVRAS]
        self.assertEqual(mod.ancorar(lista[0], ws, avisos), 4)
        self.assertEqual(avisos, [])

    def test_ajuste_em_palavra_que_nao_existe_e_recusado_sem_gravar(self):
        erro, _ = self.acao(u"edicao_ajustes", ajustes=json.dumps([{u"palavra_grafia": 999}]))
        self.assertTrue(erro)
        self.assertFalse(os.path.exists(os.path.join(self.cd, LG.ARQUIVO)))

    def test_a_tela_mostra_as_palavras_do_bloco_de_legenda(self):
        from painel import tela_editor
        html = tela_editor.tela(pasta=self.cd, ticket=self.id, criativo=u"Criativos/01-um")
        self.assertIn(u"</html>", html)
        self.assertIn(u'"alinhamento"', html)
        self.assertIn(u'"i_tr"', html)

    def test_as_palavras_de_um_bloco_vem_com_o_indice_dos_dois_lados(self):
        doc = self.doc()
        b = E.trilha(doc, u"l1")[u"blocos"][0]
        ws = LG.palavras_do_bloco(self.cd, b)
        self.assertEqual([w[u"texto"] for w in ws], b[u"texto"].split())
        self.assertEqual(ws[0][u"grafia"], b[u"palavras"][0])
        self.assertEqual(ws[0][u"i_tr"], b[u"palavras"][0])


if __name__ == "__main__":
    unittest.main()
