# -*- coding: utf-8 -*-
"""Faixa de urgência do topo e frase do plano completo nos quatro idiomas.

A trava é o espanhol: as páginas LATAM em produção passam por aqui, então o texto e os avisos do `es`
estão presos letra por letra ao que a função escrevia antes de virar multilíngue.
"""
import io, os, time, shutil, tempfile, unittest

from construcao import conformar_pagina as CP

HOJE = time.strftime("%d/%m/%Y")

# A faixa termina com o mesmo raio com que comeca, DEPOIS do </span> da data (regra do operador,
# 01/10/2026): dentro do span, o script que escreve a data apagaria o emoji.
FAIXA_ES_HOJE = u"⚡ OFERTA ESPECIAL DISPONIBLE SOLO HOY <span class=\"hoy\" id=\"hoje\">%s</span> ⚡" % HOJE
FAIXA_FR_HOJE = u"⚡ OFFRE SPÉCIALE DISPONIBLE AUJOURD'HUI SEULEMENT <span class=\"hoy\" id=\"hoje\">%s</span> ⚡" % HOJE
FAIXA_EN_HOJE = u"⚡ SPECIAL OFFER AVAILABLE TODAY ONLY <span class=\"hoy\" id=\"hoje\">%s</span> ⚡" % HOJE


def pagina(lang, was, price, faixa=u"OFERTA DE ONTEM", frase=u"texto qualquer"):
    """Página mínima: a faixa do topo e um card de plano completo com was/price."""
    return (u'<!doctype html>\n<html lang="%s">\n<body>\n'
            u'<div class="bar">%s</div>\n'
            u'<div class="plan full"><p class="was">%s</p><p class="price">%s</p><p>%s</p></div>\n'
            u'</body>\n</html>\n') % (lang, faixa, was, price, frase)


class TestEspanholNaoMuda(unittest.TestCase):
    """O que sai hoje para o `es`, saindo igual depois da generalização."""

    def test_frase_do_plano_completo_e_o_aviso_dela(self):
        avisos = []
        html = CP.frase_do_plano_completo(pagina("es", u"Valor total: US$24.00", u"US$12.00"), avisos)
        self.assertIn(u"<p>Pago único<br><b>✓ Ahorras US$ 12.00</b></p>", html)
        self.assertEqual(avisos, [u"plano completo (es): frase abaixo do preço -> Ahorras US$ 12.00"])

    def test_faixa_do_topo_e_o_aviso_dela(self):
        avisos = []
        html = CP.faixa_do_topo(pagina("es", u"US$24.00", u"US$12.00"), avisos)
        self.assertIn(u'<div class="bar">%s</div>' % FAIXA_ES_HOJE, html)
        self.assertIn(u'<script id="js-hoy">', html)
        self.assertEqual(avisos, [u"faixa do topo (es): texto fixo com a data do dia"])

    def test_faixa_certa_com_data_velha_nao_e_reescrita(self):
        avisos = []
        velha = u"⚡ OFERTA ESPECIAL DISPONIBLE SOLO HOY <span class=\"hoy\" id=\"hoje\">01/01/2020</span>"
        html = CP.faixa_do_topo(pagina("es", u"US$24.00", u"US$12.00", faixa=velha), avisos)
        self.assertIn(u"01/01/2020", html)
        self.assertEqual(avisos, [])

    def test_sem_economia_para_calcular_avisa_como_antes(self):
        avisos = []
        html = CP.frase_do_plano_completo(pagina("es", u"US$12.00", u"US$12.00"), avisos)
        self.assertIn(u"<p>texto qualquer</p>", html)
        self.assertEqual(avisos, [u"plano completo: não deu para calcular a economia"])


class TestQuatroIdiomas(unittest.TestCase):
    def test_frances_poe_o_simbolo_depois_e_decimal_por_virgula(self):
        avisos = []
        html = CP.faixa_do_topo(CP.frase_do_plano_completo(pagina("fr", u"24,00 €", u"12,00 €"), avisos), avisos)
        self.assertIn(u"<p>Paiement unique<br><b>✓ Vous économisez 12,00 €</b></p>", html)
        self.assertIn(u'<div class="bar">%s</div>' % FAIXA_FR_HOJE, html)
        self.assertEqual(avisos, [u"plano completo (fr): frase abaixo do preço -> Vous économisez 12,00 €",
                                  u"faixa do topo (fr): texto fixo com a data do dia"])

    def test_frances_calcula_a_economia_com_numeros_franceses(self):
        avisos = []
        html = CP.frase_do_plano_completo(pagina("fr", u"Valeur totale: 37,90 €", u"9,90 €"), avisos)
        self.assertIn(u"<b>✓ Vous économisez 28,00 €</b>", html)

    def test_ingles_cola_o_simbolo_no_numero(self):
        avisos = []
        html = CP.faixa_do_topo(CP.frase_do_plano_completo(pagina("en", u"$24.00", u"$12.00"), avisos), avisos)
        self.assertIn(u"<p>One-time payment<br><b>✓ You save $12.00</b></p>", html)
        self.assertIn(u'<div class="bar">%s</div>' % FAIXA_EN_HOJE, html)
        self.assertEqual(avisos, [u"plano completo (en): frase abaixo do preço -> You save $12.00",
                                  u"faixa do topo (en): texto fixo com a data do dia"])

    def test_portugues_sai_intacto(self):
        avisos = []
        original = pagina("pt", u"R$ 74,00", u"R$ 37,00")
        html = CP.faixa_do_topo(CP.frase_do_plano_completo(original, avisos), avisos)
        self.assertEqual(html, original)
        self.assertEqual(avisos, [])
        self.assertNotIn(u"js-hoy", html)

    def test_idioma_de_fora_da_tabela_sai_intacto(self):
        avisos = []
        original = pagina("de", u"24,00", u"12,00")
        self.assertEqual(CP.faixa_do_topo(CP.frase_do_plano_completo(original, avisos), avisos), original)
        self.assertEqual(avisos, [])

    def test_preco_no_idioma_usa_simbolo_e_decimal_da_tabela(self):
        self.assertEqual(CP.preco_no_idioma("es", 12.0), u"US$ 12.00")
        self.assertEqual(CP.preco_no_idioma("fr", 12.0), u"12,00 €")
        self.assertEqual(CP.preco_no_idioma("en", 12.0), u"$12.00")
        self.assertEqual(CP.preco_no_idioma("pt", 12.0), u"R$ 12,00")


TEMPLATE = (u'<!doctype html>\n<html lang="pt">\n<head><style>:root{--white:#fff}body{background:var(--white)}</style></head>\n'
            u'<body>\n<div class="bar">FAIXA</div>\n'
            u'<section class="planos" id="planos">\n'
            u'<div class="plan full"><p class="was">TOTAL</p><p class="price">PRECO</p><p>frase</p>'
            u'<ul><li>\U0001F381 Bônus #1: Um</li></ul><a href="#a" class="cta sm">CTA</a></div>\n'
            u'<div class="plan basic"><ul><li>item</li></ul><a href="#b" class="cta sm gray">CTA</a></div>\n'
            u'</section>\n<span class="selo-hero">SELO</span>\n</body>\n</html>\n')


class TestConformarIdempotente(unittest.TestCase):
    """Rodar `conformar` duas vezes na mesma pasta não muda mais nada na segunda passada."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="conformar-idiomas-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.tpl = os.path.join(self.dir, "template.html")
        with io.open(self.tpl, "w", encoding="utf-8") as f: f.write(TEMPLATE)

    def _pasta(self, lang, was, price):
        pasta = os.path.join(self.dir, lang)
        os.makedirs(os.path.join(pasta, "pagina"))
        html = (TEMPLATE.replace(u'<html lang="pt">', u'<html lang="%s">' % lang)
                        .replace(u"<p class=\"was\">TOTAL</p>", u'<p class="was">%s</p>' % was)
                        .replace(u"<p class=\"price\">PRECO</p>", u'<p class="price">%s</p>' % price))
        with io.open(os.path.join(pasta, "pagina", "index.html"), "w", encoding="utf-8") as f: f.write(html)
        return pasta

    def _conformar_duas_vezes(self, lang, was, price):
        pasta = self._pasta(lang, was, price)
        p = os.path.join(pasta, "pagina", "index.html")
        CP.conformar(pasta, self.tpl)
        with io.open(p, encoding="utf-8") as f: uma = f.read()
        CP.conformar(pasta, self.tpl)
        with io.open(p, encoding="utf-8") as f: return uma, f.read()

    def test_espanhol(self):
        uma, duas = self._conformar_duas_vezes("es", u"US$24.00", u"US$12.00")
        self.assertIn(u"Pago único<br><b>✓ Ahorras US$ 12.00</b>", uma)
        self.assertIn(FAIXA_ES_HOJE, uma)
        self.assertEqual(uma, duas)

    def test_frances(self):
        uma, duas = self._conformar_duas_vezes("fr", u"24,00 €", u"12,00 €")
        self.assertIn(u"Paiement unique<br><b>✓ Vous économisez 12,00 €</b>", uma)
        self.assertIn(FAIXA_FR_HOJE, uma)
        self.assertEqual(uma, duas)

    def test_ingles(self):
        uma, duas = self._conformar_duas_vezes("en", u"$24.00", u"$12.00")
        self.assertIn(u"One-time payment<br><b>✓ You save $12.00</b>", uma)
        self.assertIn(FAIXA_EN_HOJE, uma)
        self.assertEqual(uma, duas)

    def test_portugues_nao_ganha_faixa_nem_frase(self):
        uma, duas = self._conformar_duas_vezes("pt", u"R$ 74,00", u"R$ 37,00")
        self.assertIn(u'<div class="bar">FAIXA</div>', uma)
        self.assertIn(u"<p>frase</p>", uma)
        self.assertNotIn(u"js-hoy", uma)
        self.assertEqual(uma, duas)


class TestTemplateEscolhidoPeloOperador(unittest.TestCase):
    """Qual template a página segue: a escolha do operador, nunca um nome chumbado no código.

    Os templates são da skill paginas-de-vendas e qual deles a oferta usa é escolha do operador: o passo
    pagina-html grava o nome em pagina/TEMPLATE.txt e o conformar lê de lá."""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="conformar-template-")
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.pasta = os.path.join(self.dir, "oferta")
        os.makedirs(os.path.join(self.pasta, "pagina"))
        with io.open(os.path.join(self.pasta, "pagina", "index.html"), "w", encoding="utf-8") as f:
            f.write(TEMPLATE.replace(u'<p class="was">TOTAL</p>', u'<p class="was">R$ 74,00</p>')
                            .replace(u'<p class="price">PRECO</p>', u'<p class="price">R$ 37,00</p>'))
        self.skills = tempfile.mkdtemp(prefix="skills-")
        self.addCleanup(shutil.rmtree, self.skills, True)
        self._tpls, self._env = CP.TEMPLATES, os.environ.get("TEMPLATE_PAGINA")
        CP.TEMPLATES = os.path.join(self.skills, "paginas-de-vendas", "templates")
        os.environ.pop("TEMPLATE_PAGINA", None)
        self.addCleanup(self._restaurar)

    def _restaurar(self):
        CP.TEMPLATES = self._tpls
        if self._env is None: os.environ.pop("TEMPLATE_PAGINA", None)
        else: os.environ["TEMPLATE_PAGINA"] = self._env

    def _template(self, nome):
        d = os.path.join(CP.TEMPLATES, nome); os.makedirs(d)
        with io.open(os.path.join(d, "index.html"), "w", encoding="utf-8") as f: f.write(TEMPLATE)
        return os.path.join(d, "index.html")

    def _escolher(self, nome):
        with io.open(os.path.join(self.pasta, "pagina", "TEMPLATE.txt"), "w", encoding="utf-8") as f:
            f.write(nome + u"\n")

    def test_nenhum_nome_de_template_chumbado_no_modulo(self):
        fonte = io.open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                                     "construcao", "conformar_pagina.py"), encoding="utf-8").read()
        self.assertNotIn(u"flashcards", fonte)
        self.assertNotIn(u"apicultura", fonte)

    def test_le_o_nome_que_o_passo_gravou_na_pasta(self):
        alvo = self._template("kit-generico"); self._template("outro")
        self._escolher("kit-generico")
        self.assertEqual(CP.template_da_pasta(self.pasta), alvo)
        self.assertNotIn(u"template não encontrado", u" ".join(CP.conformar(self.pasta)))

    def test_sem_arquivo_na_pasta_vale_a_variavel_de_ambiente(self):
        self._template("um"); alvo = self._template("dois")
        os.environ["TEMPLATE_PAGINA"] = "dois"
        self.assertEqual(CP.template_da_pasta(self.pasta), alvo)

    def test_com_um_unico_template_instalado_ele_e_o_escolhido(self):
        alvo = self._template("so-esse")
        self.assertEqual(CP.template_da_pasta(self.pasta), alvo)

    def test_sem_escolha_e_com_varios_o_conformar_avisa_e_nao_mexe_na_pagina(self):
        self._template("um"); self._template("dois")
        p = os.path.join(self.pasta, "pagina", "index.html")
        antes = io.open(p, encoding="utf-8").read()
        avisos = CP.conformar(self.pasta)
        self.assertEqual(len(avisos), 1)
        self.assertIn(u"template não encontrado", avisos[0])
        self.assertEqual(io.open(p, encoding="utf-8").read(), antes)

    def test_o_template_passado_na_mao_manda_mais_que_a_escolha_gravada(self):
        self._template("gravado")
        self._escolher("gravado")
        na_mao = os.path.join(self.dir, "na-mao.html")
        with io.open(na_mao, "w", encoding="utf-8") as f: f.write(TEMPLATE)
        self.assertNotIn(u"template não encontrado", u" ".join(CP.conformar(self.pasta, na_mao)))


if __name__ == "__main__":
    unittest.main()
