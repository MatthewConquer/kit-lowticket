# -*- coding: utf-8 -*-
u"""O botão "Escrever a copy" da aba Criativos, e o modo gravado no criativo.

O operador anexa os takes, escolhe o modo e manda escrever. A busca roda na hora, o pedido fica
gravado e o ticket entra na fila. A escrita em si é do agente, no fluxo escrever-copy-criativo.

Duas regras que o código segura, não o agente:

  SEM TAKE NÃO ESCREVE. É a ordem que o operador fixou, e o criar() já a cobrava para produzir vídeo:
  copy escrita antes dos takes é copy que o material não ilustra.

  O MODO FICA NO CRIATIVO. A copy de um criativo vem de um modo só, nunca dos dois, então o modo é
  propriedade daquele criativo e não da oferta. Guardado, depois dá para saber qual modo converte.
"""
import io
import json
import os
import shutil
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

from construcao import copy_criativo as CC
from construcao import criativos as C
from motor import config


def banco_falso(raiz):
    os.makedirs(os.path.join(raiz, u"fontes", u"a1"))
    linhas = [{u"slug": u"a1", u"formato": u"cartilhas de poda", u"nicho": u"pomar",
               u"persona": u"podador", u"destino": u"pomar.exemplo.com", u"anunciante": u"Pomar",
               u"palavras": 140, u"narracao": u"copy", u"gancho": u"abre assim", u"volume": u"",
               u"momento": u"", u"promessa": u"p", u"oferta_chama": u"", u"preco_falado": False,
               u"onde": u"fontes"}]
    with io.open(os.path.join(raiz, u"indice.json"), "w", encoding="utf-8") as f:
        f.write(json.dumps(linhas, ensure_ascii=False))
    with io.open(os.path.join(raiz, u"fontes", u"a1", u"copy.md"), "w", encoding="utf-8") as f:
        f.write(u"# a1\n\nfala\n")
    return raiz


class Base(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)
        # config.FILA_DIR e constante de modulo lida no import, e o agentes.env ja injetou OFERTAS_DIR
        # no ambiente antes de qualquer setdefault daqui: isolar pelo os.environ NAO funciona. Este e o
        # padrao da casa, e sem ele os tickets deste teste foram parar na fila de producao em
        # 07/10/2026, onde o despachante executou dez deles.
        self._orig = (config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR)
        config.OFERTAS_DIR = tempfile.mkdtemp()
        config.FILA_DIR = tempfile.mkdtemp()
        config.LOGS_DIR = tempfile.mkdtemp()
        self.addCleanup(self._devolver)
        self.oferta = os.path.join(self.tmp, u"oferta")
        os.makedirs(os.path.join(self.oferta, u"docs"))
        self.bancos = {m: banco_falso(os.path.join(self.tmp, u"b-" + m))
                       for m in (u"produto", u"storytelling")}
        # Id proprio por teste: a FILA_DIR e compartilhada com os outros testes e nao e minha para
        # limpar. Varrer o diretorio inteiro aqui derrubou os 11 testes quando outro modulo rodou antes
        # e deixou uma subpasta la.
        self.t = {u"id": u"constr-%s" % os.path.basename(self.tmp)[-8:], u"oferta": u"CONSTRUCAO/x",
                  u"entrada": {u"titulo": u"Oferta X"}}

    def _devolver(self):
        config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR = self._orig

    def com_takes(self):
        d = os.path.join(self.oferta, u"Criativos", u"takes")
        os.makedirs(d)
        with io.open(os.path.join(d, u"t1.mp4"), "wb") as f:
            f.write(b"video")

    def enfileirar(self, **kw):
        kw.setdefault(u"modo", u"produto")
        kw.setdefault(u"formato", u"cartilhas de poda")
        kw.setdefault(u"nicho", u"pomar de quintal")
        kw.setdefault(u"persona", u"podador")
        kw.setdefault(u"quantas", 3)
        kw.setdefault(u"bancos", self.bancos)
        return CC.enfileirar(self.oferta, self.t, **kw)


class TestEnfileirar(Base):
    def test_sem_take_nao_escreve(self):
        u"""A ordem que o operador fixou: take, modo, copy. O criar() já cobrava o mesmo."""
        tid, erro, _ = self.enfileirar()
        self.assertIsNone(tid)
        self.assertIn(u"take", erro.lower())

    def test_modo_manual_nao_enfileira_nada(self):
        self.com_takes()
        tid, erro, _ = self.enfileirar(modo=u"manual")
        self.assertIsNone(tid)
        self.assertIn(u"manual", erro.lower())

    def test_modo_desconhecido_e_recusado(self):
        self.com_takes()
        tid, erro, _ = self.enfileirar(modo=u"inventado")
        self.assertIsNone(tid)
        self.assertTrue(erro)

    def test_com_take_e_modo_grava_o_pedido_e_enfileira(self):
        self.com_takes()
        tid, erro, ped = self.enfileirar()
        self.assertIsNone(erro)
        self.assertTrue(tid)
        self.assertEqual(len(ped[u"modelos"]), 1)
        caminho = os.path.join(config.FILA_DIR, tid + u".json")
        self.assertTrue(os.path.exists(caminho))

    def test_o_ticket_aponta_o_fluxo_e_os_arquivos(self):
        self.com_takes()
        tid, _, _ = self.enfileirar()
        with io.open(os.path.join(config.FILA_DIR, tid + u".json"), encoding="utf-8") as f:
            tk = json.load(f)
        self.assertEqual(tk[u"fluxo"], u"escrever-copy-criativo")
        self.assertEqual(tk[u"estado"], u"pendente")
        self.assertEqual(tk[u"oferta"], self.t[u"oferta"])
        for campo in (u"pedido", u"saida_copys", u"quantas", u"nome_modo"):
            self.assertIn(campo, tk[u"entrada"], campo)
        self.assertTrue(tk[u"entrada"][u"pedido"].endswith(u".json"))
        self.assertTrue(tk[u"entrada"][u"saida_copys"].endswith(u".md"))

    def test_os_caminhos_do_ticket_sao_relativos_a_oferta(self):
        u"""Caminho absoluto no ticket quebra quando a pasta muda de lugar."""
        self.com_takes()
        tid, _, _ = self.enfileirar()
        with io.open(os.path.join(config.FILA_DIR, tid + u".json"), encoding="utf-8") as f:
            tk = json.load(f)
        for campo in (u"pedido", u"saida_copys"):
            self.assertFalse(os.path.isabs(tk[u"entrada"][campo]), campo)
            self.assertTrue(tk[u"entrada"][campo].startswith(u"Criativos/"), campo)

    def test_rodada_nova_nao_sobrescreve_a_anterior(self):
        self.com_takes()
        a, _, _ = self.enfileirar()
        b, _, _ = self.enfileirar()
        self.assertNotEqual(a, b)
        self.assertTrue(os.path.exists(os.path.join(config.FILA_DIR, a + u".json")))

    def test_banco_sem_oferta_parecida_nao_enfileira_e_explica(self):
        self.com_takes()
        tid, erro, ped = self.enfileirar(formato=u"moldes de croche", nicho=u"artesanato",
                                         persona=u"artesa")
        self.assertIsNone(tid)
        self.assertTrue(erro)
        self.assertEqual(ped[u"modelos"], [])


class TestModoNoCriativo(Base):
    def test_o_criativo_guarda_de_que_modo_a_copy_veio(self):
        self.com_takes()
        tid, erro = C.criar(self.oferta, self.t, u"um", u"uma copy com tamanho suficiente para passar",
                            modo_copy=u"storytelling")
        self.assertIsNone(erro)
        with io.open(os.path.join(self.oferta, u"Criativos", u"01-um", u"meta.json"),
                     encoding="utf-8") as f:
            meta = json.load(f)
        self.assertEqual(meta[u"modo_copy"], u"storytelling")

    def test_sem_modo_informado_fica_manual(self):
        u"""A copy colada à mão é copy manual: o campo nunca fica em branco mentindo neutralidade."""
        self.com_takes()
        C.criar(self.oferta, self.t, u"dois", u"uma copy com tamanho suficiente para passar")
        with io.open(os.path.join(self.oferta, u"Criativos", u"01-dois", u"meta.json"),
                     encoding="utf-8") as f:
            meta = json.load(f)
        self.assertEqual(meta[u"modo_copy"], u"manual")

    def test_o_listar_devolve_o_modo(self):
        self.com_takes()
        C.criar(self.oferta, self.t, u"tres", u"uma copy com tamanho suficiente para passar",
                modo_copy=u"produto")
        itens = C.listar(self.oferta)
        self.assertEqual(itens[0][u"modo_copy"], u"produto")


if __name__ == "__main__":
    unittest.main()
