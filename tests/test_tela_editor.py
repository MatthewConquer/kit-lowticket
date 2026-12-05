# -*- coding: utf-8 -*-
u"""A tela do editor de criativos: /edicao/<id>.

O que estes testes guardam nao e o desenho, e a fisica do motor. O eixo do tempo e o audio da
narracao e ele e indivisivel: a duracao de cada bloco e onde a frase dele termina
(`cortes[i] = palavras[ate_palavra-1]["end"]`). Daí tres coisas que a tela TEM de fazer:

- arrastar bloco reordena trocando conteudo, nunca a janela de tempo (ate 08/11/2026 o motor movia
  a janela junto e descasava o criativo inteiro);
- redimensionar e recusado, com a razao escrita na tela;
- escolher take mostra o que esta escrito nele. Em 18/11 uma troca de take escolheu um take que o
  sistema havia descartado por legenda queimada em portugues, o criativo saiu com duas legendas
  empilhadas e nenhuma conferencia pegou.
"""
import copy
import json
import os
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

from painel import editor as E
from painel import tela_editor as T


def doc():
    return copy.deepcopy(BASE)


BASE = E.carregar_exemplo()


class TestFixture(unittest.TestCase):
    u"""O exemplo e INVENTADO (`painel/exemplos/edicao-exemplo.json`, escrito pelo
    `kit-lowticket-notas/scripts/gerar_exemplo_editor.py`), e nao uma captura de criativo real:
    ele vai PUBLICADO e abre na tela de quem instalar o kit. Inventado nao quer dizer frouxo: os
    numeros abaixo tem de fechar entre si, porque a tela faz conta com eles. Se o exemplo derreter,
    os outros testes passam por engano, medindo uma tela montada com dados incoerentes."""

    def test_o_exemplo_e_coerente_consigo(self):
        d = doc()
        v = d["trilhas"][0]
        self.assertEqual(len(v["clipes"]), 13)
        self.assertEqual(d["programa"]["duracao"], 74.32)
        self.assertEqual(d["programa"]["narracao"], 74.17)
        # a ultima palavra do video e a ultima da narracao: a tela cruza os dois indices
        self.assertEqual(v["clipes"][-1]["palavra_ate"], 207)
        self.assertEqual(d["trilhas"][2]["blocos"][-1]["palavras"][1], 207)
        self.assertEqual(len(d["trilhas"][2]["blocos"]), 52)

    def test_a_fixture_traz_os_campos_que_o_backend_grava(self):
        d = doc()
        dd = d["derivado_de"]
        self.assertIn(u"legenda_divergente", dd)
        self.assertIn(u"legenda_divergencia", dd)
        self.assertTrue(all(u"mostra" in c["origem"] for c in d["trilhas"][0]["clipes"]))
        self.assertEqual(d["cortes_de_programa"], [])
        self.assertEqual(d["programa"]["hook_fim"], 4.61)

    def test_corte_de_programa_na_lista_nao_quebra(self):
        u"""O corte e da onda 3 e a lista vive vazia; a tela so nao pode quebrar quando chegar."""
        d = doc()
        d["cortes_de_programa"] = [{"clipe": u"c03", "de": 1.0, "ate": 1.2}]
        self.assertIn(u'data-trilha="v1"', T.tela(d))

    def test_a_soma_das_duracoes_e_o_programa(self):
        u"""A borda de cada bloco e uma palavra: a soma TEM de fechar com o programa, senao a
        imagem mente sobre o que a voz esta dizendo."""
        v = doc()["trilhas"][0]["clipes"]
        self.assertAlmostEqual(sum(c["dur"] for c in v), 74.32, places=2)


class TestMontagem(unittest.TestCase):
    def test_a_pagina_monta_com_as_quatro_trilhas(self):
        h = T.tela(doc())
        for t in ("v1", "a1", "l1", "s1"):
            self.assertIn(u'data-trilha="%s"' % t, h)

    def test_a_pagina_tem_as_quatro_areas_do_layout(self):
        u"""Biblioteca, previa, propriedades e linha do tempo: o alvo e a disposicao do CapCut."""
        h = T.tela(doc())
        for i in ("edBiblioteca", "edPrevia", "edProps", "edLinha"):
            self.assertIn(u'id="%s"' % i, h)

    def test_os_treze_clipes_aparecem_na_ordem(self):
        h = T.tela(doc())
        itens = E.itens_timeline(doc())
        ids = [i["id"] for i in itens if i["group"] == "v1"]
        self.assertEqual(ids, [u"c%02d" % n for n in range(1, 14)])
        pos = [h.index(u'"%s"' % i) for i in ids]
        self.assertEqual(pos, sorted(pos))

    def test_a_trilha_de_audio_e_um_bloco_unico(self):
        u"""A espinha: um bloco so, do zero ao fim da narracao, travado."""
        itens = [i for i in E.itens_timeline(doc()) if i["group"] == "a1"]
        self.assertEqual(len(itens), 1)
        self.assertEqual(itens[0]["id"], u"a01")
        self.assertIn(u"espinha", itens[0]["className"])
        self.assertIn(u"ed-espinha", T.tela(doc()))

    def test_a_previa_tem_canvas_e_o_audio_da_narracao(self):
        h = T.tela(doc())
        self.assertIn(u"<canvas", h)
        self.assertIn(u"_proxy/narracao.m4a", h)


class TestTakes(unittest.TestCase):
    def test_take_descartado_aparece_com_aviso_e_motivo(self):
        d = doc()
        c = d["trilhas"][0]["clipes"][1]
        c["origem"]["descartado"] = u"Legenda queimada em português, em criativo de oferta em espanhol."
        h = T.tela(d)
        self.assertIn(u"ed-descartado", h)
        self.assertIn(u"Legenda queimada em português", h)
        self.assertIn(u"descartado", h.lower())

    def test_o_que_a_camera_mostra_vem_primeiro_e_em_tamanho_de_leitura(self):
        u"""`origem.mostra` e o campo pelo qual o operador escolhe o take: ele vem antes do nome do
        arquivo no cartao, nao depois."""
        d = doc()
        h = T.tela(d)
        um = d["trilhas"][0]["clipes"][0]["origem"]
        self.assertTrue(um["mostra"])
        self.assertIn(um["mostra"][:40], h)
        self.assertIn(u'class="mostra"', h)
        cartao = h[h.index(u'data-arquivo="take-01.mov"'):]
        cartao = cartao[:cartao.index(u"</div></div>")]
        self.assertLess(cartao.index(u'class="mostra"'), cartao.index(u'class="nm"'))
        self.assertLess(cartao.index(u'class="mostra"'), cartao.index(u'class="lt'))

    def test_take_sem_mostra_nao_quebra(self):
        d = doc()
        for c in d["trilhas"][0]["clipes"]:
            c["origem"].pop("mostra", None)
        h = T.tela(d)
        self.assertIn(u'data-trilha="v1"', h)
        self.assertIn(u"não descreve o que este take mostra", h)

    def test_os_clipes_com_problema_aparecem_antes_de_qualquer_clique(self):
        u"""4 dos 13 clipes do exemplo estao em takes com problema, inclusive a abertura — e e
        assim de proposito, porque esse e o caso comum num lote de takes gravados de uma vez. O
        aviso de topo e o que impede isso de ser descoberto bloco por bloco."""
        d = doc()
        maus = E.clipes_com_problema(d)
        self.assertEqual([m["id"] for m in maus], [u"c01", u"c06", u"c10", u"c13"])
        h = T.tela(d)
        self.assertIn(u"4 de 13 clipes estão em takes que o inventário marcou com problema", h)
        for m in maus:
            self.assertIn(m["motivo"][:30], h)

    def test_o_bloco_problematico_e_visivel_na_propria_linha_do_tempo(self):
        itens = {i["id"]: i for i in E.itens_timeline(doc())}
        self.assertIn(u"ed-descartado", itens[u"c01"]["className"])
        self.assertTrue(itens[u"c01"]["content"].startswith(u"⚠"))
        self.assertNotIn(u"ed-descartado", itens[u"c02"]["className"])

    def test_a_leitura_do_take_vai_para_a_tela(self):
        u"""Sem o que esta ESCRITO no take a tela deixa o operador escolher no escuro."""
        d = doc()
        d["trilhas"][0]["clipes"][2]["origem"]["leitura"] = u"Etiqueta: NÃO RETIRE"
        self.assertIn(u"NÃO RETIRE", T.tela(d))

    def test_take_sem_leitura_nao_quebra_a_montagem(self):
        d = doc()
        for c in d["trilhas"][0]["clipes"]:
            c["origem"]["leitura"] = u""
            c["origem"].pop("descartado", None)
        h = T.tela(d)
        self.assertIn(u'data-trilha="v1"', h)
        self.assertIn(u"sem leitura", h)

    def test_a_biblioteca_lista_os_takes_com_o_aviso(self):
        u"""Os quatro takes descartados do criativo real tem de estar marcados na biblioteca."""
        d = doc()
        h = T.tela(d)
        self.assertIn(u"take-01.mov", h)
        maus = [c for c in d["trilhas"][0]["clipes"] if c["origem"].get("descartado")]
        self.assertEqual(len(maus), 4)
        self.assertGreaterEqual(h.count(u"ed-descartado"), len(maus))
        for c in maus:
            self.assertIn(c["origem"]["descartado"][:30], h)


class TestRecusas(unittest.TestCase):
    def test_a_configuracao_da_biblioteca_desabilita_redimensionar(self):
        o = E.opcoes_timeline(doc())
        self.assertIs(o["editable"]["updateTime"], False)
        self.assertIs(o["editable"]["overrideItems"], True)
        self.assertIs(o["editable"]["add"], False)
        self.assertIs(o["editable"]["remove"], False)
        self.assertIn(u'"updateTime": false', json.dumps(E.opcoes_timeline(doc()), indent=1))

    def test_a_configuracao_viaja_na_pagina(self):
        h = T.tela(doc())
        self.assertIn(u"LT_TIMELINE", h)
        self.assertIn(u'"updateTime"', h)

    def test_a_mensagem_de_recusa_de_redimensionar_esta_na_pagina(self):
        h = T.tela(doc())
        self.assertIn(E.RECUSA_REDIMENSIONAR, h)
        self.assertIn(u"palavra", E.RECUSA_REDIMENSIONAR)

    def test_reordenar_troca_o_conteudo_e_preserva_as_duracoes(self):
        u"""O defeito de 08/11: mover a janela de tempo junto com o conteudo descasava tudo."""
        d = doc()
        antes = [(c["t"], c["dur"]) for c in d["trilhas"][0]["clipes"]]
        arq = [c["origem"]["arquivo"] for c in d["trilhas"][0]["clipes"]]
        E.reordenar(d, u"c01", u"c05")
        depois = d["trilhas"][0]["clipes"]
        self.assertEqual([(c["t"], c["dur"]) for c in depois], antes)
        self.assertEqual([c["id"] for c in depois], [u"c%02d" % n for n in range(1, 14)])
        self.assertEqual(depois[0]["origem"]["arquivo"], arq[4])
        self.assertEqual(depois[4]["origem"]["arquivo"], arq[0])

    def test_deslizar_a_janela_respeita_o_tamanho_do_take(self):
        d = doc()
        c = d["trilhas"][0]["clipes"][0]          # take-01.mov, 18.34 s de fonte, dur 4.7
        self.assertTrue(E.deslizar(d, u"c01", 13.0))
        self.assertEqual(c["fonte_de"], 13.0)
        self.assertFalse(E.deslizar(d, u"c01", 17.0))
        self.assertEqual(c["fonte_de"], 13.0)
        self.assertFalse(E.deslizar(d, u"c01", -1.0))


class TestAvisos(unittest.TestCase):
    def test_divergencia_do_ass_abre_em_modo_leitura_com_aviso(self):
        u"""O backend marca com `legenda_divergente` e `legenda_divergencia`: alguem ajustou o .ass
        na mao e reabrir para edicao apagaria o ajuste."""
        d = doc()
        d["derivado_de"]["legenda_divergente"] = True
        d["derivado_de"]["legenda_divergencia"] = u"o legendas.ass tem 58 blocos e a transcrição deriva 57"
        h = T.tela(d)
        self.assertIn(u'data-leitura="1"', h)
        self.assertIn(u"deriva 57", h)
        self.assertIn(u"modo leitura", h)
        self.assertTrue(E.somente_leitura(d))

    def test_divergente_sem_motivo_escrito_ainda_trava(self):
        d = doc()
        d["derivado_de"]["legenda_divergente"] = True
        self.assertTrue(E.somente_leitura(d))
        self.assertIn(u'data-leitura="1"', T.tela(d))

    def test_a_chave_antiga_de_divergencia_ainda_trava(self):
        d = doc()
        d["derivado_de"]["divergencia"] = u"o legendas.ass tem 58 blocos e a transcrição deriva 57"
        h = T.tela(d)
        self.assertIn(u'data-leitura="1"', h)
        self.assertIn(u"deriva 57", h)
        self.assertIn(u"modo leitura", h)
        self.assertTrue(E.somente_leitura(d))

    def test_sem_divergencia_a_tela_edita(self):
        self.assertFalse(E.somente_leitura(doc()))
        self.assertIn(u'data-leitura="0"', T.tela(doc()))

    def test_sem_proxies_mostra_aviso_em_vez_de_quebrar(self):
        d = doc()
        for t in d["trilhas"]:
            for c in t.get("clipes") or []:
                c.pop("proxy", None)
        h = T.tela(d)
        self.assertIn(u'data-trilha="v1"', h)
        self.assertIn(u"sem os proxies", h)

    def test_proxy_que_falta_no_disco_tambem_avisa(self):
        d = doc()
        self.assertIn(u"sem os proxies", T.tela(d, pasta=tempfile.mkdtemp()))


if __name__ == "__main__":
    unittest.main()
