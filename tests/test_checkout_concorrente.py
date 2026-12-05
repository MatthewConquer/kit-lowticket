# -*- coding: utf-8 -*-
"""checkout_concorrente: os links de checkout na página dele e a visita a cada um, sem tocar na rede.

O baixador entra por parâmetro: aqui passa um de mentira, que conta as chamadas e sabe recusar com 403,
como a Kirvano e a Wiven recusam de verdade. Nenhum teste abre socket.
"""
import io, json, os, shutil, tempfile, unittest, urllib.error
os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())
from construcao import checkout_concorrente as C
from motor import config

KIRVANO = u"https://pay.kirvano.com/8f1c2d3e-aaaa-bbbb-cccc-1234567890ab"
CAKTO = u"https://pay.cakto.com.br/3n8k2m9"
PANDA = u"https://exemplo.mycartpanda.com/checkout/100200300"
HOTMART = u"https://pay.hotmart.com/W12345678X"

HTML = u"""<!doctype html><html><head><title>Oferta do concorrente</title></head><body>
<a class="cta" href="%s">COMPRAR AGORA</a>
<a class="cta" href="%s?utm_source=fb&amp;utm_medium=ig">COMPRAR AGORA</a>
<a href="%s">plano completo</a>
<script>window.__links = {"bump": "https:\\/\\/exemplo.mycartpanda.com\\/checkout\\/100200300"};</script>
<a href="https://rede-social.exemplo.com/oconcorrente">rede social</a>
<!-- host de ficcao de forma esquisita DE PROPOSITO: "naomycartpanda.com.exemplo.com" CONTEM "mycartpanda.com"
     sem ser dele, e e isso que prova a fronteira de dominio do _de_plataforma (d == p ou d.endswith("." + p)).
     Trocar por um host que nao contenha "mycartpanda.com" faz este teste passar por vacuidade: nao troque. -->
<a href="https://naomycartpanda.com.exemplo.com/nao-e-checkout">parceiro</a>
<p>Dúvidas? O link do básico é %s.</p>
<a href="%s/">rodapé</a>
</body></html>""" % (KIRVANO, KIRVANO, CAKTO, HOTMART, KIRVANO)


class Baixador(object):
    """Um navegador de mentira: devolve o html combinado, ou recusa como a Kirvano recusa."""

    def __init__(self, recusar=()):
        self.recusar, self.chamadas = tuple(recusar), []

    def __call__(self, url):
        self.chamadas.append(url)
        for r in self.recusar:
            if r in url: raise urllib.error.HTTPError(url, 403, "Forbidden", {}, None)
        return u"<html><body>checkout de %s</body></html>" % url


class TestLinks(unittest.TestCase):
    def test_acha_os_checkouts_na_ordem_da_pagina(self):
        self.assertEqual(C.links(HTML), [KIRVANO, CAKTO, PANDA, HOTMART])

    def test_o_mesmo_checkout_repetido_conta_uma_vez(self):
        """A mesma url com utm, com barra no fim e escapada no script é o mesmo checkout."""
        self.assertEqual([u for u in C.links(HTML) if u.startswith(u"https://pay.kirvano.com")], [KIRVANO])
        self.assertEqual(C.links(HTML).count(PANDA), 1)

    def test_o_lixo_da_pagina_nao_entra(self):
        junto = u" ".join(C.links(HTML))
        self.assertNotIn(u"rede-social.exemplo.com", junto)
        self.assertNotIn(u"naomycartpanda.com.exemplo.com", junto)

    def test_html_vazio_nao_levanta(self):
        self.assertEqual(C.links(u""), [])
        self.assertEqual(C.links(None), [])

    def test_as_oito_plataformas_medidas_sao_reconhecidas(self):
        for d in (u"pay.cakto.com.br", u"pay.hotmart.com", u"pay.wiapy.com",
                  u"checkout.processamentoseguro.shop", u"mycartpanda.com", u"pay.kiwify.com.br",
                  u"pay.kirvano.com", u"checkout.wiven.com.br"):
            self.assertIn(d, C.PLATAFORMAS, d)
            self.assertEqual(C.links(u'<a href="https://%s/abc123">x</a>' % d), [u"https://%s/abc123" % d], d)


class TestBaixarTodos(unittest.TestCase):
    def setUp(self):
        self.dest = os.path.join(tempfile.mkdtemp(), "checkout")
        self.addCleanup(shutil.rmtree, os.path.dirname(self.dest), True)

    def lista(self):
        with io.open(os.path.join(self.dest, "_lista.txt"), encoding="utf-8") as f: return f.read()

    def test_grava_um_arquivo_por_checkout_e_a_lista(self):
        b = Baixador()
        arquivos = C.baixar_todos(self.dest, [KIRVANO, CAKTO], b)
        self.assertEqual(arquivos, ["01-pay.kirvano.com.html", "02-pay.cakto.com.br.html"])
        for nome in arquivos:
            self.assertTrue(os.path.exists(os.path.join(self.dest, nome)), nome)
        lista = self.lista()
        self.assertIn(u"01\t%s\t01-pay.kirvano.com.html" % KIRVANO, lista)
        self.assertIn(u"02\t%s\t02-pay.cakto.com.br.html" % CAKTO, lista)
        self.assertEqual(b.chamadas, [KIRVANO, CAKTO])

    def test_403_fica_na_lista_com_o_motivo_e_nao_derruba_o_resto(self):
        b = Baixador(recusar=("pay.kirvano.com",))
        arquivos = C.baixar_todos(self.dest, [KIRVANO, CAKTO], b)
        self.assertEqual(arquivos, ["02-pay.cakto.com.br.html"])
        lista = self.lista()
        self.assertIn(u"(não veio)", lista)
        self.assertIn(u"HTTP 403", lista)
        self.assertIn(KIRVANO, lista)
        self.assertIn(u"02-pay.cakto.com.br.html", lista)

    def test_erro_de_rede_tambem_so_vira_linha(self):
        class Caiu(Baixador):
            def __call__(self, url):
                self.chamadas.append(url)
                raise urllib.error.URLError("timed out")
        C.baixar_todos(self.dest, [CAKTO], Caiu())
        self.assertIn(u"(não veio)", self.lista())
        self.assertIn(u"URLError", self.lista())

    def test_rodar_de_novo_nao_baixa_outra_vez(self):
        b = Baixador()
        C.baixar_todos(self.dest, [KIRVANO, CAKTO], b)
        primeira = self.lista()
        C.baixar_todos(self.dest, [KIRVANO, CAKTO], b)
        self.assertEqual(self.lista(), primeira)
        self.assertEqual(len(b.chamadas), 2)

    def test_nao_visita_mais_que_o_maximo(self):
        b = Baixador()
        C.baixar_todos(self.dest, [u"https://pay.cakto.com.br/%d" % i for i in range(20)], b)
        self.assertEqual(len(b.chamadas), C.MAX)


class TestMain(unittest.TestCase):
    """As pastas do módulo saem de config em tempo de chamada, então aqui config aponta para temporárias.

    Sem isto o teste mexeria na pasta de ofertas de verdade do operador (rodando a suíte inteira, outro
    módulo já importou o config com o ambiente da máquina).
    """

    def setUp(self):
        self.raiz = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.raiz, True)
        for chave in ("OFERTAS_DIR", "FILA_DIR"):
            antes = getattr(config, chave)
            self.addCleanup(setattr, config, chave, antes)
            novo = os.path.join(self.raiz, chave.split("_")[0].lower())
            os.makedirs(novo, exist_ok=True)
            setattr(config, chave, novo)

    def oferta(self, nome):
        rel = os.path.join("CONSTRUCAO", nome)
        d = os.path.join(config.OFERTAS_DIR, rel)
        os.makedirs(os.path.join(d, "00-origem"), exist_ok=True)
        return rel, d

    def ticket(self, id_, rel, concepcao_dir):
        with io.open(os.path.join(config.FILA_DIR, id_ + ".json"), "w", encoding="utf-8") as f:
            f.write(json.dumps({"id": id_, "oferta": rel, "fluxo": "construir-oferta",
                                "entrada": {"concepcao_dir": concepcao_dir}}, ensure_ascii=False))

    def lista(self, d):
        with io.open(os.path.join(d, "00-origem", "checkout", "_lista.txt"), encoding="utf-8") as f:
            return f.read()

    def test_acha_o_pagina_html_na_pasta_da_concepcao_do_ticket(self):
        rel, d = self.oferta("checkout-ticket")
        conc = os.path.join(self.raiz, "concepcao")
        os.makedirs(conc, exist_ok=True)
        with io.open(os.path.join(conc, "pagina.html"), "w", encoding="utf-8") as f: f.write(HTML)
        self.ticket("constr-checkout-1", rel, conc)
        b = Baixador(recusar=("pay.kirvano.com",))
        self.assertEqual(C.main(d, b), 0)
        self.assertEqual(b.chamadas, [KIRVANO, CAKTO, PANDA, HOTMART])
        self.assertTrue(os.path.exists(os.path.join(d, "00-origem", "checkout", "02-pay.cakto.com.br.html")))
        self.assertIn(u"HTTP 403", self.lista(d))

    def test_pagina_html_na_propria_oferta_tem_preferencia(self):
        rel, d = self.oferta("checkout-proprio")
        with io.open(os.path.join(d, "00-origem", "pagina.html"), "w", encoding="utf-8") as f:
            f.write(u'<a href="%s">x</a>' % CAKTO)
        b = Baixador()
        self.assertEqual(C.main(d, b), 0)
        self.assertEqual(b.chamadas, [CAKTO])

    def test_sem_pagina_html_o_passo_termina_bem_e_diz_por_que(self):
        rel, d = self.oferta("checkout-sem-pagina")
        b = Baixador()
        self.assertEqual(C.main(d, b), 0)
        self.assertEqual(b.chamadas, [])
        self.assertIn(u"sem pagina.html", self.lista(d))

    def test_pagina_sem_checkout_conhecido_termina_bem(self):
        rel, d = self.oferta("checkout-sem-link")
        with io.open(os.path.join(d, "00-origem", "pagina.html"), "w", encoding="utf-8") as f:
            f.write(u'<a href="https://rede-social.exemplo.com/x">x</a>')
        b = Baixador()
        self.assertEqual(C.main(d, b), 0)
        self.assertEqual(b.chamadas, [])
        self.assertIn(u"nenhum link de checkout conhecido", self.lista(d))


FLUXOS = ("construir-oferta.json", "construir-idioma.json")
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def fluxo(arquivo):
    with io.open(os.path.join(RAIZ, "fluxos", arquivo), encoding="utf-8") as f: return json.load(f)


class TestFluxos(unittest.TestCase):
    """Os dois fluxos chamam o script do checkout antes de mapear os bumps."""

    def passo(self, arquivo, nome):
        return next(p for p in fluxo(arquivo)["passos"] if p["nome"] == nome)

    def test_o_script_roda_logo_antes_do_passo_dos_bumps(self):
        for a in FLUXOS:
            nomes = [p["nome"] for p in fluxo(a)["passos"]]
            self.assertEqual(nomes[nomes.index("bumps") - 1], "bumps-checkout", a)
            p = self.passo(a, "bumps-checkout")
            self.assertEqual(p["tipo"], "script", a)
            self.assertEqual(p["cmd"][1], "{raiz}/construcao/checkout_concorrente.py", a)
            self.assertNotIn("saida_esperada", p, a)   # pode não haver checkout nenhum

    def test_os_bumps_sao_mapeados_do_checkout_e_a_fase_nunca_e_pulada(self):
        """Sem bump dele, ou com o checkout dele não conferido, a oferta sai com os 3 nossos (regra de 28/09/2026)."""
        for a in FLUXOS:
            t = self.passo(a, "bumps")["prompt"]
            self.assertIn(u"00-origem/checkout/", t, a)
            self.assertNotIn(u"A FASE É PULADA", t, a)
            self.assertIn(u"'Concorrente: não conferido'", t, a)
            self.assertIn(u"OS 3 NOSSOS ENTRAM SEMPRE", t, a)
            # a skill antiga só aparece para ser afastada: ela se dispara com "criar order bumps" e a regra dela
            # (ferramenta, checklist, planilha, de 5 a 8 ideias numa faixa fixa) contraria a do operador
            self.assertIn(u"Não use a skill gerador-orderbumps-mvt, nem para tirar ideia", t, a)
            self.assertEqual(t.count(u"gerador-orderbumps-mvt"), 1, a)
            self.assertIn(u"### ORDER BUMP N", t, a)   # o cabeçalho que o construcao/bumps.py lê no painel
            self.assertEqual(self.passo(a, "bumps")["saida_esperada"], ["docs/05-bumps.md"], a)

    def test_a_construcao_nao_faz_capa_de_bump(self):
        """D5 (28/09/2026): o 05-bumps.md é a lista de candidatos (os dele mais os 3 nossos); capa para todos eles de
        saída era trabalho jogado fora. A capa sai no produzir-bumps, só dos que o operador marcar."""
        for a in FLUXOS:
            t = self.passo(a, "pacote-mockups")["prompt"]
            self.assertNotIn(u"as 3 CAPAS", t, a)
            self.assertNotIn(u"CAPAS 1:1 dos order bumps", t, a)
            self.assertNotIn(u"capas dos bumps", t, a)
            self.assertIn(u"NENHUMA CAPA DE ORDER BUMP NESTE PACOTE", t, a)
            self.assertIn(u"a capa de cada bump sai no fluxo produzir-bumps, só dos que o operador marcar no painel", t, a)
            m = self.passo(a, "montar-pagina")["prompt"]
            for velho in (u"Capas dos bumps", u"Mockups/otimizadas", u"(4)"):
                self.assertNotIn(velho, m, (a, velho))
            self.assertIn(u"(3) Confira:", m, a)

    def test_nenhum_travessao_nos_passos_mexidos(self):
        for a in FLUXOS:
            for nome in ("bumps", "bumps-checkout", "pacote-mockups"):
                t = self.passo(a, nome).get("prompt", u"") + u" " + self.passo(a, nome).get("aviso", u"")
                for mau in (u"—", u"–"):
                    self.assertNotIn(mau, t, (a, nome))


if __name__ == "__main__":
    unittest.main()
