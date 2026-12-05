# -*- coding: utf-8 -*-
"""Aprovar varias modelagens da mesma concepcao numa visita so.

Design: docs/superpowers/specs/2026-11-06-modelagens-simultaneas-design.md
Plano:  docs/superpowers/plans/2026-11-06-modelagens-simultaneas.md

Hoje cada persona e cada cartao de idioma tem o seu botao Aprovar, e cada clique cria um ticket e
manda para a tela de estilos dele. Levar a mesma oferta para ingles e para LATAM obriga a fazer tudo
duas vezes, voltando para a pagina da concepcao no meio.
"""
import io, json, os, sys, tempfile, unittest
from unittest import mock

for k in ("FILA_DIR", "OFERTAS_DIR", "LOGS_DIR"):
    os.environ.setdefault(k, tempfile.mkdtemp())
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor import config as _cfg
from painel import dados as D, servidor, telas

CONC = "2026-10-19-02-atlas"


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = (_cfg.FILA_DIR, _cfg.LOGS_DIR, _cfg.OFERTAS_DIR, D.DADOS)
        _cfg.FILA_DIR = tempfile.mkdtemp(); _cfg.LOGS_DIR = tempfile.mkdtemp()
        _cfg.OFERTAS_DIR = tempfile.mkdtemp(); D.DADOS = tempfile.mkdtemp()
        os.environ["FILA_DIR"], os.environ["LOGS_DIR"] = _cfg.FILA_DIR, _cfg.LOGS_DIR
        os.environ["OFERTAS_DIR"] = _cfg.OFERTAS_DIR
        self._aviso = mock.patch.object(servidor.telegram, "avisar"); self._aviso.start()
        self.gravar_registro(self.novo_registro())

    def tearDown(self):
        self._aviso.stop()
        _cfg.FILA_DIR, _cfg.LOGS_DIR, _cfg.OFERTAS_DIR, D.DADOS = self._orig
        for d in self._orig[:3]: pass

    # ---------- a concepcao ----------
    def novo_registro(self):
        return {"id": CONC, "pasta": os.path.join(_cfg.OFERTAS_DIR, "GARIMPO", "2026-10-19", "02-atlas"),
                "aprovado_triagem": True, "triagem": {"nicho": u"pomar"},
                "entrada": {"url": "https://exemplo.com/atlas", "titulo": u"Atlas de Poda",
                            "status": "escalando", "score": 9, "dias": 30, "anuncios_txt": u"12 anuncios"},
                "modelagens": [{"n": 1, "rank": u"minha nº 1", "nome": u"Plantonista", "headline": u"+100 Cartilhas"},
                               {"n": 2, "rank": u"nº 2", "nome": u"Residente", "headline": u"+100 Cartilhas"}]}

    def arq_registro(self):
        return os.path.join(D.DADOS, CONC[:10], CONC + ".json")

    def gravar_registro(self, r):
        os.makedirs(os.path.dirname(self.arq_registro()), exist_ok=True)
        with io.open(self.arq_registro(), "w", encoding="utf-8") as f:
            f.write(json.dumps(r, ensure_ascii=False))

    def registro(self):
        """O registro em memoria, como a acao() o entrega para _aprovar_uma."""
        with io.open(self.arq_registro(), encoding="utf-8") as f: return json.load(f)

    def registro_em_disco(self):
        return self.registro()

    # ---------- os tickets ----------
    def caminho(self, tid):
        return os.path.join(_cfg.FILA_DIR, tid + ".json")

    def salvo(self, tid):
        with io.open(self.caminho(tid), encoding="utf-8") as f: return json.load(f)


class TestAprovarUma(Base):
    def test_devolve_o_ticket_criado(self):
        r = self.registro()
        tid, erro = servidor._aprovar_uma(r, CONC, "ingles", "2026-11-06 10:00")
        self.assertIsNone(erro)
        self.assertEqual(tid, "constr-02-atlas-en")
        self.assertEqual(self.salvo(tid)["fluxo"], "construir-idioma")
        self.assertEqual(self.salvo(tid)["entrada"]["moeda"], "USD")
        self.assertEqual(self.salvo(tid)["estado"], "aguardando_estilo")

    def test_devolve_erro_e_nao_cria_quando_ja_aprovada(self):
        r = self.registro()
        servidor._aprovar_uma(r, CONC, "ingles", "2026-11-06 10:00")
        tid, erro = servidor._aprovar_uma(r, CONC, "ingles", "2026-11-06 10:01")
        self.assertIsNone(tid)
        self.assertIn(u"já foi aprovada", erro)

    def test_persona_que_nao_existe(self):
        tid, erro = servidor._aprovar_uma(self.registro(), CONC, "99", "2026-11-06 10:00")
        self.assertIsNone(tid)
        self.assertIn(u"não encontrada", erro)

    def test_nao_grava_o_registro_em_disco(self):
        """Quem grava e o salvar_json que ja existe no fim da cadeia de acoes, uma vez para o lote."""
        r = self.registro()
        servidor._aprovar_uma(r, CONC, "ingles", "2026-11-06 10:00")
        self.assertEqual(r["_ultimo_ticket"], "constr-02-atlas-en")
        self.assertIsNone(self.registro_em_disco().get("_ultimo_ticket"))


class TestAprovarLote(Base):
    def form(self, *ns):
        return {"acao": ["aprovar_lote"], "id": [CONC], "n": list(ns)}

    def test_dois_idiomas_viram_dois_tickets(self):
        f = self.form("ingles", "latam")
        self.assertIsNone(servidor.acao(f))
        self.assertEqual(self.salvo("constr-02-atlas-en")["entrada"]["moeda"], "USD")
        self.assertEqual(self.salvo("constr-02-atlas-latam")["entrada"]["idioma"], "es")
        self.assertEqual(self.registro_em_disco()["_ultimo_lote"],
                         ["constr-02-atlas-en", "constr-02-atlas-latam"])

    def test_duas_personas_a_primeira_sem_sufixo(self):
        self.assertIsNone(servidor.acao(self.form("1", "2")))
        self.assertTrue(os.path.exists(self.caminho("constr-02-atlas")))
        self.assertTrue(os.path.exists(self.caminho("constr-02-atlas-p2")))

    def test_uma_ja_aprovada_no_meio_nao_derruba_as_outras(self):
        servidor.acao(self.form("ingles"))
        f = self.form("ingles", "latam")
        self.assertIsNone(servidor.acao(f))
        self.assertTrue(os.path.exists(self.caminho("constr-02-atlas-latam")))
        self.assertIn(u"já foi aprovada", f["_aviso"][0])

    def test_nenhum_n_marcado(self):
        self.assertIn(u"marque", (servidor.acao(self.form()) or u"").lower())

    def test_nenhuma_entrou_devolve_erro(self):
        servidor.acao(self.form("ingles"))
        self.assertIn(u"já foi aprovada", servidor.acao(self.form("ingles")) or u"")

    def test_um_n_so_da_no_mesmo_que_o_aprovar(self):
        f = self.form("ingles")
        self.assertIsNone(servidor.acao(f))
        self.assertEqual(self.registro_em_disco()["_ultimo_lote"], ["constr-02-atlas-en"])
        self.assertEqual(self.registro_em_disco()["_ultimo_ticket"], "constr-02-atlas-en")

    def test_um_aviso_do_telegram_para_o_lote(self):
        self._aviso.stop()
        with mock.patch.object(servidor.telegram, "avisar") as av:
            servidor.acao(self.form("ingles", "latam"))
        self._aviso.start()
        self.assertEqual(av.call_count, 1)
        self.assertIn(u"2", av.call_args[0][0])


class TestCaixas(Base):
    """A caixa e o alvo do teste, nao o valor solto: um cartao ja aprovado continua citando o `n` dele
    no formulario de cancelar, entao procurar so por value="ingles" passaria pelo motivo errado."""

    def caixa(self, n):
        return u'type="checkbox" name="n" value="%s"' % n

    def test_cartao_aprovavel_tem_caixa(self):
        html = telas.concepcao(CONC)
        self.assertIn(self.caixa("ingles"), html)
        self.assertIn(self.caixa("1"), html)
        self.assertIn(u'value="aprovar_lote"', html)

    def test_cartao_ja_aprovado_nao_tem_caixa(self):
        servidor.acao({"acao": ["aprovar_lote"], "id": [CONC], "n": ["ingles"]})
        html = telas.concepcao(CONC)
        self.assertNotIn(self.caixa("ingles"), html)
        self.assertIn(self.caixa("latam"), html)

    def test_o_botao_de_aprovar_sozinho_continua(self):
        self.assertIn(u'value="aprovar"', telas.concepcao(CONC))

    def test_sem_cartao_aprovavel_nao_tem_barra(self):
        for n in ("1", "2", "ingles", "latam", "frances"):
            servidor.acao({"acao": ["aprovar_lote"], "id": [CONC], "n": [n]})
        self.assertNotIn(u'value="aprovar_lote"', telas.concepcao(CONC))


if __name__ == "__main__":
    unittest.main()
