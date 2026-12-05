# -*- coding: utf-8 -*-
"""Moeda e idioma fora da tradução: o idioma da narração dos criativos (o inglês em USD não é espanhol) e o
ticket de uma oferta em EUR salvo pelo painel (não vira BRL)."""
import io, json, os, re, tempfile, unittest
os.environ["FILA_DIR"] = tempfile.mkdtemp(); os.environ["OFERTAS_DIR"] = tempfile.mkdtemp(); os.environ["LOGS_DIR"] = tempfile.mkdtemp()
try:
    from unittest import mock
except ImportError:                                            # pragma: no cover
    import mock
from motor import config as _cfg
from construcao import idiomas as I, criativos as C
from painel import dados as D, servidor, tela_estilos as TE, tela_pagina as TP

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def ler(p):
    with io.open(p, encoding="utf-8") as f: return f.read()


def _ticket(idioma=None, **kv):
    en = dict(kv)
    if idioma: en["idioma"] = idioma
    return {"id": "constr-x", "oferta": "CONSTRUCAO/x", "entrada": en}


# ---------- (a) idioma da narração dos criativos ----------
class TestIdiomaDoCriativo(unittest.TestCase):
    def test_ingles_em_usd_e_ingles_nao_espanhol(self):
        t = _ticket("en", modo="traducao", moeda="USD", preco_basico=u"$ 9.90")
        self.assertEqual(C.idioma_da(t, u"Stop guessing. Get the 120 visual cards now and fix it today."), "en")

    def test_frances_e_frances(self):
        t = _ticket("fr", modo="traducao", moeda="EUR")
        self.assertEqual(C.idioma_da(t, u"Arrêtez de deviner. Téléchargez les fiches maintenant."), "fr")

    def test_espanhol_e_portugues_com_o_campo(self):
        self.assertEqual(C.idioma_da(_ticket("es", modo="latam", moeda="USD"), u"qualquer coisa"), "es")
        self.assertEqual(C.idioma_da(_ticket("pt", modo="traducao", moeda="BRL"), u"¿Qué pasa? ¡Mira esto!"), "pt")

    def test_tickets_antigos_sem_o_campo_seguem_como_antes(self):
        self.assertEqual(C.idioma_da(_ticket(modo="latam"), u"você tem isso agora"), "es")
        self.assertEqual(C.idioma_da(_ticket(modo="persona", moeda="USD"), u"você tem isso agora"), "es")
        self.assertEqual(C.idioma_da(_ticket(modo="persona", moeda="BRL"), u"¿Ya lo viste?"), "es")
        self.assertEqual(C.idioma_da(_ticket(modo="persona", moeda="BRL"), u"você tem isso agora e não sabe"), "pt")
        self.assertEqual(C.idioma_da(None, u""), "pt")

    def test_mais_de_no_idioma_da_copy(self):
        self.assertEqual(C.normalizar_copy(u"+80 guias"), u"mais de 80 guias")               # o de sempre
        self.assertEqual(C.normalizar_copy(u"+80 guides", "en"), u"more than 80 guides")
        self.assertEqual(C.normalizar_copy(u"+80 fiches", "fr"), u"plus de 80 fiches")
        self.assertEqual(C.normalizar_copy(u"+80 guías", "es"), u"más de 80 guías")
        self.assertEqual(C.normalizar_copy(u"+80 guias", "xx"), u"mais de 80 guias")


class TestCriarCriativo(unittest.TestCase):
    def setUp(self):
        self._orig = (_cfg.FILA_DIR, _cfg.OFERTAS_DIR)
        _cfg.FILA_DIR, _cfg.OFERTAS_DIR = tempfile.mkdtemp(), tempfile.mkdtemp()
        self.od = os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", "x-en"); os.makedirs(C.takes_dir(self.od))
        with open(os.path.join(C.takes_dir(self.od), "take-1.mp4"), "wb") as f: f.write(b"0")

    def tearDown(self):
        _cfg.FILA_DIR, _cfg.OFERTAS_DIR = self._orig

    def criar(self, t, copy):
        tid, erro = C.criar(self.od, t, u"Teste", copy)
        self.assertIsNone(erro)
        pasta = C.listar(self.od)[-1]["pasta"]
        return (json.loads(ler(os.path.join(C.raiz(self.od), pasta, "meta.json"))), ler(os.path.join(C.raiz(self.od), pasta, "copy.txt")),
                json.loads(ler(os.path.join(_cfg.FILA_DIR, tid + ".json"))))

    def test_oferta_em_ingles_narra_em_ingles(self):
        t = {"id": "trad-en-x", "oferta": "CONSTRUCAO/x-en",
             "entrada": {"idioma": "en", "modo": "traducao", "moeda": "USD", "preco_basico": u"$ 9.90", "titulo": u"X (INGLÊS)"}}
        meta, copy, tk = self.criar(t, u"HOOK\nStill guessing what's broken? Get +120 visual cards and fix it today. Download now.")
        self.assertEqual(meta["idioma"], "en")
        self.assertEqual(copy.strip(), u"Still guessing what's broken? Get more than 120 visual cards and fix it today. Download now.")
        self.assertEqual(tk["entrada"]["idioma"], "en")

    def test_oferta_brasileira_fica_igual(self):
        t = {"id": "constr-x", "oferta": "CONSTRUCAO/x", "entrada": {"modo": "persona", "moeda": "BRL", "titulo": u"X"}}
        meta, copy, _ = self.criar(t, u"Você ainda estuda sem guia? São +80 guias visuais com tudo. Baixe agora e não perca.")
        self.assertEqual(meta["idioma"], "pt")
        self.assertEqual(copy.strip(), u"Você ainda estuda sem guia? São mais de 80 guias visuais com tudo. Baixe agora e não perca.")

    def test_criativo_do_frances_e_do_ingles_nao_dividem_o_ticket(self):
        # com o id[7:] de antes, trad-fr-x e trad-en-x davam os dois criat--x-01 e o segundo apagava o primeiro
        ids = []
        for cod, oferta in (("fr", "x-fr"), ("en", "x-en"), (None, "x")):
            od = os.path.join(_cfg.OFERTAS_DIR, "CONSTRUCAO", oferta); os.makedirs(C.takes_dir(od), exist_ok=True)
            with open(os.path.join(C.takes_dir(od), "take-1.mp4"), "wb") as f: f.write(b"0")
            t = {"id": ("trad-%s-x" % cod) if cod else "constr-x", "oferta": "CONSTRUCAO/" + oferta, "entrada": {"idioma": cod or "pt"}}
            tid, erro = C.criar(od, t, u"Teste", u"Get more than 120 visual cards and fix it today. Download now.")
            self.assertIsNone(erro); ids.append(tid)
        self.assertEqual(ids, ["criat-fr-x-01", "criat-en-x-01", "criat-x-01"])   # a construção de origem segue como era
        self.assertEqual(len(set(os.listdir(_cfg.FILA_DIR))), 3)

    def test_o_idioma_do_meta_chega_ao_whisper_e_ao_qa(self):
        from construcao import criativo_passo as CP
        cd = os.path.join(C.raiz(self.od), "01-teste"); os.makedirs(cd)
        C._salvar(os.path.join(cd, "meta.json"), {"idioma": "en", "velocidade": 1.0})
        chamadas = []
        with mock.patch.object(CP, "sh", side_effect=lambda *a, **k: chamadas.append(a) or 0):
            self.assertEqual(CP.p_limpar(self.od, cd), 0)
            self.assertEqual(CP.p_validar(self.od, cd), 0)
        langs = [c[c.index(f) + 1] for c in chamadas for f in ("--language", "--idioma") if f in c]
        self.assertTrue(langs)
        self.assertEqual(set(langs), {"en"})

    def test_prompt_da_timeline_nao_amarra_o_idioma_ao_espanhol(self):
        fl = json.loads(ler(os.path.join(RAIZ, "fluxos", "produzir-criativos.json")))
        p = next(x for x in fl["passos"] if x["nome"] == "timeline")["prompt"]
        self.assertIn(u"{criativo}/meta.json", p)
        self.assertNotIn(u"se for espanhol", p)


# ---------- (b) moeda no painel ----------
class TestPreco(unittest.TestCase):
    def test_brl_e_usd_continuam_iguais(self):
        for valor, moeda, esperado in ((u"27,90", "BRL", (u"27,90", u"R$ 27,90")), (u"27", "BRL", (u"27,00", u"R$ 27,00")),
                                       (u"R$ 27.9", "BRL", (u"27,90", u"R$ 27,90")), (u"9.90", "USD", (u"9.90", u"US$ 9.90")),
                                       (u"US$ 9,9", "USD", (u"9.90", u"US$ 9.90")), (u"abc", "BRL", ("", "")), (u"9.90", "XXX", (u"9,90", u"R$ 9,90"))):
            self.assertEqual(D.preco(valor, moeda), esperado, (valor, moeda))
        self.assertEqual(D.preco(u"27,90", "BRL", "pt"), (u"27,90", u"R$ 27,90"))
        self.assertEqual(D.preco(u"9.90", "USD", "es"), (u"9.90", u"US$ 9.90"))
        self.assertEqual(D.preco(u"9.90", "USD", "pt"), (u"9.90", u"US$ 9.90"))          # moeda que não é a do idioma
        self.assertEqual(D.preco(u"27,90", "BRL", "fr"), (u"27,90", u"R$ 27,90"))

    def test_eur_escreve_como_o_frances(self):
        self.assertEqual(D.preco(u"9,90", "EUR"), (u"9,90", u"9,90 €"))
        self.assertEqual(D.preco(u"9.9 €", "EUR", "fr"), (u"9,90", u"9,90 €"))
        self.assertEqual(D.preco(u"$ 9.90", "USD", "en"), (u"9.90", u"$ 9.90"))

    def test_bate_com_o_que_o_levar_idioma_grava(self):
        for cod in I.CODIGOS:
            d = I.dados(cod)
            for k in ("preco_basico", "preco_completo"):
                self.assertEqual(D.preco(d[k], d["moeda"], cod), (d[k], D.preco_idioma(d, d[k])), cod)

    def test_opcoes_marcam_a_moeda_do_ticket(self):
        h = D.opcoes_moeda("EUR")
        self.assertIn(u'<option value="EUR" selected>', h)
        self.assertEqual(h.count(u"selected"), 1)
        for m in ("BRL", "USD", "EUR"): self.assertIn(u'value="%s"' % m, h)


class BasePainel(unittest.TestCase):
    def setUp(self):
        self._orig = (_cfg.OFERTAS_DIR, _cfg.FILA_DIR, _cfg.LOGS_DIR)
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR, _cfg.LOGS_DIR = tempfile.mkdtemp(), tempfile.mkdtemp(), tempfile.mkdtemp()
        os.environ["OFERTAS_DIR"], os.environ["FILA_DIR"] = _cfg.OFERTAS_DIR, _cfg.FILA_DIR
        self._aviso = mock.patch.object(servidor.telegram, "avisar"); self._aviso.start()

    def tearDown(self):
        self._aviso.stop()
        _cfg.OFERTAS_DIR, _cfg.FILA_DIR, _cfg.LOGS_DIR = self._orig

    def gravar(self, tid, cod, estado="pendente"):
        d = I.dados(cod)
        en = {"titulo": u"Oferta X", "idioma": cod, "modo": "traducao", "url_concorrente": "https://exemplo.com/o",
              "moeda": d["moeda"], "preco_basico": D.preco_idioma(d, d["preco_basico"]), "preco_completo": D.preco_idioma(d, d["preco_completo"]),
              "preco_basico_num": d["preco_basico"], "preco_completo_num": d["preco_completo"], "modelagem": {"nome": u"P", "headline": u"H"}}
        t = {"id": tid, "oferta": "CONSTRUCAO/x-" + d["sufixo"], "estado": estado, "passo": 0, "entrada": en}
        with io.open(os.path.join(_cfg.FILA_DIR, tid + ".json"), "w", encoding="utf-8") as f: f.write(json.dumps(t, ensure_ascii=False))
        return t

    def salvo(self, tid): return json.loads(ler(os.path.join(_cfg.FILA_DIR, tid + ".json")))

    def tela_estilos(self, t):
        vazio = {"principal": [], "bonus": [], "completo": []}
        with mock.patch.object(TE.E, "estilos_vault", return_value=[]), mock.patch.object(TE.E, "arsenal", return_value=vazio), \
             mock.patch.object(TE.D, "contadores", return_value={}):
            return TE.tela(t)

    def campos(self, h):
        """O que o navegador mandaria: a moeda marcada (ou a primeira, se nenhuma) e os dois preços."""
        sel = re.search(r'<select name="moeda"[^>]*>(.*?)</select>', h, re.S).group(1)
        marcada = re.search(r'<option value="(\w+)" selected>', sel) or re.search(r'<option value="(\w+)"', sel)
        val = lambda n: re.search(r'name="%s" value="([^"]*)"' % n, h).group(1)
        return {"moeda": [marcada.group(1)], "preco_basico": [val("preco_basico")], "preco_completo": [val("preco_completo")]}


class TestTicketNoPainel(BasePainel):
    def test_salvar_o_ticket_frances_pela_tela_de_editar_mantem_eur(self):
        t = self.gravar("trad-fr-x", "fr")
        with mock.patch.object(D, "contadores", return_value={}): h = TP.editar_ticket(t)
        self.assertIn(u'<option value="EUR" selected>', h)
        f = dict(self.campos(h), acao=["salvar_ticket"], id=["trad-fr-x"], titulo=[u"Oferta X"], headline=[u"H"], persona=[u"P"], instrucoes=[u""])
        self.assertIsNone(servidor.acao(f))
        en = self.salvo("trad-fr-x")["entrada"]
        self.assertEqual((en["moeda"], en["preco_basico"], en["preco_completo"], en["preco_basico_num"]), ("EUR", u"9,90 €", u"14,90 €", u"9,90"))

    def test_estilos_de_uma_oferta_francesa_nao_viram_brl(self):
        t = self.gravar("constr-x-fr", "fr", estado="aguardando_estilo")
        h = self.tela_estilos(t)
        self.assertIn(u'<option value="EUR" selected>', h)
        f = dict(self.campos(h), acao=["escolher_estilos"], id=["constr-x-fr"], estilo_entregavel=["cofre/limpo"],
                 mockup_principal=["fam/pilha"], mockup_bonus=["prancheta"], mockup_completo=["06-bonus/leque"])
        self.assertIsNone(servidor.acao(f))
        en = self.salvo("constr-x-fr")["entrada"]
        self.assertEqual((en["moeda"], en["preco_basico"], en["preco_completo"]), ("EUR", u"9,90 €", u"14,90 €"))

    def test_ingles_continua_como_o_levar_idioma_gravou(self):
        t = self.gravar("trad-en-x", "en")
        with mock.patch.object(D, "contadores", return_value={}): h = TP.editar_ticket(t)
        self.assertIn(u'<option value="USD" selected>', h)
        self.assertIsNone(servidor.acao(dict(self.campos(h), acao=["salvar_ticket"], id=["trad-en-x"])))
        en = self.salvo("trad-en-x")["entrada"]
        self.assertEqual((en["moeda"], en["preco_basico"], en["preco_completo"]), ("USD", u"$ 9.90", u"$ 14.90"))

    def test_moeda_desconhecida_fica_a_do_ticket(self):
        self.gravar("trad-fr-x", "fr")
        self.assertIsNone(servidor.acao({"acao": ["salvar_ticket"], "id": ["trad-fr-x"], "moeda": ["GBP"], "preco_basico": ["12,90"], "preco_completo": ["19,90"]}))
        en = self.salvo("trad-fr-x")["entrada"]
        self.assertEqual((en["moeda"], en["preco_basico"]), ("EUR", u"12,90 €"))

    def test_brasileira_e_latam_seguem_iguais(self):
        for cod, moeda, basico in (("pt", "BRL", u"R$ 27,90"), ("es", "USD", u"US$ 9.90")):
            t = self.gravar("constr-" + cod, cod, estado="aguardando_estilo")
            h = self.tela_estilos(t)
            self.assertIn(u'<option value="%s" selected>' % moeda, h)
            f = dict(self.campos(h), acao=["escolher_estilos"], id=["constr-" + cod], estilo_entregavel=["cofre/limpo"],
                     mockup_principal=["fam/pilha"], mockup_bonus=["prancheta"], mockup_completo=["06-bonus/leque"])
            self.assertIsNone(servidor.acao(f), cod)
            en = self.salvo("constr-" + cod)["entrada"]
            self.assertEqual((en["moeda"], en["preco_basico"]), (moeda, basico), cod)

    def test_ticket_sem_moeda_mostra_a_do_idioma(self):
        t = self.gravar("constr-x-fr", "fr", estado="aguardando_estilo")
        for k in ("moeda", "preco_basico_num", "preco_completo_num"): del t["entrada"][k]
        h = self.tela_estilos(t)
        self.assertIn(u'<option value="EUR" selected>', h)
        self.assertEqual(self.campos(h)["preco_basico"], [u"9,90"])


if __name__ == "__main__":
    unittest.main()
