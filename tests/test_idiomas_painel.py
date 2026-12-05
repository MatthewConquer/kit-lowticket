# -*- coding: utf-8 -*-
"""Idiomas no painel: os três cartões de "Outras formas de modelar", o cartão "Levar para outro idioma"
e as duas ações que nascem deles (aprovar em outro idioma, levar uma oferta pronta para outro idioma)."""
import io, json, os, tempfile, unittest
os.environ["FILA_DIR"] = tempfile.mkdtemp(); os.environ["OFERTAS_DIR"] = tempfile.mkdtemp(); os.environ["LOGS_DIR"] = tempfile.mkdtemp()
try:
    from unittest import mock
except ImportError:                                            # pragma: no cover
    import mock
from motor import config as _cfg
from construcao import idiomas as I
from painel import dados as D, servidor, telas


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = (_cfg.OFERTAS_DIR, _cfg.FILA_DIR, _cfg.LOGS_DIR, D.DADOS)
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR, _cfg.LOGS_DIR = tempfile.mkdtemp(), tempfile.mkdtemp(), tempfile.mkdtemp()
        os.environ["OFERTAS_DIR"], os.environ["FILA_DIR"] = _cfg.OFERTAS_DIR, _cfg.FILA_DIR
        D.DADOS = tempfile.mkdtemp()
        self._aviso = mock.patch.object(servidor.telegram, "avisar"); self._aviso.start()

    def tearDown(self):
        self._aviso.stop()
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR, _cfg.LOGS_DIR, D.DADOS = self._orig

    def gravar_ticket(self, t):
        with io.open(os.path.join(_cfg.FILA_DIR, t["id"] + ".json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(t, ensure_ascii=False))
        return t

    def salvo(self, tid):
        with io.open(os.path.join(_cfg.FILA_DIR, tid + ".json"), encoding="utf-8") as f: return json.load(f)


# ---------- concepção: os três cartões e a ação aprovar ----------
CONC = "2026-09-22-abc"


class TestConcepcao(Base):
    def registro(self, **kv):
        pasta = os.path.join(_cfg.OFERTAS_DIR, "GARIMPO", "abc"); os.makedirs(pasta, exist_ok=True)
        r = {"id": CONC, "pasta": pasta, "aprovado_triagem": True, "nota": 8.5,
             "entrada": {"url": "https://exemplo.com/oferta", "titulo": u"Oferta X", "status": "escalando", "score": 9, "dias": 30},
             "triagem": {"nicho": u"pets", "subnicho": u"gatos", "motivo": u"boa"}, "modelagens": [{"n": 1, "nome": u"Persona A", "headline": u"Uma headline"}]}
        r.update(kv)
        d = os.path.join(D.DADOS, CONC[:10]); os.makedirs(d, exist_ok=True)
        with io.open(os.path.join(d, CONC + ".json"), "w", encoding="utf-8") as f: f.write(json.dumps(r, ensure_ascii=False))
        return r

    def html(self):
        from painel import pastas as P
        with mock.patch.object(D, "contadores", return_value={}), mock.patch.object(P, "pastas", return_value=[]), \
             mock.patch.object(P, "pasta_de", return_value=None):
            return telas.concepcao(CONC)

    def form(self, n):
        return {"acao": ["aprovar"], "id": [CONC], "n": [n]}

    def test_a_tela_mostra_os_tres_cartoes_de_idioma(self):
        self.registro(); h = self.html()
        self.assertIn(u"Outras formas de modelar", h)
        self.assertNotIn(u"Outra forma de modelar", h)
        for cod in ("es", "fr", "en"):
            d = I.dados(cod)
            self.assertIn(d["rotulo"], h, cod)
            self.assertIn(d["pais"], h, cod)
            self.assertIn(u"no mercado %s" % d["mercado"], h, cod)
        self.assertNotIn(I.dados("pt")["rotulo"], h)           # o concorrente do garimpo já é brasileiro

    def test_aprovar_em_frances_grava_idioma_pasta_moeda_e_fluxo(self):
        self.registro()
        self.assertIsNone(servidor.acao(self.form("frances")))
        t = self.salvo("constr-abc-fr")
        self.assertEqual(t["oferta"], os.path.join("CONSTRUCAO", "abc-fr"))
        self.assertEqual(t["fluxo"], "construir-idioma")
        self.assertEqual(t["entrada"]["idioma"], "fr")
        self.assertEqual(t["entrada"]["modo"], "idioma")
        self.assertEqual(t["entrada"]["moeda"], "EUR")
        self.assertEqual(t["entrada"]["preco_basico_num"], u"9,90")
        self.assertEqual(t["entrada"]["preco_basico"], u"9,90 €")
        self.assertEqual(t["estado"], "aguardando_estilo")

    def test_aprovar_em_ingles_usa_o_sufixo_en(self):
        self.registro()
        self.assertIsNone(servidor.acao(self.form("ingles")))
        t = self.salvo("constr-abc-en")
        self.assertEqual((t["entrada"]["idioma"], t["entrada"]["moeda"]), ("en", "USD"))
        self.assertEqual(t["entrada"]["modo"], "idioma")

    def test_espanhol_continua_gravando_modo_latam_e_pasta_latam(self):
        self.registro()
        self.assertIsNone(servidor.acao(self.form("latam")))
        t = self.salvo("constr-abc-latam")
        self.assertEqual(t["entrada"]["modo"], "latam")        # telas antigas dependem disso
        self.assertEqual(t["entrada"]["idioma"], "es")
        self.assertEqual(I.de_entrada(t["entrada"]), "es")

    def test_o_mesmo_idioma_duas_vezes_e_recusado(self):
        self.registro()
        self.assertIsNone(servidor.acao(self.form("frances")))
        self.assertIn(u"já foi aprovada", servidor.acao(self.form("frances")))

    def test_dois_idiomas_diferentes_convivem(self):
        self.registro()
        self.assertIsNone(servidor.acao(self.form("frances")))
        self.assertIsNone(servidor.acao(self.form("ingles")))
        self.assertTrue(os.path.exists(os.path.join(_cfg.FILA_DIR, "constr-abc-fr.json")))
        self.assertTrue(os.path.exists(os.path.join(_cfg.FILA_DIR, "constr-abc-en.json")))

    def test_idioma_aprovado_vira_link_para_a_construcao(self):
        self.registro()
        servidor.acao(self.form("frances"))
        h = self.html()
        self.assertIn(u'href="/construcao/constr-abc-fr"', h)
        self.assertIn(u'name="acao" value="aprovar"', h)       # inglês e espanhol continuam com botão

    def test_descartar_um_cartao_de_idioma_nao_quebra(self):
        self.registro()
        self.assertIsNone(servidor.acao({"acao": ["descartar_ideia"], "id": [CONC], "n": ["ingles"]}))
        h = self.html()
        self.assertIn(u"descartada", h)
        self.assertIn(I.dados("fr")["rotulo"], h)              # os outros dois continuam de pé

    def test_persona_comum_continua_sem_idioma(self):
        self.registro()
        self.assertIsNone(servidor.acao(self.form("1")))
        t = self.salvo("constr-abc")
        self.assertNotIn("idioma", t["entrada"])
        self.assertEqual(t["entrada"]["modo"], "persona")
        self.assertNotEqual(t["fluxo"], "construir-idioma")


# ---------- construção: o cartão e a ação levar_idioma ----------
class TestConstrucao(Base):
    def ticket(self, idioma="es", estado="concluido", tid="constr-x"):
        en = {"titulo": u"Oferta X", "modo": "latam" if idioma == "es" else "persona", "estilos": {"entregavel": "cofre/limpo"},
              "estilo_entregavel": "cofre/limpo"}
        if idioma not in ("pt", "es"): en["idioma"] = idioma
        t = self.gravar_ticket({"id": tid, "oferta": "CONSTRUCAO/" + tid[7:], "fluxo": "construir-idioma", "estado": estado, "passo": 3, "entrada": en})
        os.makedirs(os.path.join(_cfg.OFERTAS_DIR, t["oferta"]), exist_ok=True)
        return t

    def html(self, tid="constr-x"):
        with mock.patch.object(D, "contadores", return_value={}):
            return telas.construcao(tid)

    def form(self, idioma, tid="constr-x"):
        return {"acao": ["levar_idioma"], "id": [tid], "idioma": [idioma]}

    def test_a_tela_mostra_os_outros_tres_idiomas_e_nao_o_dela(self):
        self.ticket(); h = self.html()
        self.assertIn(u"<b>Levar para</b>", h)          # virou grupo de ações em 07/11/2026
        for cod in ("pt", "fr", "en"):
            self.assertIn(I.dados(cod)["rotulo"], h, cod)
        self.assertNotIn(I.dados("es")["rotulo"], h)
        self.assertIn(u'name="idioma" value="fr"', h)
        self.assertNotIn(u'name="idioma" value="es"', h)

    def test_pausar_aparece_rodando_e_retomar_aparece_pausada(self):
        self.ticket(estado="em_andamento"); h = self.html()
        self.assertIn(u'value="pausar"', h)
        self.assertNotIn(u'value="retomar"', h)
        self.ticket(estado="pausado"); h = self.html()
        self.assertIn(u'value="retomar"', h)
        self.assertNotIn(u'value="pausar"', h)
        self.assertIn(u"pausada", h)
        self.ticket(estado="concluido"); h = self.html()
        self.assertNotIn(u'value="pausar"', h)

    def test_o_cartao_fica_na_coluna_principal_e_nao_dentro_de_uma_aba(self):
        """Ele nasceu junto da Captacao, que vive na aba Imagens: ninguem achava."""
        self.ticket(); h = self.html()
        self.assertLess(h.index(u"<b>Levar para</b>"), h.index(u'data-tab="progresso"'))

    def test_oferta_em_portugues_oferece_latam_frances_e_ingles(self):
        self.ticket(idioma="pt"); h = self.html()
        for cod in ("es", "fr", "en"):
            self.assertIn(I.dados(cod)["rotulo"], h, cod)
        self.assertNotIn(I.dados("pt")["rotulo"], h)

    def test_construcao_que_nao_esta_pronta_sai_com_os_botoes_desabilitados(self):
        self.ticket(estado="em_andamento"); h = self.html()
        self.assertIn(u"depois que a página desta oferta ficar pronta", h)
        self.assertIn(I.dados("fr")["rotulo"], h)              # o idioma aparece, mas apagado
        self.assertNotIn(u'name="idioma" value="fr"', h)
        self.assertNotIn(u'value="levar_idioma"', h)

    def test_idioma_ja_criado_vira_link(self):
        self.ticket()
        self.assertIsNone(servidor.acao(self.form("fr")))
        h = self.html()
        self.assertIn(u'href="/construcao/trad-fr-x"', h)
        self.assertIn(u'name="idioma" value="en"', h)          # os que faltam continuam com botão

    def test_a_acao_cria_o_ticket_da_traducao(self):
        self.ticket()
        self.assertIsNone(servidor.acao(self.form("fr")))
        t = self.salvo("trad-fr-x")
        self.assertEqual(t["oferta"], os.path.join("CONSTRUCAO", "x-fr"))
        self.assertEqual(t["fluxo"], "levar-idioma")
        self.assertEqual(t["estado"], "pendente")              # tradução não passa pela tela de estilos
        self.assertEqual(t["origem"], "constr-x")
        en = t["entrada"]
        self.assertEqual((en["idioma"], en["modo"], en["origem_idioma"], en["origem_id"]), ("fr", "traducao", "es", "constr-x"))
        self.assertEqual(en["origem_dir"], D.pasta_oferta({"oferta": "CONSTRUCAO/x"}))
        self.assertEqual((en["moeda"], en["preco_basico"], en["preco_completo"]), ("EUR", u"9,90 €", u"14,90 €"))
        self.assertEqual(en["titulo"], u"Oferta X (FRANCÊS)")
        self.assertEqual(en["estilos"], {"entregavel": "cofre/limpo"})   # os estilos da origem viajam

    def test_origem_com_o_espanhol_gravado_na_entrada_nao_contamina_a_traducao(self):
        # construções de antes da correção têm lang, simbolo, skill... do espanhol gravados na entrada pelo motor;
        # herdados, o {lang} do passo pagina virava es e o passo esperava pagina/pt-es.json para sempre
        t = self.ticket(); t["entrada"].update(I.variaveis("es"), codigo="es", idioma="es"); self.gravar_ticket(t)
        self.assertIsNone(servidor.acao(self.form("fr")))
        tr = self.salvo("trad-fr-x")
        self.assertEqual(sorted(k for k in tr["entrada"] if k in I.dados("fr")), ["moeda", "preco_basico", "preco_completo"])
        import agente
        c = agente.contexto(tr)
        pagina = next(p for p in agente.carregar_fluxo("levar-idioma")["passos"] if p["nome"] == "pagina")
        self.assertIn(u"pagina/pt-fr.json", [agente.preencher(s, c) for s in pagina["saida_esperada"]])
        en = c["entrada"]
        self.assertEqual((en["lang"], en["locale"], en["idioma_nome"], en["simbolo"], en["moeda"], en["preco_basico"], en["skill_pagina"]),
                         ("fr", "fr-FR", u"francês", u"€", "EUR", u"9,90 €", "levar-oferta-frances"))

    def test_chamar_duas_vezes_devolve_ja_existe(self):
        self.ticket()
        self.assertIsNone(servidor.acao(self.form("fr")))
        self.assertEqual(servidor.acao(self.form("fr")), u"já existe: trad-fr-x")

    def test_recusa_o_idioma_da_propria_oferta(self):
        self.ticket()
        self.assertIn(u"já está em", servidor.acao(self.form("es")))
        self.assertFalse(os.path.exists(os.path.join(_cfg.FILA_DIR, "trad-latam-x.json")))

    def test_recusa_idioma_desconhecido(self):
        self.ticket()
        self.assertEqual(servidor.acao(self.form("xx")), u"idioma desconhecido")

    def test_recusa_enquanto_a_pagina_nao_esta_pronta(self):
        self.ticket(estado="em_andamento")
        self.assertIn(u"ainda não está pronta", servidor.acao(self.form("fr")))
        self.assertFalse(os.path.exists(os.path.join(_cfg.FILA_DIR, "trad-fr-x.json")))

    def test_ticket_inexistente(self):
        self.assertIn(u"não encontrado", servidor.acao(self.form("fr", tid="constr-nao-existe")))


class TestListaDoDia(Base):
    """A oferta traduzida entra na lista de Construcoes como as outras, e nao escondida dentro da origem."""

    def monta(self):
        for tid, origem in (("constr-x", None), ("trad-fr-x", "constr-x"), ("compl-fr-x", "trad-fr-x")):
            t = {"id": tid, "oferta": "CONSTRUCAO/" + tid.split("-", 1)[1], "fluxo": "levar-idioma" if tid.startswith("trad") else "construir-idioma",
                 "estado": "concluido", "passo": 3, "entrada": {"titulo": u"Oferta X", "idioma": "fr" if "fr" in tid else "es"}}
            if origem: t["origem"] = origem
            self.gravar_ticket(t)
            os.makedirs(os.path.join(_cfg.OFERTAS_DIR, t["oferta"]), exist_ok=True)

    def test_a_traduzida_aparece_na_lista_e_nao_como_fase_da_origem(self):
        self.monta()
        with mock.patch.object(D, "contadores", return_value={}):
            h = telas.construcoes()
        self.assertIn(u"/construcao/trad-fr-x", h)
        self.assertIn(u"/construcao/constr-x", h)

    def test_o_derivado_da_traduzida_nao_colide_com_o_da_origem(self):
        self.assertEqual(D.id_derivado("compl-", "constr-x"), "compl-x")
        self.assertEqual(D.id_derivado("compl-", "trad-fr-x"), "compl-fr-x")
        self.assertEqual(D.id_derivado("bonus-", "trad-en-oferta-latam"), "bonus-en-oferta-latam")

    def test_o_derivado_da_traduzida_e_fase_dela(self):
        self.monta()
        d = D.derivados({"id": "trad-fr-x"})
        self.assertTrue(d["compl"])
        self.assertEqual(d["compl"]["id"], "compl-fr-x")
        self.assertIsNone(D.derivados({"id": "constr-x"})["compl"])


class TestVersoes(Base):
    def test_versoes_liga_a_origem_e_as_traducoes(self):
        t = self.gravar_ticket({"id": "constr-x", "oferta": "CONSTRUCAO/x", "fluxo": "construir-oferta", "estado": "concluido",
                                "entrada": {"titulo": u"Oferta X"}})
        self.gravar_ticket({"id": "trad-fr-x", "oferta": "CONSTRUCAO/x-fr", "fluxo": "levar-idioma", "estado": "pendente",
                            "origem": "constr-x", "entrada": {"titulo": u"Oferta X (FRANCÊS)", "idioma": "fr"}})
        v = D.versoes(t)
        self.assertEqual(sorted(v), sorted(I.CODIGOS))
        self.assertEqual(v["pt"]["id"], "constr-x")
        self.assertEqual(v["fr"]["id"], "trad-fr-x")
        self.assertIsNone(v["es"]); self.assertIsNone(v["en"])

    def test_a_traducao_enxerga_as_irmas_pela_origem(self):
        self.gravar_ticket({"id": "constr-x", "oferta": "CONSTRUCAO/x", "fluxo": "construir-oferta", "estado": "concluido",
                            "entrada": {"titulo": u"Oferta X"}})
        t = self.gravar_ticket({"id": "trad-fr-x", "oferta": "CONSTRUCAO/x-fr", "fluxo": "levar-idioma", "estado": "pendente",
                                "origem": "constr-x", "entrada": {"titulo": u"Oferta X (FRANCÊS)", "idioma": "fr"}})
        v = D.versoes(t)
        self.assertEqual(v["pt"]["id"], "constr-x")
        self.assertEqual(v["fr"]["id"], "trad-fr-x")

    def test_slug_base(self):
        self.assertEqual(D.slug_base("constr-x"), "x")
        self.assertEqual(D.slug_base("constr-abc-latam"), "abc-latam")
        self.assertEqual(D.slug_base("trad-fr-abc-latam"), "abc-latam")


if __name__ == "__main__":
    unittest.main()
