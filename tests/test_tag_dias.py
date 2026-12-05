# -*- coding: utf-8 -*-
"""A tag "N dias rodando" ao lado de rodando/escalando nas concepções (lista, card e página da concepção).

O número é o dias da entrada: o max_days da coleta no dia do garimpo, a idade do anúncio mais antigo da oferta. 0 ou
vazio é anúncio sem data na Biblioteca (não "começou hoje"), e aí não sai tag nenhuma.
"""
import unittest
try:
    from unittest import mock
except ImportError:  # pragma: no cover
    import mock
from painel import telas


def reg(**en):
    base = {"url": "https://x.site/oferta", "titulo": u"Oferta X", "status": "rodando"}
    base.update(en)
    return {"id": "2026-09-28-01-oferta-x", "entrada": base, "triagem": {"nicho": u"nicho"}, "nota": 8, "modelagens": [], "aprovado_triagem": True}


class TestTagDias(unittest.TestCase):
    def setUp(self):
        for alvo, kw in ((telas.D, dict(capa_concepcao=lambda r: None)),):
            p = mock.patch.multiple(alvo, **kw); p.start(); self.addCleanup(p.stop)
        p = mock.patch("painel.pastas.pasta_de", lambda id_: None); p.start(); self.addCleanup(p.stop)

    def test_plural_e_singular(self):
        self.assertIn(u"5 dias rodando", telas._tag_dias({"dias": 5}))
        self.assertIn(u"1 dia rodando", telas._tag_dias({"dias": 1}))
        self.assertNotIn(u"1 dias", telas._tag_dias({"dias": 1}))

    def test_sem_dias_nao_sai_tag(self):
        for v in (0, None, "", "abc", -3):
            self.assertEqual(telas._tag_dias({"dias": v}), u"", v)
        self.assertEqual(telas._tag_dias({}), u"")

    def test_texto_numerico_vale(self):
        self.assertIn(u"12 dias rodando", telas._tag_dias({"dias": "12"}))

    def test_lista_mostra_ao_lado_do_status(self):
        h = telas._item_concepcao(reg(dias=5))
        self.assertIn(u"rodando</span> <span class=\"tag\"", h)
        self.assertIn(u"5 dias rodando", h)

    def test_card_empilha_as_duas_tags_no_canto(self):
        h = telas._card_concepcao(reg(status="escalando", dias=11))
        self.assertIn(u'<div class="tags"><span class="tag escalando">', h)
        self.assertIn(u"11 dias rodando", h)

    def test_card_e_lista_sem_dias_ficam_so_com_o_status(self):
        for f in (telas._item_concepcao, telas._card_concepcao):
            h = f(reg(dias=0))
            self.assertIn(u'<span class="tag rodando"><i></i>rodando</span>', h)
            self.assertNotIn(u"dias rodando", h)

    def test_css_do_card_empilha_as_tags(self):
        from painel import ui
        self.assertIn(u".cardc .thumb .tags .tag{position:static}", ui.CSS if hasattr(ui, "CSS") else open(ui.__file__, encoding="utf-8").read())


if __name__ == "__main__":
    unittest.main()
