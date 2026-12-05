# -*- coding: utf-8 -*-
import json, os, tempfile, unittest
from unittest import mock
os.environ["OFERTAS_DIR"] = tempfile.mkdtemp()
from construcao import formatos as F


class TestReel(unittest.TestCase):
    def test_esta_na_lista(self):
        self.assertIn("reel", F.TIPOS)
        nomes = dict((t, n) for t, n, _ in F.FORMATOS)
        self.assertEqual(nomes["reel"], u"Reel de conteúdo")

    def test_opcoes_do_form(self):
        fmt, el = F.opcoes_do_form({"formato": ["reel"], "rl_fundo": ["paginas"], "rl_marca": ["@tallerlatino"]})
        self.assertEqual(fmt["tipo"], "reel"); self.assertEqual(fmt["fundo"], "paginas")
        self.assertEqual(fmt["marca"], "@tallerlatino"); self.assertFalse(fmt["so_hook"])
        fmt2, _ = F.opcoes_do_form({"formato": ["reel"]})
        self.assertEqual(fmt2["fundo"], "paginas"); self.assertEqual(fmt2["marca"], u"")

    def _criativo(self, dur=20.0):
        od = tempfile.mkdtemp(); cd = os.path.join(od, "Criativos", "01-x"); os.makedirs(cd)
        with open(os.path.join(cd, "timeline.json"), "w", encoding="utf-8") as f:
            json.dump({"segments": [{"inicio": 0.0, "fim": dur, "take": "t1"}]}, f)
        return od, cd

    def test_montar_com_fecho(self):
        od, cd = self._criativo()
        meta = {"formato": {"tipo": "reel", "fundo": "take", "marca": "@tallerlatino"}}
        comp = F.montar(od, cd, meta, os.path.join(cd, "_t"))
        total = comp["total"]
        self.assertIn("fecho", comp)
        self.assertEqual(comp["fecho"]["texto"], u"link na bio · @tallerlatino")
        self.assertGreaterEqual(comp["fecho"]["de"], 0.0)
        self.assertAlmostEqual(comp["fecho"]["ate"] - comp["fecho"]["de"], min(2.5, total), places=2)

    def test_montar_com_fecho_video_curto_cobre_o_video_inteiro(self):
        # duracao_total() sem transcricao.json cai no piso de 2 s (tpad); o fecho não pode começar antes de 0
        od, cd = self._criativo()
        meta = {"formato": {"tipo": "reel", "fundo": "take", "marca": "@tallerlatino"}}
        comp = F.montar(od, cd, meta, os.path.join(cd, "_t"))
        self.assertEqual(comp["fecho"]["de"], 0.0)
        self.assertAlmostEqual(comp["fecho"]["ate"], 2.0, places=2)

    def test_montar_com_fecho_video_longo(self):
        # criativo de 30 s (duracao_total mockado, sem depender de narração/transcrição real)
        od, cd = self._criativo(dur=30.0)
        meta = {"formato": {"tipo": "reel", "fundo": "take", "marca": "@tallerlatino"}}
        with mock.patch.object(F, "duracao_total", return_value=30.0):
            comp = F.montar(od, cd, meta, os.path.join(cd, "_t"))
        self.assertAlmostEqual(comp["total"], 30.0, places=2)
        self.assertAlmostEqual(comp["fecho"]["de"], 27.5, places=2)
        self.assertAlmostEqual(comp["fecho"]["ate"] - comp["fecho"]["de"], 2.5, places=2)

    def test_sem_marca_nao_poe_fecho(self):
        od, cd = self._criativo()
        comp = F.montar(od, cd, {"formato": {"tipo": "reel", "fundo": "take", "marca": u""}}, os.path.join(cd, "_t"))
        self.assertNotIn("fecho", comp)


if __name__ == "__main__": unittest.main()
