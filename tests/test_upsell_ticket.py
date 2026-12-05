# -*- coding: utf-8 -*-
u"""A ficha do upsell em app e o ticket `app-<slug>`.

Quem escolhe a oferta que vai ter upsell é o dono, a dedo, pelo botão na tela da construção
(decisão dele em 09/11/2026). Este módulo é o que transforma os quatro campos do formulário dele
numa ficha e num ticket.

Os quatro campos são o que nenhuma leitura do repositório deduz: o que o app faz em uma linha, os
mercados da v1, as regras fixas do produto e a forma de venda. O resto (persona, página, bumps,
material) o `{oferta_dir}` já entrega ao agente, porque o ticket roda dentro da pasta da oferta.

As sugestões de bump saem do `bumps_escolhidos` do ticket `bump-<slug>`, que é o que foi ao
checkout. O `docs/05-bumps.md` é a lista de CANDIDATOS (os do concorrente mais os nossos três), e
por isso só vale como reserva: afirmar que ele era a fonte foi um dos erros da primeira versão do
design.
"""
import io
import json
import os
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

from motor import config
from painel import dados as D
from construcao import upsell as U


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = (config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR)
        config.OFERTAS_DIR = tempfile.mkdtemp()
        config.FILA_DIR = tempfile.mkdtemp()
        config.LOGS_DIR = tempfile.mkdtemp()
        self.addCleanup(self._devolver)
        self.pasta = os.path.join(config.OFERTAS_DIR, u"CONSTRUCAO", u"x")
        os.makedirs(self.pasta)
        self.t = self.construcao()

    def _devolver(self):
        config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR = self._orig

    def caminho(self, tid):
        return os.path.join(config.FILA_DIR, tid + u".json")

    def construcao(self, id_=u"constr-x", pronta=True, idioma=u"pt", oferta=u"CONSTRUCAO/x"):
        t = {u"id": id_, u"oferta": oferta, u"fluxo": u"construir-oferta",
             u"estado": u"concluido" if pronta else u"em_andamento", u"passo": 22,
             u"entrada": {u"titulo": u"Guias de Acesso", u"idioma": idioma}}
        with io.open(self.caminho(id_), "w", encoding="utf-8") as f:
            f.write(json.dumps(t, ensure_ascii=False))
        return t

    def ticket_bump(self, nomes):
        t = {u"id": u"bump-x", u"oferta": u"CONSTRUCAO/x", u"fluxo": u"produzir-bumps",
             u"estado": u"concluido", u"passo": 7,
             u"entrada": {u"bumps_escolhidos": [{u"n": i, u"nome": n, u"origem": u"nosso"}
                                                for i, n in enumerate(nomes, 1)]}}
        with io.open(self.caminho(u"bump-x"), "w", encoding="utf-8") as f:
            f.write(json.dumps(t, ensure_ascii=False))
        return t

    def gravar(self, rel, texto):
        p = os.path.join(self.pasta, rel)
        if not os.path.isdir(os.path.dirname(p)):
            os.makedirs(os.path.dirname(p))
        with io.open(p, "w", encoding="utf-8") as f:
            f.write(texto)

    def form(self, **kw):
        base = {u"app_faz": [u"informa o órgão, clica e recebe o laudo"], u"mercados": [u"BR"],
                u"regras_fixas": [u""], u"forma_venda": [u"pagamento único"]}
        for k, v in kw.items():
            base[k] = v if isinstance(v, list) else [v]
        return base


class TestBumpsSugeridos(Base):
    def test_vem_do_bumps_escolhidos_quando_o_ticket_bump_existe(self):
        self.ticket_bump([u"Mapa dos Cortes com Osso", u"Checklist do Pátio"])
        self.assertEqual(U.bumps_sugeridos(self.t), [u"Mapa dos Cortes com Osso", u"Checklist do Pátio"])

    def test_sem_ticket_bump_cai_no_05_bumps_md(self):
        self.gravar(u"docs/05-bumps.md",
                    u'# ORDER BUMPS\n\n## Bumps do concorrente\n\n### ORDER BUMP 1: "Do concorrente"\n\n'
                    u'## Bumps nossos\n\n### ORDER BUMP 1: "60 Guias de Van"\n\n'
                    u'### ORDER BUMP 2: "40 Guias de Trator"\n')
        self.assertEqual(U.bumps_sugeridos(self.t), [u"60 Guias de Van", u"40 Guias de Trator"])

    def test_o_bump_do_concorrente_nao_entra_como_sugestao(self):
        u"""O app sai de um bump NOSSO: o do concorrente nem material tem aqui."""
        self.gravar(u"docs/05-bumps.md",
                    u'## Bumps do concorrente\n\n### ORDER BUMP 1: "Do concorrente"\n\n'
                    u'## Bumps nossos\n\n### ORDER BUMP 1: "60 Guias de Van"\n')
        self.assertEqual(U.bumps_sugeridos(self.t), [u"60 Guias de Van"])

    def test_sem_nenhum_dos_dois_devolve_lista_vazia(self):
        u"""Das 111 pastas de CONSTRUCAO, só 32 têm Bumps/ e só 23 têm ticket bump-."""
        self.assertEqual(U.bumps_sugeridos(self.t), [])


class TestTextoDaFicha(Base):
    def test_traz_os_quatro_campos(self):
        txt = U.texto_da_ficha(self.form(app_faz=u"informa o órgão, clica e recebe o laudo",
                                         mercados=[u"BR", u"LT"],
                                         regras_fixas=u"nunca sugerir diagnóstico",
                                         forma_venda=u"assinatura"))
        for pedaco in (u"informa o órgão", u"BR", u"LT", u"nunca sugerir diagnóstico", u"assinatura"):
            self.assertIn(pedaco, txt)

    def test_regras_fixas_em_branco_nao_quebra(self):
        self.assertIn(u"nenhuma", U.texto_da_ficha(self.form(regras_fixas=u"")).lower())

    def test_a_ficha_diz_que_quem_escolheu_foi_o_dono(self):
        u"""A skill projetar-micro-saas espera a "ficha da decisão" como item 1. Aqui a decisão é do
        dono no formulário, e a ficha tem que dizer isso, senão o agente procura um ranqueamento."""
        self.assertIn(u"dono", U.texto_da_ficha(self.form()).lower())


class TestCriar(Base):
    def test_cria_o_ticket_com_o_fluxo_e_a_prioridade_certos(self):
        tid, erro = U.criar(self.t, self.form())
        self.assertIsNone(erro)
        self.assertEqual(tid, u"app-x")
        novo = D.ticket(tid)
        self.assertEqual(novo[u"fluxo"], u"projetar-upsell")
        self.assertEqual(novo[u"prioridade"], 3)
        self.assertEqual(novo[u"origem"], self.t[u"id"])
        self.assertEqual(novo[u"oferta"], self.t[u"oferta"])
        self.assertEqual(novo[u"estado"], u"pendente")
        self.assertEqual(novo[u"passo"], 0)

    def test_a_ficha_viaja_na_entrada_do_ticket(self):
        tid, erro = U.criar(self.t, self.form(app_faz=u"informa X, clica e recebe Y"))
        self.assertIn(u"informa X", D.ticket(tid)[u"entrada"][u"ficha"])

    def test_o_titulo_da_oferta_continua_na_entrada(self):
        u"""O fluxo usa {entrada[titulo]} nos avisos, como todas as outras fases."""
        tid, erro = U.criar(self.t, self.form())
        self.assertEqual(D.ticket(tid)[u"entrada"][u"titulo"], u"Guias de Acesso")

    def test_oferta_traduzida_leva_o_idioma_no_id(self):
        u"""trad-fr-x é raiz tanto quanto constr-x: a fase tem que abrir nas duas."""
        t = self.construcao(id_=u"trad-fr-x", idioma=u"fr")
        tid, erro = U.criar(t, self.form())
        self.assertIsNone(erro)
        self.assertEqual(tid, u"app-fr-x")

    def test_o_segundo_clique_e_recusado_sem_sobrescrever(self):
        U.criar(self.t, self.form())
        # ler ANTES de abrir para escrita: o "w" zera o arquivo na hora em que o with entra
        rodando = dict(D.ticket(u"app-x"), estado=u"em_andamento", passo=5)
        with io.open(self.caminho(u"app-x"), "w", encoding="utf-8") as f:
            f.write(json.dumps(rodando, ensure_ascii=False))
        tid, erro = U.criar(self.t, self.form())
        self.assertIsNone(tid)
        self.assertIn(u"já existe", erro)
        self.assertEqual(D.ticket(u"app-x")[u"passo"], 5)

    def test_app_faz_em_branco_e_recusado(self):
        tid, erro = U.criar(self.t, self.form(app_faz=u"   "))
        self.assertIsNone(tid)
        self.assertIn(u"o que o app faz", erro)
        self.assertIsNone(D.ticket(u"app-x"))

    def test_ticket_que_nao_e_raiz_e_recusado(self):
        t = self.construcao(id_=u"compl-x")
        tid, erro = U.criar(t, self.form())
        self.assertIsNone(tid)
        self.assertIn(u"oferta", erro)

    def test_pagina_nao_pronta_e_recusada(self):
        t = self.construcao(id_=u"constr-y", pronta=False)
        tid, erro = U.criar(t, self.form())
        self.assertIsNone(tid)
        self.assertIn(u"página", erro)

    def test_sem_mercado_marcado_usa_o_idioma_da_oferta(self):
        t = self.construcao(id_=u"trad-fr-x", idioma=u"fr")
        tid, erro = U.criar(t, self.form(mercados=[]))
        self.assertIsNone(erro)
        self.assertIn(u"FR", D.ticket(tid)[u"entrada"][u"ficha"])


class TestPreparar(Base):
    u"""Passo 1 do fluxo: a ficha sai da entrada do ticket e vira arquivo na pasta da oferta."""

    def test_grava_a_ficha_do_ticket_em_disco(self):
        tid, erro = U.criar(self.t, self.form(app_faz=u"informa X, clica e recebe Y"))
        self.assertEqual(U.preparar(tid, self.pasta), [])
        with io.open(os.path.join(self.pasta, u"Upsell", u"ficha.md"), encoding="utf-8") as f:
            self.assertIn(u"informa X", f.read())

    def test_ticket_sem_ficha_reprova(self):
        with io.open(self.caminho(u"app-y"), "w", encoding="utf-8") as f:
            f.write(json.dumps({u"id": u"app-y", u"oferta": u"CONSTRUCAO/x", u"entrada": {}}, ensure_ascii=False))
        self.assertTrue(any(u"ficha" in x for x in U.preparar(u"app-y", self.pasta)))

    def test_ticket_que_nao_existe_reprova(self):
        self.assertTrue(any(u"não encontrado" in x for x in U.preparar(u"app-nada", self.pasta)))

    def test_ferramenta_que_falta_reprova_dizendo_qual(self):
        u"""O fluxo não deve começar a pesquisa para descobrir no passo 6 que o yt-dlp não existe."""
        orig = U.FERRAMENTAS
        U.FERRAMENTAS = (u"ferramenta-que-nao-existe-mesmo",)
        self.addCleanup(setattr, U, u"FERRAMENTAS", orig)
        faltas = U.preparar(u"app-x", self.pasta)
        self.assertTrue(any(u"ferramenta-que-nao-existe-mesmo" in x for x in faltas), faltas)


if __name__ == "__main__":
    unittest.main()
