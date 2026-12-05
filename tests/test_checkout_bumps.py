# -*- coding: utf-8 -*-
"""checkout_bumps: os order bumps do concorrente como fato, lidos por código dos checkouts salvos.

Por que existe: o painel dizia "8 bump(s) mapeados do checkout do concorrente" em oferta cujo concorrente nunca
teve o checkout visitado, e a contagem, quando havia checkout, ficava por conta do LLM lendo HTML cru. As
fixtures em tests/dados/checkout/ são payloads sintéticos, inventados no formato de cada gateway (RSC do Next na
Cakto, __NUXT_DATA__ na Hotmart e na Wiapy, __PV_DATA__ no construtor de página): oferta, bump, preço, id e domínio
são ficção, e só a ESTRUTURA é a de um checkout de verdade, porque é ela que o código lê. wiapy-01/02 e
cakto-01/02 fazem o papel do básico e do completo do mesmo produto, e hotmart-01 o de um checkout único. O campo
do e-mail do vendedor traz vendedor@exemplo.com, justamente para provar que ele não passa para o _bumps.json.
Nenhum teste abre socket.
"""
import io, json, os, re, shutil, tempfile, unittest, urllib.error
try:
    from unittest import mock
except ImportError:                                            # pragma: no cover
    import mock
os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())
from construcao import checkout_bumps as CB
from construcao import checkout_concorrente as CC
from motor import config

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DADOS = os.path.join(RAIZ, "tests", "dados", "checkout")


def fixture(nome):
    with io.open(os.path.join(DADOS, nome), encoding="utf-8") as f: return f.read()


# ---------- montar variações no mesmo formato das fixtures ----------
_RX_NUXT = re.compile(r"(<script[^>]*id=\"__NUXT_DATA__\"[^>]*>)(.*?)(</script>)", re.S)
_RX_PUSH = re.compile(r"(self\.__next_f\.push\()(\[1,.*?\])(\)</script>)", re.S)


def devalue(raiz):
    """O inverso do hidratar: um array plano em que objetos e listas guardam índices (o formato do Nuxt)."""
    arr, prim = [], {}
    def add(v):
        if isinstance(v, (dict, list)):
            i = len(arr); arr.append(None)
            arr[i] = dict((k, add(x)) for k, x in v.items()) if isinstance(v, dict) else [add(x) for x in v]
            return i
        k = (type(v).__name__, v)
        if k not in prim: prim[k] = len(arr); arr.append(v)
        return prim[k]
    add(raiz)
    return arr


def nuxt_mexido(nome, mexer):
    """A fixture Nuxt com o JSON hidratado alterado por `mexer` e codificado de volta."""
    h = fixture(nome)
    m = _RX_NUXT.search(h)
    d = CB.hidratar(json.loads(m.group(2)))
    mexer(d)
    return h[:m.start(2)] + json.dumps(devalue(d), ensure_ascii=False) + h[m.end(2):]


def cakto_mexido(nome, mexer):
    """A fixture da Cakto com o initialData alterado por `mexer` (o payload RSC é JSON dentro de string)."""
    h = fixture(nome)
    m = _RX_PUSH.search(h)
    a = json.loads(m.group(2))
    rid, _, corpo = a[1].rstrip(u"\n").partition(u":")
    v = json.loads(corpo)
    mexer(v[3]["initialData"])
    a[1] = rid + u":" + json.dumps(v, ensure_ascii=False) + u"\n"
    return h[:m.start(2)] + json.dumps(a, ensure_ascii=False) + h[m.end(2):]


def oferta(arquivos, lista=None):
    """Uma pasta de oferta com 00-origem/checkout/ montada: {"01-pay.x.html": html}, e o _lista.txt."""
    d = tempfile.mkdtemp()
    pasta = os.path.join(d, "00-origem", "checkout")
    os.makedirs(pasta)
    linhas = []
    for i, (nome, html) in enumerate(sorted(arquivos.items()), 1):
        with io.open(os.path.join(pasta, nome), "w", encoding="utf-8") as f: f.write(html)
        linhas.append(u"%02d\thttps://%s/x%d\t%s\t%d bytes" % (i, nome[3:-5], i, nome, len(html)))
    with io.open(os.path.join(pasta, "_lista.txt"), "w", encoding="utf-8") as f:
        f.write(u"\n".join(linhas + list(lista or [])) + u"\n")
    return d


class Base(unittest.TestCase):
    def tearDown(self):
        for d in getattr(self, "_pastas", []): shutil.rmtree(d, True)

    def oferta(self, arquivos, lista=None):
        d = oferta(arquivos, lista)
        self._pastas = getattr(self, "_pastas", []) + [d]
        return d


# ---------- uma plataforma por vez ----------
class TestWiapy(Base):
    def test_le_os_quatro_bumps_com_preco_ancora_e_capa(self):
        r = CB.extrair(fixture("wiapy-01.html"), "01-pay.wiapy.com.html")
        self.assertEqual((r["extrator"], r["lido"], r["confianca"]), ("wiapy", True, "extrator"))
        self.assertEqual([b["nome"] for b in r["bumps"]], [u"40 Riscos de Bordado Prontos", u"Acesso para Sempre e Atualizações",
                                                           u"Caderno de Pontos Ilustrado", u"Entrega pelo WhatsApp"])
        b = r["bumps"][0]
        self.assertEqual((b["preco"], b["preco_de"], b["moeda"], b["chave"]), (15.0, 36.0, "BRL", u"wiapy:aaaaaaaaaaaaaaaaaaaa0002"))
        self.assertTrue(b["capa"].startswith(u"https://"))
        self.assertEqual(r["principal"], {"nome": u"80 Fichas Visuais de Bordado", "preco": 24.0, "moeda": "BRL"})

    def test_o_combo_leve_todos_vai_para_fora_e_nunca_vira_bump(self):
        r = CB.extrair(fixture("wiapy-01.html"), "01-pay.wiapy.com.html")
        self.assertEqual(r["fora"], [{"tipo": "combo", "nome": u"Leve todos com 40% de desconto", "desconto": 40.0}])
        self.assertNotIn(u"Leve todos", u" ".join(b["nome"] for b in r["bumps"]))

    def test_sem_status_por_bump_o_listado_conta_como_ativo(self):
        r = CB.extrair(fixture("wiapy-01.html"), "01-pay.wiapy.com.html")
        self.assertTrue(all(b["ativo"] and b["status"] == u"listado" for b in r["bumps"]))


class TestHotmart(Base):
    def test_so_order_bump_item_conta_e_o_array_repetido_na_store_nao_dobra(self):
        """O mesmo products[] aparece em data.* e em pinia.load: são 3 bumps, não 6."""
        r = CB.extrair(fixture("hotmart-01.html"), "01-pay.hotmart.com.html")
        self.assertEqual(r["extrator"], "hotmart")
        self.assertEqual([b["chave"] for b in r["bumps"]], [u"hotmart:1110002", u"hotmart:1110003", u"hotmart:1110004"])
        self.assertEqual([b["preco"] for b in r["bumps"]], [12.0, 7.0, 9.0])
        self.assertEqual([b["preco_de"] for b in r["bumps"]], [40.0, 25.0, 30.0])
        self.assertEqual(r["principal"]["preco"], 24.0)
        self.assertEqual(r["bumps"][0]["oferta"], u"exoferta2")

    def test_produto_sugerido_vai_para_fora(self):
        def mexer(d):
            ps = next(v for v in d["data"].values() if isinstance(v, dict) and isinstance(v.get("data"), dict))["data"]["products"]
            ps.append(dict(ps[1], id=999, loadedAs="SUGGESTED_PRODUCT", name=u"Curso sugerido"))
        r = CB.extrair(nuxt_mexido("hotmart-01.html", mexer), "01-pay.hotmart.com.html")
        self.assertEqual(len(r["bumps"]), 3)
        self.assertIn({"tipo": "suggested_product", "nome": u"Curso sugerido"}, r["fora"])

    def test_lista_sem_order_bump_item_nao_conclui_sem_bump(self):
        """Uma amostra só, e com bump: sem ORDER_BUMP_ITEM no SSR o código não afirma 'ele não tem order bump'."""
        def mexer(d):
            listas = [x["products"] for x in CB._andar(d) if isinstance(x.get("products"), list)]
            for ps in listas:
                ps[:] = [p for p in ps if not (isinstance(p, dict) and p.get("loadedAs") == "ORDER_BUMP_ITEM")]
        h = nuxt_mexido("hotmart-01.html", mexer)
        r = CB.extrair(h, "01-pay.hotmart.com.html")
        self.assertEqual((r["extrator"], r["lido"], r["confianca"], r["bumps"]), ("hotmart", True, "heuristica", []))
        f = CB.consolidar(self.oferta({"01-pay.hotmart.com.html": h}))
        self.assertEqual((f["estado"], f["total"]), ("parcial", 0))
        self.assertTrue(any(u"ORDER_BUMP_ITEM" in a for a in f["avisos"]), f["avisos"])
        self.assertIn(u"ORDER_BUMP_ITEM", f["motivo"])

    def test_dado_do_vendedor_nunca_passa_para_o_fato(self):
        self.assertIn(u"vendedor@exemplo.com", fixture("hotmart-01.html"))          # a fixture traz, de propósito
        d = self.oferta({"01-pay.hotmart.com.html": fixture("hotmart-01.html")})
        texto = json.dumps(CB.gravar(d), ensure_ascii=False)
        for mau in (u"vendedor@exemplo.com", u"authorEmail", u"sellerId", u"sellerAffiliation", u"1234567"):
            self.assertNotIn(mau, texto, mau)


class TestCakto(Base):
    def test_le_os_tres_bumps_pela_offer_id(self):
        r = CB.extrair(fixture("cakto-01.html"), "01-pay.cakto.com.br.html")
        self.assertEqual(r["extrator"], "cakto")
        self.assertEqual([b["chave"] for b in r["bumps"]], [u"cakto:ofrt001", u"cakto:ofrt002", u"cakto:ofrt003"])
        self.assertEqual([b["preco"] for b in r["bumps"]], [13.0, 10.0, 7.0])
        self.assertEqual(r["bumps"][2]["nome"], u"RITMOS E LEVADAS PRONTAS PARA AULA")
        self.assertEqual(r["bumps"][2]["nome_oferta"], u"BANCO DE RITMOS PARA VIOLÃO")
        self.assertEqual(r["principal"], {"nome": u"+180 Partituras para Aulas de Violão", "preco": 24.0, "moeda": "BRL"})

    def test_o_bump_id_muda_entre_checkouts_e_mesmo_assim_e_o_mesmo_bump(self):
        self.assertIn(u"bump001", fixture("cakto-01.html")); self.assertIn(u"bump004", fixture("cakto-02.html"))
        d = self.oferta({"01-pay.cakto.com.br.html": fixture("cakto-01.html"), "02-pay.cakto.com.br.html": fixture("cakto-02.html")})
        f = CB.consolidar(d)
        self.assertEqual((f["estado"], f["total"]), ("ok", 3))
        self.assertEqual(f["bumps"][0]["checkouts"], ["01-pay.cakto.com.br.html", "02-pay.cakto.com.br.html"])
        self.assertEqual(f["bumps"][0]["planos"], ["basico", "completo"])
        self.assertEqual(json.dumps(f).count(u"bump001"), 0)

    def test_o_inativo_vai_para_inativos_e_nao_conta(self):
        def mexer(ini):
            ini["product"]["bumps"][2]["offer"]["status"] = "inactive"
        d = self.oferta({"01-pay.cakto.com.br.html": cakto_mexido("cakto-01.html", mexer),
                         "02-pay.cakto.com.br.html": cakto_mexido("cakto-02.html", mexer)})
        f = CB.consolidar(d)
        self.assertEqual((f["estado"], f["total"]), ("ok", 2))
        self.assertEqual([b["chave"] for b in f["inativos"]], [u"cakto:ofrt003"])
        self.assertEqual(f["inativos"][0]["status"], u"inactive")

    def test_lista_vazia_lida_pelo_extrator_e_sem_bump(self):
        def mexer(ini): ini["product"]["bumps"] = []
        d = self.oferta({"01-pay.cakto.com.br.html": cakto_mexido("cakto-01.html", mexer)})
        f = CB.consolidar(d)
        self.assertEqual((f["estado"], f["total"]), ("sem_bump", 0))


class TestGenerico(Base):
    """Kiwify, CartPanda, processamentoseguro, Kirvano e Wiven: nenhum checkout salvo em disco, então o HTML aqui é
    montado à mão no formato de um __NEXT_DATA__. O que importa é a regra: item desligado não é bump."""

    @staticmethod
    def kiwify(bumps):
        data = {"props": {"pageProps": {"product": {"name": u"Produto X", "price": 1990, "order_bumps": bumps}}}}
        return u'<html><script id="__NEXT_DATA__" type="application/json">%s</script></html>' % json.dumps(data)

    def test_status_e_booleanos_de_desligado_vao_para_inativos(self):
        bumps = [{"id": "a", "name": u"Ativo", "price": 990, "status": "active"},
                 {"id": "b", "name": u"Ativo Maiúsculo", "price": 790, "status": "ACTIVE", "enabled": True},
                 {"id": "c", "name": u"Inativo", "price": 590, "status": "inactive"},
                 {"id": "d", "name": u"Pausado", "price": 590, "status": "Paused"},
                 {"id": "e", "name": u"Desligado", "price": 490, "enabled": False},
                 {"id": "f", "name": u"Zero", "price": 490, "active": 0},
                 {"id": "g", "name": u"Texto", "price": 490, "is_active": "false"}]
        r = CB.extrair(self.kiwify(bumps), "01-pay.kiwify.com.br.html")
        self.assertEqual((r["extrator"], r["confianca"]), ("generico", "heuristica"))
        self.assertEqual([b["chave"] for b in r["bumps"]], [u"kiwify:a", u"kiwify:b"])
        self.assertEqual([(b["chave"], b["status"], b["ativo"]) for b in r["inativos"]],
                         [(u"kiwify:c", u"inactive", False), (u"kiwify:d", u"Paused", False), (u"kiwify:e", u"enabled=false", False),
                          (u"kiwify:f", u"active=0", False), (u"kiwify:g", u"is_active=false", False)])

    def test_so_inativos_fica_parcial_e_nunca_sem_bump(self):
        f = CB.consolidar(self.oferta({"01-pay.kiwify.com.br.html": self.kiwify(
            [{"id": "c", "name": u"Inativo", "price": 590, "status": "inactive"}])}))
        self.assertEqual((f["estado"], f["total"], len(f["inativos"])), ("parcial", 0, 1))
        self.assertIn(u"busca genérica", f["motivo"])

    def test_o_total_conta_so_os_ativos_e_cada_um_leva_a_confianca(self):
        f = CB.consolidar(self.oferta({"01-pay.kiwify.com.br.html": self.kiwify(
            [{"id": "a", "name": u"Ativo", "price": 990, "status": "active"},
             {"id": "e", "name": u"Desligado", "price": 490, "enabled": False}])}))
        self.assertEqual((f["estado"], f["total"]), ("parcial", 1))
        self.assertEqual([(b["chave"], b["confianca"]) for b in f["bumps"]], [(u"kiwify:a", u"heuristica")])
        self.assertEqual([b["chave"] for b in f["inativos"]], [u"kiwify:e"])


# ---------- a pasta inteira ----------
class TestConsolidar(Base):
    def test_basico_e_completo_da_wiapy_com_os_mesmos_quatro_viram_quatro(self):
        d = self.oferta({"01-pay.wiapy.com.html": fixture("wiapy-01.html"), "02-pay.wiapy.com.html": fixture("wiapy-02.html")})
        f = CB.consolidar(d)
        self.assertEqual((f["estado"], f["total"]), ("ok", 4))
        self.assertEqual([c["bumps_brutos"] for c in f["checkouts"]], [4, 4])
        self.assertEqual([c["plano"] for c in f["checkouts"]], ["basico", "completo"])
        self.assertEqual([b["n"] for b in f["bumps"]], [1, 2, 3, 4])
        self.assertEqual(len(f["fora"]), 1)                   # o combo aparece nos dois e entra uma vez só

    def test_so_403_e_inacessivel_com_o_motivo_do_lista(self):
        d = self.oferta({}, [u"01\thttps://pay.kirvano.com/a\t(não veio)\tHTTP 403 (Forbidden)",
                             u"02\thttps://pay.kirvano.com/b\t(não veio)\tHTTP 403 (Forbidden)"])
        f = CB.consolidar(d)
        self.assertEqual(f["estado"], "inacessivel")
        self.assertEqual(f["motivo"], u"HTTP 403 (Forbidden) em 2 links pay.kirvano.com")
        self.assertEqual(f["total"], 0)

    def test_plataforma_sem_extrator_nunca_vira_sem_bump(self):
        d = self.oferta({"01-pay.kiwify.com.br.html": u"<html><body><div id='app'></div></body></html>"})
        f = CB.consolidar(d)
        self.assertEqual(f["estado"], "sem_extrator")
        self.assertEqual(f["checkouts"][0]["extrator"], None)
        self.assertIn(u"kiwify", f["motivo"])

    def test_pagina_da_wiapy_sem_o_nuxt_data_tambem_fica_sem_extrator(self):
        d = self.oferta({"01-pay.wiapy.com.html": u"<html><body>mudou tudo</body></html>"})
        self.assertEqual(CB.consolidar(d)["estado"], "sem_extrator")

    def test_um_lido_e_um_403_e_parcial(self):
        d = self.oferta({"01-pay.cakto.com.br.html": fixture("cakto-01.html")},
                        [u"02\thttps://pay.kirvano.com/b\t(não veio)\tHTTP 403 (Forbidden)"])
        f = CB.consolidar(d)
        self.assertEqual((f["estado"], f["total"]), ("parcial", 3))
        self.assertIn(u"pay.kirvano.com/b", f["motivo"])

    def test_sem_pagina_e_sem_link(self):
        d = self.oferta({}, [u"(sem pagina.html do concorrente: nada a visitar)"])
        self.assertEqual(CB.consolidar(d)["estado"], "sem_pagina")
        d = self.oferta({}, [u"(nenhum link de checkout conhecido em pagina.html)"])
        self.assertEqual(CB.consolidar(d)["estado"], "sem_checkout")

    def test_checkout_nunca_visitado_nao_grava_nada(self):
        d = tempfile.mkdtemp(); self._pastas = [d]
        self.assertIsNone(CB.consolidar(d))
        self.assertIsNone(CB.gravar(d))
        self.assertFalse(os.path.exists(os.path.join(d, "00-origem")))

    def test_extrator_quebrado_vira_estado_e_nao_excecao(self):
        d = self.oferta({"01-pay.cakto.com.br.html": fixture("cakto-01.html")})
        with mock.patch.dict(CB.EXTRATORES, {"cakto": mock.Mock(side_effect=KeyError("bumps"))}):
            f = CB.gravar(d)
        self.assertEqual(f["estado"], "erro_extrator")
        self.assertEqual(CB.ler(d)["estado"], "erro_extrator")

    def test_link_de_outro_produto_gera_aviso(self):
        """O popup oculto da Kirvano põe checkout de outro produto na página: três produtos principais é o sinal."""
        def outro(ini): ini.update(name=u"Guia Visual da Transmissão", price=29.0)
        d = self.oferta({"01-pay.cakto.com.br.html": fixture("cakto-01.html"), "02-pay.cakto.com.br.html": fixture("cakto-02.html"),
                         "03-pay.cakto.com.br.html": cakto_mexido("cakto-01.html", outro)})
        self.assertTrue(any(u"produtos principais" in a for a in CB.consolidar(d)["avisos"]))

    def test_gravar_escreve_o_json_e_ler_devolve_o_mesmo(self):
        d = self.oferta({"01-pay.hotmart.com.html": fixture("hotmart-01.html")})
        f = CB.gravar(d)
        self.assertEqual(CB.ler(d)["total"], f["total"])
        self.assertEqual((f["estado"], f["total"], f["checkouts"][0]["plano"]), ("ok", 3, "unico"))
        self.assertEqual(set(f), {"versao", "gerado_em", "estado", "motivo", "total", "checkouts", "bumps", "inativos", "fora", "avisos"})


# ---------- o passo bumps-checkout grava o fato ----------
class Baixador(object):
    def __init__(self, paginas, recusar=()):
        self.paginas, self.recusar, self.chamadas = paginas, tuple(recusar), []

    def __call__(self, url):
        self.chamadas.append(url)
        for r in self.recusar:
            if r in url: raise urllib.error.HTTPError(url, 403, "Forbidden", {}, None)
        return self.paginas[url]


class TestPasso(Base):
    def setUp(self):
        self.raiz = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.raiz, True)
        for chave in ("OFERTAS_DIR", "FILA_DIR"):
            antes = getattr(config, chave)
            self.addCleanup(setattr, config, chave, antes)
            novo = os.path.join(self.raiz, chave.split("_")[0].lower()); os.makedirs(novo, exist_ok=True)
            setattr(config, chave, novo)

    def pagina(self, html):
        d = os.path.join(config.OFERTAS_DIR, "CONSTRUCAO", "x")
        os.makedirs(os.path.join(d, "00-origem"), exist_ok=True)
        if html is not None:
            with io.open(os.path.join(d, "00-origem", "pagina.html"), "w", encoding="utf-8") as f: f.write(html)
        return d

    def test_o_script_do_passo_grava_o_bumps_json(self):
        b1, b2 = u"https://pay.cakto.com.br/exemp01_111111", u"https://pay.cakto.com.br/exemp02_111112"
        d = self.pagina(u'<a href="%s">básico</a><a href="%s">completo</a>' % (b1, b2))
        self.assertEqual(CC.main(d, Baixador({b1: fixture("cakto-01.html"), b2: fixture("cakto-02.html")})), 0)
        f = CB.ler(d)
        self.assertEqual((f["estado"], f["total"]), ("ok", 3))

    def test_sem_pagina_o_fato_diz_sem_pagina(self):
        d = self.pagina(None)
        self.assertEqual(CC.main(d, Baixador({})), 0)
        self.assertEqual(CB.ler(d)["estado"], "sem_pagina")

    def test_kirvano_403_vira_inacessivel(self):
        d = self.pagina(u'<a href="https://pay.kirvano.com/abc">comprar</a>')
        self.assertEqual(CC.main(d, Baixador({}, recusar=("kirvano",))), 0)
        self.assertEqual(CB.ler(d)["estado"], "inacessivel")

    def test_erro_no_fato_nao_derruba_o_passo(self):
        d = self.pagina(u'<a href="https://pay.cakto.com.br/abc">comprar</a>')
        with mock.patch.object(CB, "consolidar", side_effect=RuntimeError("quebrou")):
            self.assertEqual(CC.main(d, Baixador({u"https://pay.cakto.com.br/abc": u"<html></html>"})), 0)
        self.assertEqual(CB.ler(d)["estado"], "erro_extrator")

    def test_hotmart_basico_e_completo_do_mesmo_produto_sao_dois_checkouts(self):
        """O ?off= separa o básico do completo na Hotmart; sem ele, os dois viravam um link só."""
        html = (u'<a href="https://pay.hotmart.com/K10000000A?off=aaaa1111">básico</a>'
                u'<a href="https://pay.hotmart.com/K10000000A?off=bbbb2222&checkoutMode=10">completo</a>'
                u'<a href="https://pay.hotmart.com/K10000000A?off=aaaa1111&utm_source=fb">de novo</a>')
        self.assertEqual(len(CC.links(html)), 2)
        self.assertEqual(len(CC.links(u'<a href="https://pay.cakto.com.br/a?x=1">a</a><a href="https://pay.cakto.com.br/a?x=2">b</a>')), 1)


class TestLinks(unittest.TestCase):
    """Os links que o bumps-checkout visita: o que não é checkout desta página fica de fora antes da rede."""
    BASICO = u"https://pay.kirvano.com/55555555-5555-4555-8555-555555555551"
    COMPLETO = u"https://pay.kirvano.com/55555555-5555-4555-8555-555555555552"
    POPUP = u"https://pay.kirvano.com/55555555-5555-4555-8555-555555555553"

    def test_popup_invisivel_do_construtor_de_pagina_nao_vira_checkout(self):
        """O popup do modelo do construtor de página, com "visivel": false, leva links de outro produto;
        com eles, o fato juntava os bumps de dois produtos e a conferência mandava modelar todos."""
        h = fixture("pagina-kirvano-popup.html")
        self.assertIn(self.POPUP, h)
        self.assertEqual(CC.links(h), [self.BASICO, self.COMPLETO])

    def test_link_do_popup_que_tambem_esta_visivel_fica(self):
        h = fixture("pagina-kirvano-popup.html").replace(u"</body>", u'<a href="%s">QUERO O COMPLETO</a></body>' % self.POPUP)
        self.assertEqual(CC.links(h), [self.BASICO, self.COMPLETO, self.POPUP])

    def test_prefixo_sem_caminho_num_script_nao_vira_checkout(self):
        """'let prefix = [..., "https://pay.hotmart.com"]' do script de UTM, cru e dentro de JSON."""
        h = (u'<script>\n    let prefix = ["https://payment.hotmart.com", "https://pay.hotmart.com"];\n</script>'
             u'<a href="https://pay.hotmart.com/E10000000B?checkoutMode=10" class="px-">QUERO</a>'
             u'<script id="__PV_DATA__" type="application/json">{"custom_html_extra":"\\u003cscript>\\n    let prefix = '
             u'[\\"https://payment.hotmart.com\\", \\"https://pay.hotmart.com\\"];"}</script>')
        self.assertEqual(CC.links(h), [u"https://pay.hotmart.com/E10000000B?checkoutMode=10"])


# ---------- a auditoria das ofertas já construídas ----------
LEGADO = u"""# 05 · Order Bumps (skill gerador-orderbumps-mvt)

### ORDER BUMP 1: "Ideia A" [DOR]
### ORDER BUMP 2: "Ideia B" [DOR]
### ORDER BUMP 3: "Ideia C" [DOR]
### ORDER BUMP 4: "Ideia D" [DOR]

## BUMP 1: Ideia A
**Preço: R$ 9,90**
## BUMP 2: Ideia C
**Preço: R$ 9,90**
## BUMP 3: Ideia D
**Preço: R$ 9,90**
"""

V2 = u"".join(u'### ORDER BUMP %d: "Bump %d"\n**Preço: R$ %s**\n**Origem do bump: concorrente (cakto:%s)**\n\n' % (n, n, p, k)
              for n, p, k in ((1, u"13,00", u"ofrt001"), (2, u"10,00", u"ofrt002"), (3, u"7,00", u"ofrt003")))


class TestAuditoria(unittest.TestCase):
    """manutencao/auditar_bumps.py: --ver não grava nada; sem --ver grava só o _bumps.json, nunca o 05-bumps.md."""

    def setUp(self):
        self.raiz = tempfile.mkdtemp(); self.addCleanup(shutil.rmtree, self.raiz, True)
        self.ofertas, self.fila = os.path.join(self.raiz, "ofertas"), os.path.join(self.raiz, "fila")
        os.makedirs(self.fila)
        self.pasta("a-ok", V2, checkout=True)
        self.pasta("b-legado", LEGADO, checkout=True)
        self.pasta("c-kirvano", LEGADO, pagina=u'<a href="https://pay.kirvano.com/abc">comprar</a>')
        self.pasta("d-hotmart", LEGADO, pagina=u'<a href="https://pay.hotmart.com/X1?off=a">comprar</a>')

    def pasta(self, nome, md, checkout=False, pagina=None):
        d = os.path.join(self.ofertas, "CONSTRUCAO", nome)
        os.makedirs(os.path.join(d, "docs"))
        with io.open(os.path.join(d, "docs", "05-bumps.md"), "w", encoding="utf-8") as f: f.write(md)
        if checkout:
            c = os.path.join(d, "00-origem", "checkout"); os.makedirs(c)
            for n in ("01", "02"): shutil.copy(os.path.join(DADOS, "cakto-%s.html" % n), os.path.join(c, "%s-pay.cakto.com.br.html" % n))
            with io.open(os.path.join(c, "_lista.txt"), "w", encoding="utf-8") as f:
                f.write(u"01\thttps://pay.cakto.com.br/a\t01-pay.cakto.com.br.html\t1 bytes\n02\thttps://pay.cakto.com.br/b\t02-pay.cakto.com.br.html\t1 bytes\n")
        if pagina:
            os.makedirs(os.path.join(d, "00-origem"), exist_ok=True)
            with io.open(os.path.join(d, "00-origem", "pagina.html"), "w", encoding="utf-8") as f: f.write(pagina)
        with io.open(os.path.join(self.fila, "constr-%s.json" % nome), "w", encoding="utf-8") as f:
            f.write(json.dumps({"id": "constr-" + nome, "oferta": "CONSTRUCAO/" + nome, "entrada": {}}))

    def rodar(self, *args):
        import subprocess, sys
        env = dict(os.environ, OFERTAS_DIR=self.ofertas, FILA_DIR=self.fila)
        p = subprocess.run([sys.executable, os.path.join(RAIZ, "manutencao", "auditar_bumps.py")] + list(args),
                           capture_output=True, text=True, encoding="utf-8", env=env)
        self.assertEqual(p.returncode, 0, p.stderr)
        return p.stdout

    def md(self, nome):
        with io.open(os.path.join(self.ofertas, "CONSTRUCAO", nome, "docs", "05-bumps.md"), encoding="utf-8") as f: return f.read()

    def gravados(self):
        return sorted(r.split(os.sep)[-3] for r, _, fs in os.walk(self.ofertas) for f in fs if f == "_bumps.json")

    def test_ver_so_relata_e_classifica(self):
        antes = self.md("b-legado")
        out = self.rodar("--ver")
        self.assertIn(u"[A] a-ok", out)
        self.assertIn(u"[B] b-legado", out)
        self.assertIn(u"o checkout dele tem 3 bumps e o 05-bumps.md não usa nenhum", out)
        self.assertIn(u"painel antigo: 7", out)                      # 4 ideias + 3 escolhidos
        self.assertIn(u"[D] c-kirvano", out)
        self.assertIn(u"não visitado: 1 link(s) kirvano", out)
        self.assertIn(u"[C] d-hotmart", out)
        self.assertIn(u"resumo: A=1, B=1, C=1, D=1", out)
        self.assertEqual(self.gravados(), [])
        self.assertEqual(self.md("b-legado"), antes)

    def test_sem_ver_grava_so_o_fato_onde_o_checkout_esta_salvo(self):
        self.rodar()
        self.assertEqual(self.gravados(), ["a-ok", "b-legado"])
        self.assertEqual(self.md("b-legado"), LEGADO)
        self.assertEqual(sorted(os.listdir(self.fila)), ["constr-a-ok.json", "constr-b-legado.json", "constr-c-kirvano.json", "constr-d-hotmart.json"])


if __name__ == "__main__":
    unittest.main()
