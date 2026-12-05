# -*- coding: utf-8 -*-
"""A produção dos order bumps de uma oferta clara na fila e na oferta (pedido do operador de 29/09/2026): o bump-,
o rbump- e o tbump- herdam o título da oferta, e na fila pareciam a própria oferta rodando de novo. Agora a linha diz
'Order bumps · <oferta> (<idioma>)', lista os bumps marcados (em pt-BR quando a oferta tem a tradução, com o original
menor) e o passo; o cartão da construção e a página da oferta mostram 'order bumps: produzindo · passo N de M' ou
'order bumps: prontos (N)', a página com link para o cartão dos bumps (#bumps).

Por que existe: o operador não sabia, olhando a fila, se estava produzindo o bump daquela oferta ou não."""
import io, json, os, unittest
from tests.test_refazer_bumps import Base
from tests.test_bumps_ptbr import MD_EN, PTBR_1
from motor import config as _cfg
from construcao import bumps as B
from painel import dados as D, telas

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ESCOLHIDOS = [{"n": 1, "nome": u"Fig Tree Guides", "preco": u"$4.90", "id": u"01-fig-tree-guides", "origem": u"nosso"},
              {"n": 2, "nome": u"Pear Tree Guides", "preco": u"$3.90", "id": u"02-pear-tree-guides", "origem": u"nosso"}]


class BaseF(Base):
    def oferta_en(self, ptbr=None):
        """A tradução inglesa pronta (trad-en-x-latam, título com '(INGLÊS)') e, se pedido, o sidecar em pt-BR."""
        p = self.pasta(u"x-latam-en", MD_EN)
        if ptbr:
            with io.open(os.path.join(p, B.PTBR), "w", encoding="utf-8") as f: f.write(json.dumps(ptbr, ensure_ascii=False))
        return self.gravar({"id": "trad-en-x-latam", "oferta": "CONSTRUCAO/x-latam-en", "fluxo": "construir-idioma",
                            "entrada": {"titulo": u"Figueira (INGLÊS)", "idioma": "en"}})

    def bump(self, estado="pendente", passo=0, **kw):
        return self.gravar(dict({"id": "bump-en-x-latam", "oferta": "CONSTRUCAO/x-latam-en", "fluxo": "produzir-bumps", "estado": estado,
                                 "passo": passo, "origem": "trad-en-x-latam",
                                 "entrada": {"titulo": u"Figueira (INGLÊS)", "idioma": "en", "bumps_escolhidos": ESCOLHIDOS}}, **kw))

    def produzido(self, bid, pdf=True):
        d = os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", "x-latam-en", "Bumps", bid)
        os.makedirs(d, exist_ok=True)
        if pdf: open(os.path.join(d, bid + ".pdf"), "wb").close()
        open(os.path.join(d, "capa.jpg"), "wb").close()


class TestRotulo(BaseF):
    def test_o_bump_diz_que_e_order_bump_de_qual_oferta_e_idioma_sem_repetir(self):
        self.oferta_en()
        self.assertEqual(D.rotulo_ticket(self.bump()), u"Order bumps · Figueira (inglês)")

    def test_a_oferta_fica_so_com_o_titulo(self):
        self.assertEqual(D.rotulo_ticket(self.oferta_en()), u"Figueira (INGLÊS)")

    def test_rbump_e_tbump_dizem_o_que_sao(self):
        self.oferta_en()
        rb = self.gravar({"id": "rbump-en-x-latam", "oferta": "CONSTRUCAO/x-latam-en", "fluxo": "refazer-bumps", "entrada": {"titulo": u"Figueira (INGLÊS)", "idioma": "en"}})
        tb = self.gravar({"id": "tbump-en-x-latam", "oferta": "CONSTRUCAO/x-latam-en", "fluxo": "traduzir-bumps-ptbr", "entrada": {"titulo": u"Figueira (INGLÊS)", "idioma": "en"}})
        self.assertEqual(D.rotulo_ticket(rb), u"Refazer os order bumps · Figueira (inglês)")
        self.assertTrue(D.rotulo_ticket(tb).startswith(u"Order bumps em pt-BR"))

    def test_nomes_em_ptbr_quando_a_oferta_tem_a_traducao(self):
        self.oferta_en(ptbr={"idioma": "en", "bumps": {"01-fig-tree-guides": dict(PTBR_1)}})
        self.assertEqual(D.nomes_bumps(self.bump()), [(u"Cartilha de Figueiras de Vaso", u"Fig Tree Guides"), (None, u"Pear Tree Guides")])


class TestFila(BaseF):
    def test_a_linha_da_fila_mostra_rotulo_bumps_e_passo(self):
        self.oferta_en(ptbr={"idioma": "en", "bumps": {"01-fig-tree-guides": dict(PTBR_1)}})
        h = telas._linha_fila(1, self.bump(), 1)
        self.assertIn(u"Order bumps · Figueira (inglês)", h)
        self.assertIn(u"Cartilha de Figueiras de Vaso", h)                       # o pt-BR em cima
        self.assertIn(u"(Fig Tree Guides)</small>", h)                              # o original menor
        self.assertIn(u"2. Pear Tree Guides", h)                              # sem tradução: o original
        n = len(D.fluxo("produzir-bumps")["passos"])
        self.assertIn(u"passo 0 de %d · próximo:" % n, h)

    def test_rodando_o_item_mostra_rotulo_e_bumps_e_o_derivado_na_fila_nao_esta_pronto(self):
        self.oferta_en()
        h = telas._item_construcao(self.bump())
        self.assertIn(u"Order bumps · Figueira (inglês)", h)
        self.assertIn(u"1. Fig Tree Guides", h)
        self.assertNotIn(u"pronta para a sua verificação", h)                        # era a página da oferta, não o bump
        self.assertIn(u"na fila, esperando vaga", h)

    def test_a_pagina_fila_inteira(self):
        self.oferta_en(); self.bump()
        self.assertIn(u"Order bumps · Figueira (inglês)", telas.fila())

    def test_o_inicio_junta_os_tbump_na_fila_numa_linha(self):
        for n in ("a", "b", "c"):
            self.gravar({"id": "tbump-%s" % n, "oferta": "CONSTRUCAO/%s" % n, "fluxo": "traduzir-bumps-ptbr", "estado": "pendente", "passo": 0})
        h = telas.inicio()
        self.assertIn(u"order bumps para traduzir para o pt-BR", h)
        self.assertNotIn(u"Oferta tbump-a", h)

    def test_o_passo_do_tbump_tem_aviso(self):
        self.assertTrue(D.fluxo("traduzir-bumps-ptbr")["passos"][0].get("aviso"))


class TestEstadoBumps(BaseF):
    def test_nada_pedido_nem_feito(self):
        self.assertIsNone(D.estado_bumps(self.oferta_en()))

    def test_prontos_conta_as_pastas_com_pdf(self):
        t = self.oferta_en(); self.bump(estado="concluido", passo=7)
        self.produzido("01-fig-tree-guides"); self.produzido("02-pear-tree-guides"); self.produzido("03-sem-pdf", pdf=False)
        self.assertEqual(D.estado_bumps(t)["texto"], u"prontos (2)")
        self.assertEqual([b["id"] for b in D.bumps_prontos(D.pasta_oferta(t))], ["01-fig-tree-guides", "02-pear-tree-guides"])

    def test_produzindo_diz_o_passo_e_o_que_roda(self):
        t = self.oferta_en(); self.bump(estado="em_andamento", passo=2)
        p = D.fluxo("produzir-bumps")["passos"]
        s = D.estado_bumps(t)
        self.assertEqual(s["texto"], u"produzindo · passo 2 de %d · %s" % (len(p), p[2].get("aviso") or p[2]["nome"]))
        self.assertEqual(s["curto"], u"produzindo · passo 2 de %d" % len(p))

    def test_o_chip_do_cartao(self):
        t = self.oferta_en(); b = self.bump(estado="concluido", passo=7); self.produzido("01-fig-tree-guides")
        self.assertIn(u"order bumps: prontos (1)", telas._fases_da(t, [b]))
        b = self.bump(estado="em_andamento", passo=1)
        self.assertIn(u"order bumps: produzindo · passo 1 de", telas._fases_da(t, [b]))


    def test_rodada_nova_na_fila_nao_esconde_os_prontos(self):
        t = self.oferta_en(); b = self.bump(estado="pendente"); self.produzido("01-fig-tree-guides")
        self.assertEqual(D.estado_bumps(t)["texto"], u"na fila · já prontos (1)")
        self.assertIn(u"order bumps: na fila · já prontos (1)", telas._fases_da(t, [b]))
        self.produzido("02-pear-tree-guides", pdf=False)
        self.bump(estado="pausado")
        self.assertEqual(D.estado_bumps(t)["texto"], u"segurado · já prontos (1)")


class TestPagina(BaseF):
    def test_a_oferta_tem_o_chip_com_link_para_o_cartao(self):
        self.oferta_en(); self.bump(estado="em_andamento", passo=1)
        h = telas.construcao("trad-en-x-latam")
        self.assertIn(u'id="bumps"', h)
        self.assertIn(u'href="#bumps"><i></i>order bumps: produzindo · passo 1 de', h)
        self.assertIn(u"material dos order bumps: produzindo", h)

    def test_a_pagina_do_bump_diz_de_qual_oferta_e(self):
        self.oferta_en(); self.bump()
        h = telas.construcao("bump-en-x-latam")
        self.assertIn(u'href="/construcao/trad-en-x-latam#bumps"', h)
        self.assertIn(u"1. Fig Tree Guides", h)
        self.assertIn(u"Order bumps · Figueira (inglês)", h)


if __name__ == "__main__":
    unittest.main()
