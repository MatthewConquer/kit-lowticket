# -*- coding: utf-8 -*-
"""A tela de estilos de um LOTE: os quatro estilos valem para todas, o ticket fica por oferta.

Design: docs/superpowers/specs/2026-11-06-modelagens-simultaneas-design.md
Plano:  docs/superpowers/plans/2026-11-06-modelagens-simultaneas.md

A trava mais importante está no primeiro teste: com UM ticket, a tela tem que sair exatamente igual à
de hoje, byte a byte. É o caminho de todo dia, e o lote não pode mudar a cara dele.
"""
import io, json, os, re, sys, tempfile, unittest
from unittest import mock

for k in ("FILA_DIR", "OFERTAS_DIR", "LOGS_DIR"):
    os.environ.setdefault(k, tempfile.mkdtemp())
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from motor import config as _cfg
from painel import dados as D, servidor, tela_estilos

CONC = "2026-10-19-02-atlas"

OFERTAS = {
    "constr-02-atlas": ("pt", "BRL", u"R$ 27,90", u"R$ 37,90", "27,90", "37,90"),
    "constr-02-atlas-p2": ("pt", "BRL", u"R$ 27,90", u"R$ 37,90", "27,90", "37,90"),
    "constr-02-atlas-en": ("en", "USD", u"$9.90", u"$14.90", "9.90", "14.90"),
    "constr-02-atlas-fr": ("fr", "EUR", u"9,90 €", u"14,90 €", "9,90", "14,90"),
}


class Base(unittest.TestCase):
    def setUp(self):
        self._orig = (_cfg.FILA_DIR, _cfg.LOGS_DIR, _cfg.OFERTAS_DIR, D.DADOS)
        _cfg.FILA_DIR = tempfile.mkdtemp(); _cfg.LOGS_DIR = tempfile.mkdtemp()
        _cfg.OFERTAS_DIR = tempfile.mkdtemp(); D.DADOS = tempfile.mkdtemp()
        os.environ["FILA_DIR"], os.environ["LOGS_DIR"] = _cfg.FILA_DIR, _cfg.LOGS_DIR
        os.environ["OFERTAS_DIR"] = _cfg.OFERTAS_DIR
        for tid in OFERTAS: self.gravar_ticket(self.novo_ticket(tid))
        self._aviso = mock.patch.object(servidor.telegram, "avisar"); self._aviso.start()

    def tearDown(self):
        self._aviso.stop()
        _cfg.FILA_DIR, _cfg.LOGS_DIR, _cfg.OFERTAS_DIR, D.DADOS = self._orig

    def novo_ticket(self, tid):
        cod, moeda, pb, pc, nb, nc = OFERTAS[tid]
        en = {"concepcao_id": CONC, "concepcao_dir": os.path.join(_cfg.OFERTAS_DIR, "GARIMPO", "02-atlas"),
              "url_concorrente": "https://exemplo.com/atlas", "titulo": u"Atlas de Poda",
              "modelagem": {"n": 1, "nome": u"Plantonista", "headline": u"+100 Cartilhas"},
              "moeda": moeda, "preco_basico": pb, "preco_completo": pc,
              "preco_basico_num": nb, "preco_completo_num": nc, "modo": "persona"}
        if cod != "pt": en.update(idioma=cod, modo=("latam" if cod == "es" else "idioma"))
        return {"id": tid, "oferta": os.path.join("CONSTRUCAO", tid[len("constr-"):]),
                "fluxo": "construir-oferta", "prioridade": 2, "entrada": en,
                "estado": "aguardando_estilo", "passo": 0}

    def gravar_ticket(self, t):
        with io.open(os.path.join(_cfg.FILA_DIR, t["id"] + ".json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(t, ensure_ascii=False))

    def ticket(self, tid):
        return D.ticket(tid)

    def salvo(self, tid):
        with io.open(os.path.join(_cfg.FILA_DIR, tid + ".json"), encoding="utf-8") as f:
            return json.load(f)

    def moeda_marcada(self, html, tid):
        """A moeda com `selected` no select daquela oferta."""
        m = re.search(u'name="moeda__%s"(.*?)</select>' % re.escape(tid), html, re.S)
        if not m: return None
        s = re.search(u'<option value="([A-Z]+)"[^>]*selected', m.group(1))
        return s.group(1) if s else None


class TestTelaLista(Base):
    def test_um_id_continua_igual(self):
        """A trava das Global Constraints: com um ticket, a tela e a de sempre.

        Comparar tela(dict) com tela([dict]) seria circular (as duas convergem na primeira linha de
        tela()), entao o teste afirma as propriedades que uma regressao quebraria.
        """
        html = tela_estilos.tela(self.ticket("constr-02-atlas-en"))
        self.assertEqual(html, tela_estilos.tela([self.ticket("constr-02-atlas-en")]))
        self.assertIn(u'name="preco_basico"', html)
        self.assertIn(u'name="titulo"', html)
        self.assertNotIn(u'name="preco_basico__', html)
        self.assertNotIn(u'name="titulo__', html)
        self.assertNotIn(u"ofertas de uma vez", html)          # cabeçalho do lote
        self.assertNotIn(u"para TODAS as ofertas do lote", html)
        self.assertIn(u"Começar construção", html)
        self.assertNotIn(u"Começar as", html)
        self.assertIn(u'value="constr-02-atlas-en"', html)     # o id escondido, sem vírgula
        self.assertNotIn(u"constr-02-atlas-en,", html)

    def test_dois_ids_dao_dois_blocos_de_ticket(self):
        html = tela_estilos.tela([self.ticket("constr-02-atlas-en"), self.ticket("constr-02-atlas-fr")])
        self.assertIn(u'name="preco_basico__constr-02-atlas-en"', html)
        self.assertIn(u'name="preco_completo__constr-02-atlas-en"', html)
        self.assertIn(u'name="preco_basico__constr-02-atlas-fr"', html)
        self.assertIn(u'name="moeda__constr-02-atlas-fr"', html)
        self.assertNotIn(u'name="preco_basico"', html)

    def test_cada_oferta_com_a_moeda_do_idioma_dela(self):
        html = tela_estilos.tela([self.ticket("constr-02-atlas-en"), self.ticket("constr-02-atlas-fr")])
        self.assertEqual(self.moeda_marcada(html, "constr-02-atlas-en"), "USD")
        self.assertEqual(self.moeda_marcada(html, "constr-02-atlas-fr"), "EUR")

    def test_um_bloco_de_estilos_so(self):
        html = tela_estilos.tela([self.ticket("constr-02-atlas-en"), self.ticket("constr-02-atlas-fr")])
        self.assertEqual(html.count(u"1. Estilo do entregável"), 1)
        self.assertEqual(html.count(u"2. Mockup principal"), 1)

    def test_o_texto_tambem_e_por_oferta(self):
        html = tela_estilos.tela([self.ticket("constr-02-atlas-en"), self.ticket("constr-02-atlas-fr")])
        self.assertIn(u'name="titulo__constr-02-atlas-en"', html)
        self.assertIn(u'name="instrucoes__constr-02-atlas-fr"', html)

    def test_id_repetido_vira_uma_oferta_so(self):
        """URL malformada (/estilos/a,a) devolve a tela daquela oferta, igualzinha."""
        t = self.ticket("constr-02-atlas-en")
        self.assertEqual(tela_estilos.tela([t, t]), tela_estilos.tela(t))

    def test_o_cabecalho_lista_as_ofertas_do_lote(self):
        html = tela_estilos.tela([self.ticket("constr-02-atlas-en"), self.ticket("constr-02-atlas-fr")])
        self.assertIn(u"constr-02-atlas-en", html)
        self.assertIn(u"constr-02-atlas-fr", html)
        self.assertIn(u"2 construções", html)


class TestMenuRestrito(Base):
    """Fora do portugues o menu e outro: muda qual recomendacao e lida, o estilo do concorrente vai
    para tras do pop-up e o que vem marcado nao e o dele. Lote misto nao tem como ter os dois menus,
    entao usa o mais apertado, que no maximo trava a mais e nunca a menos."""

    def test_lote_misto_usa_o_menu_de_fora_do_portugues(self):
        html = tela_estilos.tela([self.ticket("constr-02-atlas"), self.ticket("constr-02-atlas-en")])
        self.assertIn(u"não copiar nada do concorrente", html)
        self.assertIn(u"constr-02-atlas-en", html)

    def test_lote_todo_em_portugues_segue_o_menu_de_portugues(self):
        html = tela_estilos.tela([self.ticket("constr-02-atlas"), self.ticket("constr-02-atlas-p2")])
        self.assertNotIn(u"não copiar nada do concorrente", html)

    def test_uma_oferta_em_portugues_sozinha_nao_muda(self):
        t = self.ticket("constr-02-atlas")
        self.assertEqual(tela_estilos.tela(t), tela_estilos.tela([t]))
        self.assertNotIn(u"não copiar nada do concorrente", tela_estilos.tela(t))

    def test_uma_oferta_fora_do_portugues_sozinha_nao_muda(self):
        t = self.ticket("constr-02-atlas-en")
        self.assertEqual(tela_estilos.tela(t), tela_estilos.tela([t]))
        self.assertIn(u"não copiar nada do concorrente", tela_estilos.tela(t))


class TestRota(Base):
    def test_resolve_dois(self):
        ts, faltando = servidor.tickets_do_caminho("constr-02-atlas-en,constr-02-atlas-fr")
        self.assertIsNone(faltando)
        self.assertEqual([t["id"] for t in ts], ["constr-02-atlas-en", "constr-02-atlas-fr"])

    def test_um_so_continua(self):
        ts, faltando = servidor.tickets_do_caminho("constr-02-atlas-en")
        self.assertIsNone(faltando)
        self.assertEqual(len(ts), 1)

    def test_nomeia_o_que_falta(self):
        ts, faltando = servidor.tickets_do_caminho("constr-02-atlas-en,constr-nao-existe")
        self.assertEqual(faltando, "constr-nao-existe")

    def test_vazio_e_espaco_nao_viram_ticket(self):
        ts, faltando = servidor.tickets_do_caminho("constr-02-atlas-en,,")
        self.assertIsNone(faltando)
        self.assertEqual(len(ts), 1)


class TestDestino(Base):
    def registro(self, **extra):
        r = {"id": CONC, "entrada": {"url": "https://exemplo.com/atlas"}}
        r.update(extra)
        os.makedirs(os.path.join(D.DADOS, CONC[:10]), exist_ok=True)
        with io.open(os.path.join(D.DADOS, CONC[:10], CONC + ".json"), "w", encoding="utf-8") as f:
            f.write(json.dumps(r, ensure_ascii=False))

    def test_lote_vai_para_a_url_com_virgula(self):
        self.registro(_ultimo_lote=["constr-02-atlas-en", "constr-02-atlas-fr"])
        self.assertEqual(servidor.destino_do_aprovar("aprovar_lote", CONC),
                         "/estilos/constr-02-atlas-en,constr-02-atlas-fr")

    def test_aprovar_sozinho_continua_como_era(self):
        self.registro(_ultimo_ticket="constr-02-atlas-en")
        self.assertEqual(servidor.destino_do_aprovar("aprovar", CONC), "/estilos/constr-02-atlas-en")

    def test_aprovar_sem_registro_cai_no_slug(self):
        self.assertEqual(servidor.destino_do_aprovar("aprovar", CONC), "/estilos/constr-02-atlas")


class TestGravarLote(Base):
    """Um envio solta o lote inteiro. A validacao roda para TODAS antes de gravar qualquer uma:
    lote meio solto e pior que lote recusado."""

    def form(self, ids=u"constr-02-atlas-en,constr-02-atlas-fr", **extra):
        f = {"acao": ["escolher_estilos"], "id": [ids],
             "estilo_entregavel": ["concorrente"], "mockup_principal": ["livro"],
             "mockup_bonus": ["familia"], "mockup_completo": ["caixa"],
             "moeda__constr-02-atlas-en": ["USD"], "preco_basico__constr-02-atlas-en": ["9.90"],
             "preco_completo__constr-02-atlas-en": ["14.90"],
             "moeda__constr-02-atlas-fr": ["EUR"], "preco_basico__constr-02-atlas-fr": ["9,90"],
             "preco_completo__constr-02-atlas-fr": ["14,90"],
             "confirma_estilo_entregavel": ["CONFIRMAR"]}
        f.update(extra)
        return f

    def test_os_mesmos_estilos_nos_dois_e_precos_diferentes(self):
        self.assertIsNone(servidor.acao(self.form()))
        en, fr = self.salvo("constr-02-atlas-en"), self.salvo("constr-02-atlas-fr")
        self.assertEqual(en["entrada"]["estilos"], fr["entrada"]["estilos"])
        self.assertEqual(en["entrada"]["moeda"], "USD")
        self.assertEqual(fr["entrada"]["moeda"], "EUR")
        self.assertEqual(en["entrada"]["preco_completo_num"], "14.90")
        self.assertEqual(fr["entrada"]["preco_completo_num"], "14,90")
        self.assertEqual(en["estado"], "pendente")
        self.assertEqual(fr["estado"], "pendente")
        self.assertEqual(en["passo"], 0)

    def test_as_chaves_planas_tambem_vao_nos_dois(self):
        servidor.acao(self.form())
        for tid in ("constr-02-atlas-en", "constr-02-atlas-fr"):
            en = self.salvo(tid)["entrada"]
            self.assertEqual(en["estilo_entregavel"], "concorrente")
            self.assertEqual(en["mockup_completo"], "caixa")

    def test_preco_invalido_numa_nao_grava_nenhuma(self):
        erro = servidor.acao(self.form(**{"preco_completo__constr-02-atlas-fr": ["1,00"]}))
        self.assertIn("constr-02-atlas-fr", erro)
        self.assertEqual(self.salvo("constr-02-atlas-en")["estado"], "aguardando_estilo")
        self.assertEqual(self.salvo("constr-02-atlas-fr")["estado"], "aguardando_estilo")
        self.assertNotIn("estilos", self.salvo("constr-02-atlas-en")["entrada"])

    def test_sem_confirmar_o_lote_e_recusado(self):
        erro = servidor.acao(self.form(**{"confirma_estilo_entregavel": [""]}))
        self.assertIn(u"CONFIRMAR", erro)
        self.assertEqual(self.salvo("constr-02-atlas-en")["estado"], "aguardando_estilo")

    def test_o_carimbo_so_vai_nas_que_nao_sao_em_portugues(self):
        f = self.form(ids=u"constr-02-atlas,constr-02-atlas-en")
        f["moeda__constr-02-atlas"] = ["BRL"]
        f["preco_basico__constr-02-atlas"] = ["27,90"]
        f["preco_completo__constr-02-atlas"] = ["37,90"]
        self.assertIsNone(servidor.acao(f))
        self.assertNotIn("entregavel_concorrente", self.salvo("constr-02-atlas")["entrada"])
        self.assertIn("entregavel_concorrente", self.salvo("constr-02-atlas-en")["entrada"])

    def test_ticket_que_ja_comecou_nao_volta(self):
        t = self.salvo("constr-02-atlas-en"); t["estado"] = "em_andamento"; t["passo"] = 3
        self.gravar_ticket(t)
        erro = servidor.acao(self.form())
        self.assertIn(u"constr-02-atlas-en", erro)
        self.assertEqual(self.salvo("constr-02-atlas-fr")["estado"], "aguardando_estilo")

    def test_um_aviso_do_telegram_para_o_lote(self):
        self._aviso.stop()
        with mock.patch.object(servidor.telegram, "avisar") as av:
            servidor.acao(self.form())
        self._aviso.start()
        self.assertEqual(av.call_count, 1)

    def test_id_que_nao_existe(self):
        self.assertIn(u"constr-nao-existe",
                      servidor.acao(self.form(ids=u"constr-02-atlas-en,constr-nao-existe")) or u"")


class TestDestinoDepoisDeSoltar(Base):
    """/construcao/<a,b> nao existe: o lote volta para a concepcao, onde as N aparecem aprovadas."""

    def test_lote_volta_para_a_concepcao(self):
        self.assertEqual(servidor.destino_depois_dos_estilos(u"constr-02-atlas-en,constr-02-atlas-fr"),
                         "/concepcao/" + CONC)

    def test_um_ticket_continua_indo_para_a_construcao(self):
        self.assertEqual(servidor.destino_depois_dos_estilos(u"constr-02-atlas-en"),
                         "/construcao/constr-02-atlas-en")


class TestGravarUmaSo(Base):
    """O caminho de todo dia nao muda: campos sem sufixo, um ticket, mesmo resultado."""

    def form(self):
        return {"acao": ["escolher_estilos"], "id": ["constr-02-atlas"],
                "estilo_entregavel": ["exemplo/cartilhas"], "mockup_principal": ["livro"],
                "mockup_bonus": ["familia"], "mockup_completo": ["caixa"],
                "moeda": ["BRL"], "preco_basico": ["27,90"], "preco_completo": ["37,90"]}

    def test_um_ticket_com_campos_sem_sufixo(self):
        self.assertIsNone(servidor.acao(self.form()))
        t = self.salvo("constr-02-atlas")
        self.assertEqual(t["estado"], "pendente")
        self.assertEqual(t["entrada"]["moeda"], "BRL")
        self.assertEqual(t["entrada"]["preco_basico"], u"R$ 27,90")
        self.assertEqual(t["entrada"]["estilos"]["entregavel"], "exemplo/cartilhas")


class TestAchadosDaRevisao(Base):
    """Os achados da revisao de contexto novo do galho, 06/11/2026."""

    def form_lote(self, ids=u"constr-02-atlas-en,constr-02-atlas-fr", **extra):
        f = {"acao": ["escolher_estilos"], "id": [ids],
             "estilo_entregavel": ["concorrente"], "mockup_principal": ["livro"],
             "mockup_bonus": ["familia"], "mockup_completo": ["caixa"],
             "moeda__constr-02-atlas-en": ["USD"], "preco_basico__constr-02-atlas-en": ["9.90"],
             "preco_completo__constr-02-atlas-en": ["14.90"],
             "moeda__constr-02-atlas-fr": ["EUR"], "preco_basico__constr-02-atlas-fr": ["9,90"],
             "preco_completo__constr-02-atlas-fr": ["14,90"]}
        f.update(extra)
        return f

    # ---------- 1 (Critical): a trava do lote nao pode pegar o caminho de um ticket ----------
    def test_um_ticket_que_ja_comecou_ainda_troca_estilos(self):
        """O link "trocar" da pagina da construcao e o unico caminho para mexer no estilo antes de
        "Refazer mockups", que so aparece depois de a pagina existir (passo > 0). A trava nova nao
        pode fechar esse caminho: ela e do lote, onde outro alguem pode ter soltado no meio."""
        t = self.salvo("constr-02-atlas"); t["estado"] = "concluido"; t["passo"] = 8
        self.gravar_ticket(t)
        f = {"acao": ["escolher_estilos"], "id": ["constr-02-atlas"],
             "estilo_entregavel": ["exemplo/cartilhas"], "mockup_principal": ["livro"],
             "mockup_bonus": ["familia2"], "mockup_completo": ["caixa"],
             "moeda": ["BRL"], "preco_basico": ["27,90"], "preco_completo": ["37,90"]}
        self.assertIsNone(servidor.acao(f))
        self.assertEqual(self.salvo("constr-02-atlas")["entrada"]["mockup_bonus"], "familia2")
        self.assertEqual(self.salvo("constr-02-atlas")["estado"], "concluido")

    def test_no_lote_a_trava_continua_valendo(self):
        t = self.salvo("constr-02-atlas-en"); t["estado"] = "em_andamento"; t["passo"] = 3
        self.gravar_ticket(t)
        self.assertIn(u"constr-02-atlas-en", servidor.acao(self.form_lote()) or u"")

    # ---------- 2 (Important): o carimbo de ts[0] nao autoriza as outras ----------
    def test_o_lote_nao_herda_o_confirmar_do_primeiro(self):
        t = self.salvo("constr-02-atlas-en")
        t["entrada"]["entregavel_concorrente"] = {"confirmado": True, "quando": "2026-11-01 10:00", "por": "operador"}
        self.gravar_ticket(t)
        erro = servidor.acao(self.form_lote())
        self.assertIn(u"CONFIRMAR", erro or u"")
        self.assertNotIn("entregavel_concorrente", self.salvo("constr-02-atlas-fr")["entrada"])

    def test_a_tela_do_lote_nao_pre_preenche_o_confirmar(self):
        t = self.salvo("constr-02-atlas-en")
        t["entrada"]["entregavel_concorrente"] = {"confirmado": True, "quando": "2026-11-01 10:00", "por": "operador"}
        self.gravar_ticket(t)
        html = tela_estilos.tela([self.ticket("constr-02-atlas-en"), self.ticket("constr-02-atlas-fr")])
        self.assertIn(u'id="confirma_estilo_entregavel" name="confirma_estilo_entregavel" value=""', html)

    def test_sozinha_ela_continua_pre_preenchendo(self):
        """Uma oferta so, que ja confirmou numa visita anterior, nao e perguntada de novo."""
        t = self.salvo("constr-02-atlas-en")
        t["entrada"]["entregavel_concorrente"] = {"confirmado": True, "quando": "2026-11-01 10:00", "por": "operador"}
        self.gravar_ticket(t)
        html = tela_estilos.tela(self.ticket("constr-02-atlas-en"))
        self.assertIn(u'name="confirma_estilo_entregavel" value="CONFIRMAR"', html)

    # ---------- 3 (Important): o aviso nomeia a oferta certa ----------
    def test_o_aviso_nomeia_a_oferta_que_nao_e_em_portugues(self):
        html = tela_estilos.tela([self.ticket("constr-02-atlas"), self.ticket("constr-02-atlas-en")])
        tag_pt = tela_estilos.I.dados("pt")["tag"]
        tag_en = tela_estilos.I.dados("en")["tag"]
        self.assertNotIn(u"Oferta %s: o padrão" % tag_pt, html)
        self.assertIn(u"Oferta %s: o padrão" % tag_en, html)

    # ---------- 4 (Important): recomendar nao pode perder o lote ----------
    def test_recomendar_mantem_o_lote(self):
        """O botao de recomendar postava so ts[0], e o destino devolvia /estilos/<ts[0]>: o lote morria
        e so voltava se o operador remontasse a URL com virgulas a mao."""
        html = tela_estilos.tela([self.ticket("constr-02-atlas-en"), self.ticket("constr-02-atlas-fr")])
        for acao in (u"recomendar", u"atualizar_acervos"):
            forms = re.findall(u"<form[^>]*>(.*?)</form>", html, re.S)
            dono = [f for f in forms if u'value="%s"' % acao in f]
            self.assertTrue(dono, acao)
            self.assertIn(u'value="constr-02-atlas-en,constr-02-atlas-fr"', dono[0], acao)

    # ---------- 5 (Important): o aviso tem que chegar na tela ----------
    def test_o_destino_leva_o_aviso(self):
        self.assertIn("?aviso=", servidor.destino_depois_dos_estilos(u"a,b", u"3 construções na fila"))
        self.assertIn("ja%20existe", servidor.destino_do_aprovar("aprovar_lote", CONC, u"ja existe"))

    # ---------- 6 (Minor, mas e requisito do Review Focus): id repetido nao grava duas vezes ----------
    def test_id_repetido_nao_grava_duas_vezes(self):
        ts, faltou = servidor.tickets_do_caminho(u"constr-02-atlas-en,constr-02-atlas-en")
        self.assertIsNone(faltou)
        self.assertEqual([x["id"] for x in ts], ["constr-02-atlas-en"])


if __name__ == "__main__":
    unittest.main()
