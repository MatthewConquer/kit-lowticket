# -*- coding: utf-8 -*-
"""Apagar uma construção: a única ação do painel que destrói trabalho.

Por isso ela pede a palavra digitada, recusa construção rodando e nunca sai da pasta de ofertas.
"""
import io, json, os, tempfile, unittest
os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())
try:
    from unittest import mock
except ImportError:                                            # pragma: no cover
    import mock
from motor import config as _cfg
from painel import dados as D, servidor, telas


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = (_cfg.OFERTAS_DIR, _cfg.FILA_DIR)
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR = tempfile.mkdtemp(), tempfile.mkdtemp()
        os.environ["OFERTAS_DIR"], os.environ["FILA_DIR"] = _cfg.OFERTAS_DIR, _cfg.FILA_DIR

    def tearDown(self):
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR = self._orig

    def oferta(self, tid="constr-x", estado="concluido", oferta="CONSTRUCAO/x", arquivos=3):
        t = {"id": tid, "oferta": oferta, "fluxo": "construir-idioma", "estado": estado, "passo": 3,
             "entrada": {"titulo": u"Oferta X"}}
        with io.open(os.path.join(_cfg.FILA_DIR, tid + ".json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(t, ensure_ascii=False))
        p = os.path.join(_cfg.OFERTAS_DIR, *oferta.split("/"))
        os.makedirs(os.path.join(p, "docs"), exist_ok=True)
        for i in range(arquivos):
            with io.open(os.path.join(p, "docs", "%02d.md" % i), "w", encoding="utf-8") as f:
                f.write(u"x" * 1000)
        return t, p

    def derivado(self, tid, oferta="CONSTRUCAO/x"):
        t = {"id": tid, "oferta": oferta, "fluxo": "produzir-bonus", "estado": "concluido", "passo": 1,
             "entrada": {"titulo": u"Oferta X"}, "origem": "constr-x"}
        with io.open(os.path.join(_cfg.FILA_DIR, tid + ".json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(t, ensure_ascii=False))

    def form(self, **kv):
        d = {"acao": ["apagar_construcao"], "id": ["constr-x"]}
        d.update({k: [v] for k, v in kv.items()})
        return d


class TestApagar(Base):
    def test_apaga_a_pasta_e_os_tickets_que_apontam_para_ela(self):
        _, p = self.oferta()
        self.derivado("compl-x"); self.derivado("bonus-x"); self.derivado("criat-x-01")
        ok, rel = D.apagar_construcao("constr-x")
        self.assertTrue(ok, rel)
        self.assertFalse(os.path.exists(p))
        self.assertEqual(sorted(os.listdir(_cfg.FILA_DIR)), [])
        self.assertIn(u"4 ticket(s)", rel)

    def test_nao_toca_em_ticket_de_outra_oferta(self):
        self.oferta()
        self.derivado("constr-y", oferta="CONSTRUCAO/y")
        _, py = self.oferta(tid="constr-y2", oferta="CONSTRUCAO/y")
        D.apagar_construcao("constr-x")
        self.assertTrue(os.path.exists(py))
        self.assertIn("constr-y.json", os.listdir(_cfg.FILA_DIR))

    def test_recusa_construcao_rodando(self):
        _, p = self.oferta(estado="em_andamento")
        ok, rel = D.apagar_construcao("constr-x")
        self.assertFalse(ok)
        self.assertIn(u"está rodando", rel)
        self.assertTrue(os.path.exists(p))

    def test_recusa_pasta_fora_da_raiz_de_ofertas(self):
        fora = tempfile.mkdtemp()
        with io.open(os.path.join(fora, "importante.txt"), "w", encoding="utf-8") as f: f.write(u"nao apague")
        t = {"id": "constr-z", "oferta": os.path.join("..", "..", os.path.basename(fora)), "estado": "concluido",
             "passo": 0, "entrada": {}}
        with io.open(os.path.join(_cfg.FILA_DIR, "constr-z.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(t, ensure_ascii=False))
        ok, rel = D.apagar_construcao("constr-z")
        self.assertFalse(ok)
        self.assertIn(u"fora de OFERTAS_DIR", rel)
        self.assertTrue(os.path.exists(os.path.join(fora, "importante.txt")))

    def test_ticket_que_nao_existe(self):
        ok, rel = D.apagar_construcao("constr-nao-existe")
        self.assertFalse(ok)

    def test_avisa_quando_havia_traducao_apontando_para_a_pasta(self):
        _, p = self.oferta()
        t = {"id": "trad-fr-x", "oferta": "CONSTRUCAO/x-fr", "estado": "cancelado", "passo": 0,
             "entrada": {"origem_dir": p}}
        with io.open(os.path.join(_cfg.FILA_DIR, "trad-fr-x.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(t, ensure_ascii=False))
        ok, rel = D.apagar_construcao("constr-x")
        self.assertTrue(ok)
        self.assertIn(u"trad-fr-x", rel)
        self.assertIn("trad-fr-x.json", os.listdir(_cfg.FILA_DIR))   # o ticket da tradução não é apagado

    def test_tamanho_da_pasta(self):
        _, p = self.oferta(arquivos=3)
        self.assertGreaterEqual(D.tamanho_pasta(p), 3000)
        self.assertEqual(D.tamanho_pasta(os.path.join(p, "nao-existe")), 0)


class TestAcaoDoPainel(Base):
    def test_sem_a_palavra_nao_apaga(self):
        _, p = self.oferta()
        self.assertIn(u"APAGAR", servidor.acao(self.form()))
        self.assertIn(u"APAGAR", servidor.acao(self.form(palavra="sim")))
        self.assertTrue(os.path.exists(p))

    def test_com_a_palavra_apaga(self):
        _, p = self.oferta()
        f = self.form(palavra=" apagar ")
        self.assertIsNone(servidor.acao(f))
        self.assertFalse(os.path.exists(p))
        self.assertIn(u"apagados", f["_aviso"][0])

    def test_rodando_recusa_mesmo_com_a_palavra(self):
        _, p = self.oferta(estado="em_andamento")
        self.assertIn(u"está rodando", servidor.acao(self.form(palavra="APAGAR")))
        self.assertTrue(os.path.exists(p))


class TestBotao(Base):
    def html(self, estado):
        self.oferta(estado=estado)
        with mock.patch.object(D, "contadores", return_value={}):
            return telas.construcao("constr-x")

    def test_o_botao_pede_a_palavra_digitada(self):
        h = self.html("concluido")
        self.assertIn(u'value="apagar_construcao"', h)
        self.assertIn(u'data-palavra="APAGAR"', h)
        self.assertIn(u'name="palavra"', h)
        self.assertIn(u"Não dá para desfazer", h)

    def test_construcao_rodando_nao_mostra_o_botao(self):
        self.assertNotIn(u'value="apagar_construcao"', self.html("em_andamento"))

    def test_cancelada_mostra_retomar_e_apagar(self):
        h = self.html("cancelado")
        self.assertIn(u'value="retomar"', h)
        self.assertIn(u'value="apagar_construcao"', h)


if __name__ == "__main__":
    unittest.main()
