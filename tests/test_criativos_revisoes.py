# -*- coding: utf-8 -*-
u"""A linha "Revisões" da aba Criativos, e os formatos de revisão que existem em disco.

Por que existe: a tela conhecia dois formatos, a troca de take (com `trecho`) e a troca de legenda. O
formato que o refazer grava de verdade é um TERCEIRO, do criativo inteiro, com o motivo escrito e sem
`trecho`. A linha estourava com KeyError no meio do HTML, o servidor fechava a conexão sem resposta, e
a aba inteira daquela oferta virava erro de rede no navegador, não página de erro.

Em 07/11/2026 esse era o estado da criativo de referência, e as três revisões dela eram as únicas de todo o
sistema: o formato tratado nunca aparecia em lugar nenhum, e o único que aparecia derrubava a tela.
"""
import io, json, os, re, tempfile, unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

from motor import config
from painel import tela_criativos as TC

# o que esta gravado de verdade na criativo de referência
REFEITO = {"k": 1, "ticket": "criat-02-poda-fruteiras-02-r1", "quando": "2026-10-08 14:22",
           "motivo": u"a timeline ligava frases a takes que contradiziam a narração"}
TAKE = {"k": 2, "tipo": "take", "trecho": 3, "de": "t1.mp4", "para": "t2.mp4"}
LEGENDA = {"k": 3, "tipo": "legenda", "legenda": u"palavra por palavra"}
SEM_NOME = {"k": 4}


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = (config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR)
        config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR = (tempfile.mkdtemp(), tempfile.mkdtemp(), tempfile.mkdtemp())
        self.addCleanup(self._devolver)
        self.id = u"constr-teste-rev"
        self.t = {u"id": self.id, u"oferta": u"CONSTRUCAO/teste-rev", u"fluxo": u"construir-oferta",
                  u"estado": u"concluido", u"passo": 0, u"entrada": {u"titulo": u"Oferta de teste"}}
        with io.open(os.path.join(config.FILA_DIR, self.id + u".json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(self.t, ensure_ascii=False))
        self.pasta = os.path.join(config.OFERTAS_DIR, u"CONSTRUCAO", u"teste-rev")
        os.makedirs(os.path.join(self.pasta, u"Criativos", u"takes"))
        with io.open(os.path.join(self.pasta, u"Criativos", u"takes", u"t1.mp4"), "wb") as f:
            f.write(b"video")

    def _devolver(self):
        config.OFERTAS_DIR, config.FILA_DIR, config.LOGS_DIR = self._orig

    def criativo(self, revisoes):
        d = os.path.join(self.pasta, u"Criativos", u"01-um-criativo")
        os.makedirs(d, exist_ok=True)
        with io.open(os.path.join(d, u"meta.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps({u"nome": u"Um criativo", u"criado": u"2026-10-08 14:00",
                                u"revisoes": revisoes}, ensure_ascii=False))
        with io.open(os.path.join(d, u"copy.txt"), "w", encoding="utf-8") as f:
            f.write(u"fala do criativo")
        return d

    def linha(self, revisoes):
        u"""A linha "Revisões: ..." da tela, já sem as tags."""
        self.criativo(revisoes)
        html = TC.tela(self.t)
        self.assertIn(u"</html>", html, u"a tela não chegou ao fim")
        m = re.search(u'Revisões: (.*?)</p>', html, re.S)
        self.assertTrue(m, u"a tela não escreveu a linha de revisões")
        return re.sub(u"<[^>]+>", u"", m.group(1)).strip()


class TestARevisaoQueDerrubava(Base):
    def test_a_revisao_do_refazer_nao_derruba_a_tela(self):
        self.assertIn(u"v1", self.linha([REFEITO]))

    def test_e_mostra_o_motivo_que_esta_gravado(self):
        self.assertIn(u"contradiziam a narra", self.linha([REFEITO]))

    def test_motivo_longo_sai_cortado_e_nao_estoura_a_linha(self):
        r = dict(REFEITO, motivo=u"x" * 400)
        self.assertLess(len(self.linha([r])), 200)


class TestOsOutrosFormatos(Base):
    def test_a_troca_de_take_continua_descrita(self):
        self.assertEqual(self.linha([TAKE]), u"v2 trecho 3: t1.mp4 → t2.mp4")

    def test_a_troca_de_legenda_continua_descrita(self):
        self.assertEqual(self.linha([LEGENDA]), u"v3 legenda: palavra por palavra")

    def test_formato_desconhecido_vira_uma_linha_em_vez_de_excecao(self):
        u"""Nenhum formato de revisão pode derrubar a aba inteira de novo."""
        self.assertIn(u"v4", self.linha([SEM_NOME]))

    def test_os_quatro_juntos_saem_na_mesma_linha(self):
        texto = self.linha([REFEITO, TAKE, LEGENDA, SEM_NOME])
        for x in (u"v1", u"v2", u"v3", u"v4"):
            self.assertIn(x, texto)
        self.assertEqual(texto.count(u";"), 3)


class TestATelaInteira(Base):
    def test_a_aba_responde_com_a_revisao_de_verdade(self):
        u"""O sintoma era pior que uma exceção na tela: conexão fechada, erro de rede no navegador."""
        self.criativo([REFEITO])
        html = TC.tela(self.t)
        self.assertIn(u"Criativos produzidos", html)
        self.assertIn(u"Um criativo", html)


class TestPersonaEmLista(Base):
    def test_a_aba_abre_com_quem_compra_em_lista(self):
        u"""A busca da copy é montada ao desenhar a aba: persona em lista derrubava a tela inteira."""
        with io.open(os.path.join(self.pasta, u"persona.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps({u"headline": u"100 RDS Visuais para Frotas",
                                u"quem_compra": [u"gestor de frota", u"técnico de segurança"]}, ensure_ascii=False))
        self.criativo([REFEITO])
        self.assertIn(u"</html>", TC.tela(self.t))


if __name__ == "__main__":
    unittest.main()
