# -*- coding: utf-8 -*-
u"""A busca que o operador escreveu fica guardada, e manda em todo mundo.

Os três campos (formato, nicho, persona) escolhem a copy do banco que serve de modelo. Até aqui eles
eram DEDUZIDOS a cada abertura da aba: o que o operador digitasse valia para aquele clique e sumia no
recarregar, e a copy seguinte nascia da dedução de novo.

Agora o que ele escreveu é gravado em `Criativos/_copy/busca.json` quando a copy vai para a fila, e a
`sugerir()` lê esse arquivo ANTES de deduzir qualquer coisa. Resposta de quem conhece a oferta vence
dedução de headline e vence sugestão da triagem do concorrente.

Isso importa por causa da nota da busca, que é |termos que casaram| / |termos pedidos|: medido em
16/11/2026 na oferta das Cartilhas de Poda de Fruteiras, com o nicho vazio a busca empatava seis ofertas em
0,50 e a copy saía modelada em anúncio de hortaliça em vaso; com "pomar de quintal"
a oferta de pomar do banco vai a 1,17 e lidera sozinha.
"""
import io, json, os, shutil, sys, tempfile, unittest

for k in ("FILA_DIR", "OFERTAS_DIR", "LOGS_DIR"):
    os.environ.setdefault(k, tempfile.mkdtemp())
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from construcao import copy_criativo as CC


class Base(unittest.TestCase):
    def setUp(self):
        self.od = tempfile.mkdtemp()
        with io.open(os.path.join(self.od, "persona.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps({"headline": u"+100 Cartilhas de Poda de Fruteiras em Pomar Pequeno",
                                "quem_compra": u"eletricista de manutenção predial"}, ensure_ascii=False))

    def tearDown(self):
        shutil.rmtree(self.od, ignore_errors=True)

    def guardar(self, **campos):
        d = os.path.join(self.od, "Criativos", "_copy")
        if not os.path.isdir(d):
            os.makedirs(d)
        with io.open(os.path.join(d, "busca.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(campos, ensure_ascii=False))


class Guardada(Base):
    def test_o_que_o_operador_escreveu_vence_a_deducao(self):
        self.guardar(nicho=u"pomar de quintal", persona=u"podador de plantão")
        s = CC.sugerir(self.od)
        self.assertEqual(s[u"nicho"], u"pomar de quintal")
        self.assertEqual(s[u"persona"], u"podador de plantão")

    def test_o_de_onde_diz_que_foi_voce(self):
        self.guardar(nicho=u"pomar de quintal")
        s = CC.sugerir(self.od)
        self.assertIn(u"você", s[u"de_onde"][u"nicho"].lower())

    def test_campo_guardado_sai_de_faltam(self):
        self.guardar(nicho=u"pomar de quintal")
        self.assertNotIn(u"nicho", CC.sugerir(self.od)[u"faltam"])

    def test_campo_guardado_nao_ganha_sugestao_da_triagem(self):
        d = os.path.join(self.od, "00-origem")
        os.makedirs(d)
        with io.open(os.path.join(d, "triagem.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps({"nicho": u"Agro: manejo de horta"}, ensure_ascii=False))
        self.guardar(nicho=u"pomar de quintal")
        s = CC.sugerir(self.od)
        self.assertNotIn(u"nicho", s[u"sugestoes"])

    def test_campo_vazio_no_arquivo_nao_atropela_a_deducao(self):
        u"""Guardar '' é não ter resposta, não é responder 'vazio'."""
        self.guardar(nicho=u"", persona=u"")
        s = CC.sugerir(self.od)
        self.assertEqual(s[u"persona"], u"eletricista de manutenção predial")

    def test_arquivo_quebrado_nao_derruba_a_aba(self):
        d = os.path.join(self.od, "Criativos", "_copy")
        os.makedirs(d)
        with io.open(os.path.join(d, "busca.json"), "w", encoding="utf-8") as f:
            f.write(u"{isto nao e json")
        s = CC.sugerir(self.od)
        self.assertEqual(s[u"formato"], u"Cartilhas de Poda de Fruteiras em Pomar Pequeno")

    def test_sem_arquivo_tudo_continua_como_era(self):
        s = CC.sugerir(self.od)
        self.assertEqual(s[u"persona"], u"eletricista de manutenção predial")
        self.assertIn(u"nicho", s[u"faltam"])


class Gravar(Base):
    def test_guardar_busca_cria_o_arquivo(self):
        p = CC.guardar_busca(self.od, u"Formato", u"pomar", u"podador")
        self.assertTrue(os.path.exists(p))
        s = CC.sugerir(self.od)
        self.assertEqual(s[u"nicho"], u"pomar")

    def test_guardar_de_novo_substitui(self):
        CC.guardar_busca(self.od, u"a", u"b", u"c")
        CC.guardar_busca(self.od, u"a", u"outro nicho", u"c")
        self.assertEqual(CC.sugerir(self.od)[u"nicho"], u"outro nicho")

    def test_guardar_tudo_vazio_nao_cria_arquivo(self):
        u"""Três campos vazios não são uma resposta: gravar isso apagaria a resposta anterior."""
        CC.guardar_busca(self.od, u"x", u"nicho bom", u"y")
        CC.guardar_busca(self.od, u"", u"", u"")
        self.assertEqual(CC.sugerir(self.od)[u"nicho"], u"nicho bom")


if __name__ == "__main__":
    unittest.main()
