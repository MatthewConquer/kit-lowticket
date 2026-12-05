# -*- coding: utf-8 -*-
u"""Reconstruir o indice do painel a partir das pastas das concepcoes.

Em 27/11/2026 o `painel/dados/<lote>/` foi esvaziado a pedido, para a tela abrir limpa. As 831
pastas de concepcao em `ofertas/GARIMPO` ficaram inteiras: os tres .md, a triagem, as modelagens, os
estilos, a pagina. O que sumiu foi o cartao que a tela monta a partir delas.

O `publicar.py` nao serve para refazer: ele le o TICKET da fila, e a fila esta vazia (ticket sai
quando o fluxo acaba). Entao a reconstrucao le a PASTA, que e de onde o proprio publicar.py tirava
quase tudo.

O que NAO volta, e os testes fixam isso de proposito: `decisao`, `aprovacoes` e
`ideias_descartadas`. Esses tres eram decisao do operador e moravam so no arquivo apagado. Voltam
vazios, do mesmo jeito que o publicar.py os cria na primeira publicacao.

E `status`, `score`, `dias` e `anunciantes` vinham do payload da fonte pelo ticket. Volta so o que
ainda estiver no payload de hoje; para a concepcao antiga, que saiu do payload, o campo fica ausente
em vez de inventado.
"""
from __future__ import unicode_literals
import io
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from garimpo import reconstruir as R


PAGINA = u"""URL: https://padariaexemplo.exemplo.com/pao-de-fermentacao-natural/
TÍTULO: Curso Pão de Fermentação Natural para Iniciantes
[meta og:locale] pt_BR
"""
TRIAGEM = {"aprovado": True, "nota": 8, "nicho": "Panificação", "persona": "quem assa em casa"}
MODELAGENS = [{"rotulo": "A", "persona": "x"}, {"rotulo": "B", "persona": "y"}]
ESTILOS = {"recomendado": "cartao"}


class Base(unittest.TestCase):
    def setUp(self):
        self.raiz = tempfile.mkdtemp(prefix="recon-")
        self.addCleanup(shutil.rmtree, self.raiz, True)
        self.garimpo = os.path.join(self.raiz, "GARIMPO")
        self.dados = os.path.join(self.raiz, "dados")
        os.makedirs(self.dados)

    def concepcao(self, lote, nome, pagina=PAGINA, triagem=TRIAGEM, modelagens=MODELAGENS,
                  estilos=ESTILOS, mds=True, anuncios=None):
        p = os.path.join(self.garimpo, lote, nome)
        os.makedirs(p)
        if pagina is not None:
            self._esc(p, "pagina.txt", pagina)
        if triagem is not None:
            self._esc(p, "triagem.json", json.dumps(triagem, ensure_ascii=False))
        if modelagens is not None:
            self._esc(p, "modelagens.json", json.dumps(modelagens, ensure_ascii=False))
        if estilos is not None:
            self._esc(p, "estilos_recomendados.json", json.dumps(estilos, ensure_ascii=False))
        self._esc(p, "anuncios.json", json.dumps(anuncios if anuncios is not None else [], ensure_ascii=False))
        if mds:
            for n, t in (("01-tabelas.md", u"# tabelas"), ("02-triagem.md", u"# triagem"),
                         ("03-modelagens.md", u"# modelagens")):
                self._esc(p, n, t)
        return p

    def _esc(self, pasta, nome, texto):
        with io.open(os.path.join(pasta, nome), "w", encoding="utf-8") as f:
            f.write(texto)

    def rodar(self, payload=None):
        return R.reconstruir(self.garimpo, self.dados, payload=payload or {}, ofertas_dir=self.raiz)

    def reg(self, lote, id_):
        with io.open(os.path.join(self.dados, lote, id_ + ".json"), encoding="utf-8") as f:
            return json.load(f)


class TestOCartaoVoltaDaPasta(Base):
    def setUp(self):
        Base.setUp(self)
        self.concepcao("2026-11-26", "01-padariaexemplo-exemplo-com")

    def test_o_id_e_o_lote_mais_o_nome_da_pasta(self):
        u"""Conferido contra o avaliadas.json em 27/11/2026: as 831 pastas casam uma a uma com os
        831 ids, e o `registro()` do painel acha o arquivo por id[:10], que e o lote."""
        n = self.rodar()
        self.assertEqual(n["escritos"], 1)
        r = self.reg("2026-11-26", "2026-11-26-01-padariaexemplo-exemplo-com")
        self.assertEqual(r["id"], "2026-11-26-01-padariaexemplo-exemplo-com")
        self.assertEqual(r["lote"], "2026-11-26")

    def test_a_nota_e_a_aprovacao_da_triagem_voltam(self):
        self.rodar()
        r = self.reg("2026-11-26", "2026-11-26-01-padariaexemplo-exemplo-com")
        self.assertEqual(r["nota"], 8)
        self.assertTrue(r["aprovado_triagem"])
        self.assertEqual(r["triagem"]["persona"], "quem assa em casa")

    def test_os_tres_md_voltam_inteiros(self):
        self.rodar()
        r = self.reg("2026-11-26", "2026-11-26-01-padariaexemplo-exemplo-com")
        self.assertEqual(r["tabelas_md"], u"# tabelas")
        self.assertEqual(r["triagem_md"], u"# triagem")
        self.assertEqual(r["modelagens_md"], u"# modelagens")

    def test_as_modelagens_e_os_estilos_voltam(self):
        self.rodar()
        r = self.reg("2026-11-26", "2026-11-26-01-padariaexemplo-exemplo-com")
        self.assertEqual(len(r["modelagens"]), 2)
        self.assertEqual(r["recomendacao"]["recomendado"], "cartao")

    def test_a_url_e_o_titulo_saem_do_pagina_txt(self):
        self.rodar()
        en = self.reg("2026-11-26", "2026-11-26-01-padariaexemplo-exemplo-com")["entrada"]
        self.assertEqual(en["url"], "https://padariaexemplo.exemplo.com/pao-de-fermentacao-natural/")
        self.assertEqual(en["titulo"], u"Curso Pão de Fermentação Natural para Iniciantes")
        self.assertEqual(en["dominio"], "padariaexemplo.exemplo.com")

    def test_a_pasta_aponta_para_a_concepcao_no_disco(self):
        u"""A tela abre os arquivos por este caminho: errado aqui, a concepcao abre vazia."""
        self.rodar()
        r = self.reg("2026-11-26", "2026-11-26-01-padariaexemplo-exemplo-com")
        self.assertTrue(os.path.isfile(os.path.join(r["pasta"], "triagem.json")))

    def test_fica_a_marca_de_que_o_cartao_foi_reconstruido(self):
        self.rodar()
        r = self.reg("2026-11-26", "2026-11-26-01-padariaexemplo-exemplo-com")
        self.assertIn("reconstruido", r)


class TestOQueNaoVolta(Base):
    def test_a_decisao_do_operador_volta_vazia_e_nao_inventada(self):
        u"""Os tres campos moravam so no arquivo apagado. Vazio e a verdade; qualquer outra coisa
        seria o painel afirmando uma escolha que ninguem fez."""
        self.concepcao("2026-11-26", "01-x")
        self.rodar()
        r = self.reg("2026-11-26", "2026-11-26-01-x")
        self.assertIsNone(r["decisao"])
        self.assertIsNone(r["aprovacoes"])
        self.assertEqual(r["ideias_descartadas"], [])

    def test_sem_payload_o_status_fica_ausente_em_vez_de_chutado(self):
        self.concepcao("2026-11-26", "01-x")
        self.rodar()
        en = self.reg("2026-11-26", "2026-11-26-01-x")["entrada"]
        self.assertNotIn("status", en)
        self.assertNotIn("score", en)

    def test_com_a_oferta_ainda_no_payload_o_status_volta(self):
        self.concepcao("2026-11-26", "01-x")
        payload = {"padariaexemplo.exemplo.com/pao-de-fermentacao-natural": {
            "status": "escalando", "score": 61, "dias": 17, "anunciantes": ["Fulano"]}}
        self.rodar(payload=payload)
        en = self.reg("2026-11-26", "2026-11-26-01-x")["entrada"]
        self.assertEqual(en["status"], "escalando")
        self.assertEqual(en["score"], 61)
        self.assertEqual(en["anunciantes"], ["Fulano"])
        # A fonte e a Biblioteca de Anuncios da Meta: ela da anunciante, nao "operador". O campo
        # existia do painel do sistema antigo e saiu; esta linha impede que ele volte por descuido,
        # vazio, dando a impressao de que ha um dado ali.
        self.assertNotIn("operador", en)


class TestOsBuracosNaoDerrubamARodada(Base):
    def test_concepcao_sem_triagem_entra_sem_nota(self):
        u"""18 das 831 nao tem triagem.json: o agente nao chegou ao fim. Elas aparecem na tela como
        avaliadas sem nota, que e o que sao, em vez de nao aparecerem."""
        self.concepcao("2026-11-26", "01-x", triagem=None)
        n = self.rodar()
        self.assertEqual(n["escritos"], 1)
        r = self.reg("2026-11-26", "2026-11-26-01-x")
        self.assertIsNone(r["nota"])
        self.assertFalse(r["aprovado_triagem"])

    def test_concepcao_sem_pagina_txt_ainda_entra_com_o_id_como_titulo(self):
        self.concepcao("2026-11-26", "01-sem-pagina", pagina=None)
        self.rodar()
        en = self.reg("2026-11-26", "2026-11-26-01-sem-pagina")["entrada"]
        self.assertEqual(en["url"], "")
        self.assertTrue(en["titulo"])

    def test_json_quebrado_nao_derruba_a_rodada_e_e_contado(self):
        p = self.concepcao("2026-11-26", "01-quebrado")
        with io.open(os.path.join(p, "modelagens.json"), "w", encoding="utf-8") as f:
            f.write(u"{isto nao e json")
        n = self.rodar()
        self.assertEqual(n["escritos"], 1)
        self.assertEqual(self.reg("2026-11-26", "2026-11-26-01-quebrado")["modelagens"], [])

    def test_arquivo_solto_no_lote_nao_vira_concepcao(self):
        os.makedirs(os.path.join(self.garimpo, "2026-11-26"))
        with io.open(os.path.join(self.garimpo, "2026-11-26", "_nota.txt"), "w", encoding="utf-8") as f:
            f.write(u"x")
        self.assertEqual(self.rodar()["escritos"], 0)

    def test_pasta_que_nao_tem_nome_de_data_e_ignorada(self):
        u"""GARIMPO tem so lotes, mas uma pasta solta ali nao pode virar um lote de mentira: o
        `registro()` do painel acha o arquivo por id[:10], e um nome que nao e data nunca acha."""
        self.concepcao("rascunho", "01-x")
        self.assertEqual(self.rodar()["escritos"], 0)


class TestOIndiceDoLote(Base):
    def test_o_lote_json_lista_os_ids_na_ordem_da_pasta(self):
        for n in ("03-c", "01-a", "02-b"):
            self.concepcao("2026-11-26", n)
        self.rodar()
        with io.open(os.path.join(self.dados, "2026-11-26", "_lote.json"), encoding="utf-8") as f:
            info = json.load(f)
        self.assertEqual(info["ids"], ["2026-11-26-01-a", "2026-11-26-02-b", "2026-11-26-03-c"])

    def test_o_resumo_ja_entra_como_enviado(self):
        u"""Sem isso o publicar.py do proximo ticket acharia o lote novo e mandaria no Telegram o
        resumo de um garimpo de setembro."""
        self.concepcao("2026-09-17", "01-a")
        self.rodar()
        with io.open(os.path.join(self.dados, "2026-09-17", "_lote.json"), encoding="utf-8") as f:
            self.assertTrue(json.load(f).get("resumo_enviado"))

    def test_varios_lotes_viram_varias_pastas(self):
        self.concepcao("2026-09-17", "01-a")
        self.concepcao("2026-11-26", "01-b")
        n = self.rodar()
        self.assertEqual(n["lotes"], 2)
        self.assertEqual(sorted(os.listdir(self.dados)), ["2026-09-17", "2026-11-26"])


class TestNaoPisaNoQueJaExiste(Base):
    def test_cartao_que_ja_existe_nao_e_sobrescrito(self):
        u"""A rodada e para preencher buraco, nao para apagar o que o painel ja tem: um cartao vivo
        pode ter decisao do operador, e ela nao volta se for por cima."""
        self.concepcao("2026-11-26", "01-x")
        os.makedirs(os.path.join(self.dados, "2026-11-26"))
        alvo = os.path.join(self.dados, "2026-11-26", "2026-11-26-01-x.json")
        with io.open(alvo, "w", encoding="utf-8") as f:
            f.write(json.dumps({"id": "2026-11-26-01-x", "decisao": {"persona": "escolhida"}}))
        n = self.rodar()
        self.assertEqual(n["escritos"], 0)
        self.assertEqual(n["ja_existiam"], 1)
        with io.open(alvo, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["decisao"]["persona"], "escolhida")

    def test_o_lote_json_que_ja_existe_tambem_fica(self):
        self.concepcao("2026-11-26", "01-x")
        os.makedirs(os.path.join(self.dados, "2026-11-26"))
        alvo = os.path.join(self.dados, "2026-11-26", "_lote.json")
        with io.open(alvo, "w", encoding="utf-8") as f:
            f.write(json.dumps({"ids": ["outro"], "resumo_enviado": "2026-11-26 00:40"}))
        self.rodar()
        with io.open(alvo, encoding="utf-8") as f:
            self.assertEqual(json.load(f)["ids"], ["outro"])


if __name__ == "__main__":
    unittest.main()
