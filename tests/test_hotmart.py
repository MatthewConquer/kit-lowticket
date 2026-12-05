# -*- coding: utf-8 -*-
"""A conta da Hotmart lida pela API, sem tocar na rede: o http entra por parâmetro.

As respostas de mentira aqui têm o formato exato que a API devolveu em 23/09/2026.
"""
import json, os, tempfile, unittest
os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())
from construcao import hotmart as H

PRODUTOS = {"page_info": {"results_per_page": 25}, "items": [
    {"id": 1111222, "ucode": "bbbb1111-2222-3333-4444-555566667777", "name": u"+90 Fichas de Poda de Fruteiras", "status": "ACTIVE"},
    {"id": 3333444, "ucode": "aaaa1111-2222-3333-4444-555566667777", "name": u"+100 Fichas de Enxertia de Citros", "status": "ACTIVE"},
]}
OFERTAS = {"items": [
    {"code": "cccc3333", "name": u"", "is_main_offer": True, "payment_mode": "PAY_IN_FULL",
     "price": {"value": 9.0, "currency_code": "USD"}, "direct_offer_link_for_creator": "https://pay.hotmart.com?off=cccc3333"},
    {"code": "dddd4444", "name": u"Plan Completo", "is_main_offer": False, "payment_mode": "PAY_IN_FULL",
     "price": {"value": 15.0, "currency_code": "USD"}, "direct_offer_link_for_creator": "https://pay.hotmart.com?off=dddd4444"},
]}


class Http(object):
    """Um _http de mentira, que responde por rota e registra o que foi chamado."""

    def __init__(self, ofertas=None, erro_em=None):
        self.chamadas, self.ofertas, self.erro_em = [], ofertas if ofertas is not None else OFERTAS, erro_em

    def __call__(self, url, dados=None, cabecalhos=None, timeout=30):
        self.chamadas.append(url)
        if self.erro_em and self.erro_em in url: raise H.HotmartErro(u"HTTP 500 de mentira")
        if "oauth/token" in url: return {"access_token": "tok-de-mentira", "expires_in": 172799, "token_type": "bearer"}
        if url.endswith("/products"): return PRODUTOS
        if "/offers" in url: return self.ofertas
        raise AssertionError("rota não prevista: " + url)


class Base(unittest.TestCase):
    def setUp(self):
        H._TOKEN["valor"], H._TOKEN["ate"] = "", 0.0
        self._env = {k: os.environ.get(k) for k in ("HOTMART_CLIENT_ID", "HOTMART_CLIENT_SECRET", "HOTMART_BASIC")}
        os.environ.update({"HOTMART_CLIENT_ID": "cid", "HOTMART_CLIENT_SECRET": "sec", "HOTMART_BASIC": "Basic abc"})

    def tearDown(self):
        for k, v in self._env.items():
            if v is None: os.environ.pop(k, None)
            else: os.environ[k] = v
        H._TOKEN["valor"], H._TOKEN["ate"] = "", 0.0


class TestToken(Base):
    def test_pega_o_token_e_reaproveita(self):
        h = Http()
        self.assertEqual(H.token(h), "tok-de-mentira")
        self.assertEqual(H.token(h), "tok-de-mentira")
        self.assertEqual(len([u for u in h.chamadas if "oauth" in u]), 1)

    def test_token_vencido_e_pedido_de_novo(self):
        h = Http()
        H.token(h, agora=1000.0)
        H.token(h, agora=1000.0 + 172800)
        self.assertEqual(len([u for u in h.chamadas if "oauth" in u]), 2)

    def test_sem_credencial_diz_o_que_falta(self):
        os.environ.pop("HOTMART_BASIC", None)
        try:
            H.credenciais(); self.fail("devia ter levantado")
        except H.HotmartErro as ex:
            self.assertIn("HOTMART_BASIC", str(ex))

    def test_erro_nao_carrega_credencial_na_mensagem(self):
        h = Http(erro_em="oauth")
        try:
            H.token(h); self.fail("devia ter levantado")
        except H.HotmartErro as ex:
            self.assertNotIn("cid", str(ex)); self.assertNotIn("sec", str(ex))


class TestLeitura(Base):
    def test_lista_produtos(self):
        self.assertEqual([p["id"] for p in H.produtos(Http())], [1111222, 3333444])

    def test_ofertas_usam_o_ucode(self):
        h = Http()
        H.ofertas("bbbb1111-2222-3333-4444-555566667777", h)
        self.assertTrue(any("bbbb1111-2222-3333-4444-555566667777/offers" in u for u in h.chamadas))


class TestCasamento(Base):
    def test_acha_o_produto_pelo_nome(self):
        p = H.achar_produto(u"90 Fichas de Poda de Fruteiras", PRODUTOS["items"])
        self.assertEqual(p["id"], 1111222)

    def test_nome_de_outro_nicho_nao_casa(self):
        self.assertIsNone(H.achar_produto(u"Receitas de Bolo Caseiro", PRODUTOS["items"]))

    def test_acento_e_colchete_nao_atrapalham(self):
        p = H.achar_produto(u"+90 Fichas de Poda de Fruteiras [COMPLETO]", PRODUTOS["items"])
        self.assertEqual(p["id"], 1111222)


class TestDescoberta(Base):
    """REGRA DA CASA: os dois planos entregam o mesmo material, então é UM produto com as duas ofertas."""

    def test_as_duas_ofertas_vao_para_o_mesmo_produto(self):
        itens, avisos = H.descoberta(u"+90 Fichas de Poda de Fruteiras", [u"+90 Fichas"], Http())
        self.assertEqual(len(itens), 1)
        self.assertEqual(itens[0]["externalId"], "1111222:cccc3333")
        self.assertEqual(itens[0]["externalIds"], ["1111222:dddd4444"])
        self.assertEqual(itens[0]["priceCents"], 900)   # 9.00 USD da fixture, em centavos
        self.assertEqual(itens[0]["checkoutUrl"], "https://pay.hotmart.com?off=cccc3333")
        self.assertTrue(any(u"mesmo item" in x for x in avisos))

    def test_a_oferta_principal_manda_mesmo_fora_de_ordem(self):
        invertida = {"items": list(reversed(OFERTAS["items"]))}
        itens, _ = H.descoberta(u"+90 Fichas de Poda de Fruteiras", [u"a"], Http(ofertas=invertida))
        self.assertEqual(itens[0]["externalId"], "1111222:cccc3333")
        self.assertEqual(itens[0]["externalIds"], ["1111222:dddd4444"])

    def test_produto_com_uma_oferta_so_nao_ganha_externalIds(self):
        so_uma = {"items": [OFERTAS["items"][0]]}
        itens, avisos = H.descoberta(u"+90 Fichas de Poda de Fruteiras", [u"a"], Http(ofertas=so_uma))
        self.assertNotIn("externalIds", itens[0])
        self.assertEqual(avisos, [])

    def test_produto_que_nao_casa_vira_aviso(self):
        itens, avisos = H.descoberta(u"Curso de Violão", [u"a"], Http())
        self.assertEqual(itens, [])
        self.assertIn(u"nenhum produto da Hotmart", avisos[0])

    def test_produto_sem_oferta_vira_aviso(self):
        itens, avisos = H.descoberta(u"+90 Fichas de Poda de Fruteiras", [u"a"], Http(ofertas={"items": []}))
        self.assertEqual(itens, [])
        self.assertIn(u"não tem oferta", avisos[0])

    def test_bump_que_nao_casa_com_oferta_vira_aviso(self):
        itens, avisos = H.descoberta(u"+90 Fichas de Poda de Fruteiras", [u"a", u"Checklist de Bancada"], Http())
        self.assertEqual(len(itens), 1)                      # o bump não entrou chutado
        self.assertTrue(any(u"não casou com nenhuma oferta" in x for x in avisos))

    def test_sem_produto_montado_na_pasta_avisa(self):
        itens, avisos = H.descoberta(u"+90 Fichas de Poda de Fruteiras", [], Http())
        self.assertEqual(itens, [])
        self.assertIn(u"não tem produto montado", avisos[0])

    def test_json_sai_no_formato_da_skill(self):
        txt, _ = H.json_descoberta(u"+90 Fichas de Poda de Fruteiras", [u"a"], Http())
        d = json.loads(txt)
        self.assertEqual(d["provider"], "hotmart")
        self.assertEqual(len(d["candidates"]), 1)
        for x in d["candidates"]:
            for k in ("name", "externalId", "checkoutUrl"):
                self.assertTrue(x.get(k), k)




class TestProdutoPorId(unittest.TestCase):
    u"""O casamento por nome aproximado erra calado, e o erro custa caro: a oferta de macieira em
    espanhol casou com "36 Diagnósticos de Consolas PlayStation y Xbox", e as versões em inglês e
    francês carregam o nome em espanhol no docs/02-oferta.md, então casariam com o mesmo produto
    errado. Com o id explícito, o nome deixa de decidir."""

    CONTA = {
        "/products": {"items": [
            {"id": 111, "ucode": "u-111", "status": "ACTIVE", "name": u"90 Diagnósticos de Laptop"},
            {"id": 222, "ucode": "u-222", "status": "ACTIVE", "name": u"36 Diagnósticos de Consolas"},
        ]},
        "/products/u-222/offers": {"items": [
            {"code": "cons1", "price": {"value": 5.0, "currency_code": "USD"}, "is_main_offer": True,
             "direct_offer_link_for_creator": "https://pay.hotmart.com/P222?off=cons1"},
        ]},
        "/products/u-111/offers": {"items": [
            {"code": "lap1", "price": {"value": 9.0, "currency_code": "USD"}, "is_main_offer": True,
             "direct_offer_link_for_creator": "https://pay.hotmart.com/P111?off=lap1"},
            {"code": "lap2", "price": {"value": 15.0, "currency_code": "USD"},
             "direct_offer_link_for_creator": "https://pay.hotmart.com/P111?off=lap2"},
        ]},
    }

    def http(self, url, dados=None, cabecalhos=None, timeout=30):
        if url.startswith(H.AUTH): return {"access_token": "t", "expires_in": 3600}
        for rota, resposta in self.CONTA.items():
            if url.endswith(rota): return resposta
        raise AssertionError(u"rota não esperada: %s" % url)

    def setUp(self):
        H._TOKEN["valor"] = ""; H._TOKEN["ate"] = 0.0

    def test_sem_id_o_nome_decide_e_pode_errar(self):
        itens, avisos = H.descoberta(u"Consolas", [u"Qualquer Nome"], http=self.http)
        self.assertTrue(itens[0]["externalId"].startswith("222:"), itens)

    def test_com_id_o_nome_nao_decide_nada(self):
        itens, avisos = H.descoberta(u"Consolas", [u"90 Laptop Diagnostic Sheets"], http=self.http, produto_id=111)
        self.assertEqual(itens[0]["externalId"], "111:lap1")
        self.assertEqual(itens[0]["externalIds"], ["111:lap2"])
        self.assertEqual(itens[0]["name"], u"90 Laptop Diagnostic Sheets")
        self.assertEqual(itens[0]["checkoutUrl"], "https://pay.hotmart.com/P111?off=lap1")

    def test_id_que_nao_existe_na_conta_avisa_em_vez_de_casar_por_nome(self):
        itens, avisos = H.descoberta(u"Consolas", [u"X"], http=self.http, produto_id=999)
        self.assertEqual(itens, [])
        self.assertTrue(any(u"999" in a for a in avisos), avisos)


if __name__ == "__main__":
    unittest.main()
