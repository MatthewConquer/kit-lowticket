# -*- coding: utf-8 -*-
"""Entregável do concorrente no modo LATAM: liberado, mas só com a confirmação escrita do operador."""
import io, json, os, tempfile, unittest
os.environ["FILA_DIR"] = tempfile.mkdtemp(); os.environ["OFERTAS_DIR"] = tempfile.mkdtemp(); os.environ["LOGS_DIR"] = tempfile.mkdtemp()
try:
    from unittest import mock
except ImportError:                                            # pragma: no cover
    import mock
from motor import config as _cfg
from painel import servidor, tela_estilos as TE

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRECOS = {"moeda": "USD", "preco_basico": "9.90", "preco_completo": "14.90"}


class TestEscolhaDeEstilos(unittest.TestCase):
    def setUp(self):
        self._orig = (_cfg.OFERTAS_DIR, _cfg.FILA_DIR)
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR = tempfile.mkdtemp(), tempfile.mkdtemp()
        os.environ["OFERTAS_DIR"], os.environ["FILA_DIR"] = _cfg.OFERTAS_DIR, _cfg.FILA_DIR

    def tearDown(self):
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR = self._orig

    def ticket(self, modo="latam", idioma=None):
        en = {"titulo": u"Oferta X", "modo": modo, "url_concorrente": "https://exemplo.com/oferta"}
        if idioma: en["idioma"] = idioma
        t = {"id": "constr-x", "oferta": "CONSTRUCAO/x", "estado": "aguardando_estilo", "passo": 0, "entrada": en}
        with io.open(os.path.join(_cfg.FILA_DIR, "constr-x.json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(t, ensure_ascii=False))
        return t

    def form(self, **kv):
        d = {"acao": ["escolher_estilos"], "id": ["constr-x"], "mockup_principal": ["fam/pilha"],
             "mockup_bonus": ["prancheta"], "mockup_completo": ["06-bonus/leque"]}
        d.update(PRECOS)
        return dict({k: ([v] if not isinstance(v, list) else v) for k, v in d.items()}, **{k: [v] for k, v in kv.items()})

    def salvo(self):
        with io.open(os.path.join(_cfg.FILA_DIR, "constr-x.json"), encoding="utf-8") as f: return json.load(f)

    def test_latam_sem_confirmacao_recusa(self):
        self.ticket()
        erro = servidor.acao(self.form(estilo_entregavel="concorrente"))
        self.assertIn(u"CONFIRMAR", erro)
        self.assertEqual(self.salvo()["estado"], "aguardando_estilo")          # nada foi para a fila

    def test_latam_com_palavra_errada_recusa(self):
        self.ticket()
        self.assertIn(u"CONFIRMAR", servidor.acao(self.form(estilo_entregavel="concorrente", confirma_estilo_entregavel="sim")))

    def test_latam_com_confirmacao_aceita_e_registra(self):
        self.ticket()
        self.assertIsNone(servidor.acao(self.form(estilo_entregavel="concorrente", confirma_estilo_entregavel=" confirmar ")))
        t = self.salvo(); en = t["entrada"]
        self.assertEqual(en["estilo_entregavel"], "concorrente")
        self.assertTrue(en["entregavel_concorrente"]["confirmado"])
        self.assertTrue(en["entregavel_concorrente"]["quando"])
        self.assertEqual(t["estado"], "pendente")

    def test_latam_mockup_sem_confirmacao_recusa(self):
        self.ticket()
        erro = servidor.acao(self.form(estilo_entregavel="cofre/limpo", mockup_principal="concorrente"))
        self.assertIn(u"CONFIRMAR", erro); self.assertIn(u"mockup principal", erro)
        self.assertNotIn("estilos", self.salvo()["entrada"])

    def test_latam_mockup_com_confirmacao_aceita_e_registra(self):
        self.ticket()
        self.assertIsNone(servidor.acao(self.form(estilo_entregavel="cofre/limpo", mockup_principal="concorrente",
                                                  confirma_mockup_principal=" confirmar ")))
        en = self.salvo()["entrada"]
        self.assertEqual(en["mockup_principal"], "concorrente")
        self.assertEqual(en["mockups_concorrente"]["quais"], ["mockup_principal"])
        self.assertTrue(en["mockups_concorrente"]["quando"])

    def test_latam_cada_mockup_pede_a_sua_confirmacao(self):
        """Confirmar o principal nao libera o completo: sao decisoes separadas."""
        self.ticket()
        erro = servidor.acao(self.form(estilo_entregavel="cofre/limpo", mockup_principal="concorrente",
                                       mockup_completo="concorrente", confirma_mockup_principal="CONFIRMAR"))
        self.assertIn(u"CONFIRMAR", erro); self.assertIn(u"arranjo do completo", erro)
        self.assertNotIn("estilos", self.salvo()["entrada"])

    def test_latam_os_tres_mockups_confirmados_ficam_registrados(self):
        self.ticket()
        self.assertIsNone(servidor.acao(self.form(
            estilo_entregavel="cofre/limpo", mockup_principal="concorrente", mockup_bonus="concorrente",
            mockup_completo="concorrente", confirma_mockup_principal="CONFIRMAR",
            confirma_mockup_bonus="CONFIRMAR", confirma_mockup_completo="CONFIRMAR")))
        en = self.salvo()["entrada"]
        self.assertEqual(en["mockups_concorrente"]["quais"],
                         ["mockup_principal", "mockup_bonus", "mockup_completo"])

    def test_voltar_para_o_arsenal_apaga_o_registro_dos_mockups(self):
        self.ticket()
        servidor.acao(self.form(estilo_entregavel="cofre/limpo", mockup_principal="concorrente",
                                confirma_mockup_principal="CONFIRMAR"))
        self.assertIsNone(servidor.acao(self.form(estilo_entregavel="cofre/limpo")))
        self.assertNotIn("mockups_concorrente", self.salvo()["entrada"])

    def test_voltar_para_estilo_do_cofre_apaga_o_registro(self):
        self.ticket()
        servidor.acao(self.form(estilo_entregavel="concorrente", confirma_estilo_entregavel="CONFIRMAR"))
        self.assertIsNone(servidor.acao(self.form(estilo_entregavel="cofre/limpo")))
        self.assertNotIn("entregavel_concorrente", self.salvo()["entrada"])

    def test_frances_tem_a_mesma_trava_do_espanhol(self):
        """A regra e da oferta em outro idioma, nao do espanhol: frances e ingles entram junto."""
        self.ticket(modo="idioma", idioma="fr")
        f = self.form(estilo_entregavel="concorrente"); f["moeda"] = ["EUR"]; f["preco_basico"] = ["9,90"]; f["preco_completo"] = ["14,90"]
        self.assertIn(u"CONFIRMAR", servidor.acao(f))
        f2 = dict(f); f2["mockup_principal"] = ["concorrente"]; f2["confirma_estilo_entregavel"] = ["CONFIRMAR"]
        erro = servidor.acao(f2)
        self.assertIn(u"CONFIRMAR", erro); self.assertIn(u"FRAN", erro)
        f3 = dict(f); f3["confirma_estilo_entregavel"] = ["CONFIRMAR"]
        self.assertIsNone(servidor.acao(f3))
        self.assertTrue(self.salvo()["entrada"]["entregavel_concorrente"]["confirmado"])

    def test_tela_de_uma_oferta_francesa_oferece_os_mockups_do_concorrente_com_confirmacao(self):
        import tempfile as _tf
        od = os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", "y"); os.makedirs(os.path.join(od, "00-origem", "imagens"))
        t = {"id": "constr-y", "oferta": "CONSTRUCAO/y", "estado": "aguardando_estilo", "passo": 0,
             "entrada": {"titulo": u"Oferta Y", "modo": "idioma", "idioma": "fr", "url_concorrente": "https://ex.com/o", "concepcao_dir": od}}
        vazio = {"principal": [], "bonus": [], "completo": []}
        with mock.patch.object(TE.E, "estilos_vault", return_value=[]), mock.patch.object(TE.E, "arsenal", return_value=vazio),              mock.patch.object(TE.D, "contadores", return_value={}):
            h = TE.tela(t)
        self.assertIn(u"FRAN", h)
        self.assertIn(u'name="estilo_entregavel" value="concorrente"', h)
        for campo in ("mockup_principal", "mockup_bonus", "mockup_completo"):
            self.assertIn(u'name="%s" value="concorrente"' % campo, h)          # a opcao existe
            self.assertIn(u'id="confirma_%s"' % campo, h)                       # e o campo que o JS preenche
        # a opcao do concorrente em oferta de outro idioma nunca vem marcada, e abre o pop-up
        depois = h.split(u'name="mockup_principal" value="concorrente"')[1]
        self.assertNotIn(u"checked", depois[:60])
        self.assertIn(u"data-confirmar", depois[:120])
        self.assertIn(u"pede confirma", depois[:900])                           # o selo vermelho do cartao

    def test_pt_segue_sem_pedir_confirmacao(self):
        self.ticket(modo="persona")
        f = self.form(estilo_entregavel="concorrente"); f["moeda"] = ["BRL"]; f["preco_basico"] = ["27,90"]; f["preco_completo"] = ["37,90"]
        self.assertIsNone(servidor.acao(f))
        self.assertNotIn("entregavel_concorrente", self.salvo()["entrada"])


class TestTelaDeEstilos(unittest.TestCase):
    def setUp(self):
        self._orig = _cfg.OFERTAS_DIR
        _cfg.OFERTAS_DIR = tempfile.mkdtemp(); os.environ["OFERTAS_DIR"] = _cfg.OFERTAS_DIR

    def tearDown(self):
        _cfg.OFERTAS_DIR = self._orig

    def html(self, modo="latam", entrada=None):
        od = os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", "x"); os.makedirs(os.path.join(od, "00-origem", "imagens"))
        en = {"titulo": u"Oferta X", "modo": modo, "url_concorrente": "https://exemplo.com/oferta", "concepcao_dir": od}
        en.update(entrada or {})
        t = {"id": "constr-x", "oferta": "CONSTRUCAO/x", "estado": "aguardando_estilo", "passo": 0, "entrada": en}
        vazio = {"principal": [], "bonus": [], "completo": []}
        with mock.patch.object(TE.E, "estilos_vault", return_value=[]), mock.patch.object(TE.E, "arsenal", return_value=vazio), \
             mock.patch.object(TE.D, "contadores", return_value={}):
            return TE.tela(t)

    def test_latam_mostra_a_opcao_com_pop_up_no_entregavel_e_nos_mockups(self):
        h = self.html()
        self.assertIn(u"data-confirmar=", h)
        self.assertIn(u"CONFIRMAR", h)
        for campo in ("estilo_entregavel", "mockup_principal", "mockup_bonus", "mockup_completo"):
            self.assertIn(u'name="%s" value="concorrente"' % campo, h)

    def test_latam_nao_marca_o_concorrente_por_padrao(self):
        h = self.html()
        for campo in ("estilo_entregavel", "mockup_principal", "mockup_bonus", "mockup_completo"):
            i = h.index(u'name="%s" value="concorrente"' % campo)
            self.assertNotIn(u"checked", h[i:i + 80])
            self.assertIn(u'name="confirma_%s" value=""' % campo, h)

    def test_pt_segue_com_o_concorrente_marcado_e_sem_pop_up_nos_mockups(self):
        """Em portugues nada muda: o concorrente continua sendo o padrao recomendado dos mockups."""
        h = self.html(modo="persona")
        i = h.index(u'name="mockup_principal" value="concorrente"')
        self.assertIn(u"checked", h[i:i + 80])
        self.assertNotIn(u"data-confirmar", h[i:i + 200])

    def test_confirmacao_ja_dada_viaja_no_campo_escondido(self):
        h = self.html(entrada={"entregavel_concorrente": {"confirmado": True, "quando": "2026-09-22 10:00", "por": "operador"}})
        self.assertIn(u'name="confirma_estilo_entregavel" value="CONFIRMAR"', h)

    def test_pt_segue_com_a_opcao_recomendada(self):
        h = self.html(modo="persona")
        self.assertIn(u'name="mockup_principal" value="concorrente"', h)
        self.assertNotIn(u"data-confirmar=", h)


class TestEstiloDoCofreQueVeioDoConcorrente(unittest.TestCase):
    """Estilo do cofre destilado do concorrente DESTA oferta: aparece, mas pede a mesma confirmacao."""

    def setUp(self):
        from painel import estilos as E
        self.E = E
        self._vault = _cfg.VAULT_DIR
        _cfg.VAULT_DIR = tempfile.mkdtemp()
        for nome, origem in (("veio-dele", "mapapomar.exemplo.com/poda"), ("limpo", "outrosite.exemplo.com/x")):
            d = os.path.join(_cfg.VAULT_DIR, "estilos", "exemplo", nome); os.makedirs(d)
            with io.open(os.path.join(d, "ESTILO.md"), "w", encoding="utf-8") as f:
                f.write(u"# ESTILO" + os.linesep + os.linesep + u"Origem das referências: `%s`" % origem + os.linesep)

    def tearDown(self):
        _cfg.VAULT_DIR = self._vault

    def ticket(self):
        return {"id": "constr-x", "entrada": {"url_concorrente": "https://mapapomar.exemplo.com/poda"}}

    def test_reconhece_o_estilo_que_veio_daquele_concorrente(self):
        chave = self.E.chave_do_concorrente(self.ticket())
        self.assertTrue(self.E.estilo_do_concorrente("exemplo/veio-dele", chave))
        self.assertFalse(self.E.estilo_do_concorrente("exemplo/limpo", chave))

    def test_sem_url_do_concorrente_nada_e_do_concorrente(self):
        self.assertEqual(self.E.chave_do_concorrente({"entrada": {}}), "")
        self.assertFalse(self.E.estilo_do_concorrente("exemplo/veio-dele", ""))

    def test_a_opcao_copiar_do_concorrente_nao_confunde(self):
        chave = self.E.chave_do_concorrente(self.ticket())
        self.assertFalse(self.E.estilo_do_concorrente("concorrente", chave))
        self.assertFalse(self.E.estilo_do_concorrente("", chave))

    def test_estilo_que_nao_existe_no_cofre_nao_quebra(self):
        chave = self.E.chave_do_concorrente(self.ticket())
        self.assertFalse(self.E.estilo_do_concorrente("exemplo/nao-existe", chave))


class TestFluxoLatam(unittest.TestCase):
    def setUp(self):
        with io.open(os.path.join(RAIZ, "fluxos", "construir-idioma.json"), encoding="utf-8") as f:
            self.d = json.load(f)
        self.passos = {p["nome"]: p for p in self.d["passos"]}

    def test_ingestao_do_estilo_so_roda_quando_o_operador_escolheu_o_concorrente(self):
        for nome in ("baixar-imagens-concorrente", "ingerir-estilo"):
            self.assertEqual(self.passos[nome]["condicao"], {"entrada": "estilo_entregavel", "em": ["concorrente"]}, nome)

    def test_ingestao_vem_antes_de_usar_o_estilo_e_do_entregavel(self):
        ordem = [p["nome"] for p in self.d["passos"]]
        self.assertLess(ordem.index("baixar-imagens-concorrente"), ordem.index("ingerir-estilo"))
        self.assertLess(ordem.index("ingerir-estilo"), ordem.index("usar-estilo-escolhido"))
        self.assertLess(ordem.index("usar-estilo-escolhido"), ordem.index("entregavel-amostras"))

    def test_prompt_do_entregavel_nao_proibe_mais_o_estilo_do_concorrente(self):
        p = self.passos["entregavel-amostras"]["prompt"]
        self.assertNotIn(u"nunca o do concorrente", p)
        self.assertIn(u"docs/07-estilo.md", p)
        self.assertIn(u"nunca as imagens do concorrente direto", p)


if __name__ == "__main__":
    unittest.main()
