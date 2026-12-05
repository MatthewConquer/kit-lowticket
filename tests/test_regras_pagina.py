# -*- coding: utf-8 -*-
"""As três regras de página que o operador fixou em 01/10/2026: garantia de 30 dias, mockup pulsando e
emoji nas DUAS pontas da barra de urgência e do selo do topo.

Elas nascem no template e no conformar_pagina.py, que é por onde toda página passa, nos quatro
idiomas. O levantamento das 46 páginas mostrou a variedade que o código tem que aguentar:

- a barra de cima tem um <span> de data DENTRO, e o emoji da direita vai DEPOIS do </span>;
- a barra de baixo é texto livre do agente, com 18 redações diferentes e três emojis distintos
  (🔥, ⚡, 🎹), então a regra não pode fixar um emoji: ela repete o que já está na esquerda;
- 18 das 92 barras JÁ têm emoji à direita, então a regra tem que ser idempotente de verdade;
- o prazo de garantia aparece em até três lugares da mesma página (h2, texto, FAQ) e em 7 páginas
  esses lugares DISCORDAM entre si.
"""
import io, os, re, sys, tempfile, unittest

for k in ("FILA_DIR", "OFERTAS_DIR", "LOGS_DIR"):
    os.environ.setdefault(k, tempfile.mkdtemp())
RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, RAIZ)
from construcao import conformar_pagina as C

EMOJI = u"[\U0001F300-\U0001FAFF☀-➿⬀-⯿]"


def pagina(corpo, lang="pt-BR"):
    return u'<!doctype html><html lang="%s"><head><style>a{b:c}</style></head><body>%s</body></html>' % (lang, corpo)


class TestSeloDoTopo(unittest.TestCase):
    def test_todo_idioma_tem_emoji_nas_duas_pontas(self):
        for cod, texto in C.SELO_HERO.items():
            self.assertTrue(re.match(EMOJI, texto), u"%s começa sem emoji: %s" % (cod, texto))
            self.assertTrue(re.search(EMOJI + u"$", texto), u"%s termina sem emoji: %s" % (cod, texto))

    def test_o_emoji_das_duas_pontas_e_o_mesmo(self):
        for cod, texto in C.SELO_HERO.items():
            self.assertEqual(texto[0], texto[-1], cod)

    def test_o_conformador_corrige_o_selo_de_uma_ponta_so(self):
        h = pagina(u'<span class="selo-hero">\U0001F512 COMPRA 100% SEGURA E PROTEGIDA</span>')
        avisos = []
        novo = C.selo_do_hero(h, avisos)
        self.assertIn(C.SELO_HERO["pt"], novo)
        self.assertTrue(avisos)

    def test_selo_ja_certo_nao_mexe(self):
        h = pagina(u'<span class="selo-hero">%s</span>' % C.SELO_HERO["pt"])
        avisos = []
        self.assertEqual(C.selo_do_hero(h, avisos), h)
        self.assertEqual(avisos, [])


class TestBarraDeUrgencia(unittest.TestCase):
    def test_a_faixa_imposta_termina_com_emoji_depois_do_span(self):
        """O emoji da direita vem DEPOIS do </span> da data, senão o script que escreve a data o apaga."""
        for cod in C.FAIXA:
            h = pagina(u'<div class="bar">qualquer coisa</div>', lang={"es": "es", "fr": "fr-FR", "en": "en-US"}[cod])
            novo = C.faixa_do_topo(h, [])
            m = re.search(r'<div class="bar"[^>]*>(.*?)</div>', novo, re.S)
            self.assertIsNotNone(m, cod)
            dentro = m.group(1)
            self.assertIn(u"</span>", dentro, cod)
            depois = dentro.split(u"</span>")[-1]
            self.assertTrue(re.search(EMOJI, depois), u"%s: sem emoji depois do span: %r" % (cod, depois))

    def test_a_segunda_barra_repete_o_emoji_da_esquerda(self):
        """Texto livre do agente: a regra não escolhe emoji, ela repete o que ele já pôs."""
        for texto, esperado in ((u"\U0001F525 ÚLTIMA CHANCE: OFERTA TERMINA HOJE",
                                 u"\U0001F525 ÚLTIMA CHANCE: OFERTA TERMINA HOJE \U0001F525"),
                                (u"⚡ A OFERTA ESPECIAL TERMINA HOJE ⚡",
                                 u"⚡ A OFERTA ESPECIAL TERMINA HOJE ⚡"),
                                (u"\U0001F3B9 ESCOLHA O SEU PLANO E RECEBA TUDO HOJE MESMO",
                                 u"\U0001F3B9 ESCOLHA O SEU PLANO E RECEBA TUDO HOJE MESMO \U0001F3B9")):
            h = pagina(u'<div class="bar">%s</div>' % texto)
            novo = C.emoji_nas_duas_pontas(h, [])
            self.assertIn(texto.split()[0] + u" ", novo)
            m = re.findall(r'<div class="bar"[^>]*>(.*?)</div>', novo, re.S)
            self.assertEqual(m[0].strip(), esperado)

    def test_ponto_final_nao_fica_depois_do_emoji(self):
        h = pagina(u'<div class="bar">\U0001F525 ÚLTIMA CHANCE: A OFERTA TERMINA HOJE.</div>')
        dentro = re.findall(r'<div class="bar"[^>]*>(.*?)</div>', C.emoji_nas_duas_pontas(h, []), re.S)[0]
        self.assertTrue(dentro.strip().endswith(u"\U0001F525"), dentro)
        self.assertIn(u"HOJE.", dentro)

    def test_rodar_duas_vezes_nao_duplica(self):
        h = pagina(u'<div class="bar">\U0001F525 ÚLTIMA CHANCE</div>')
        uma = C.emoji_nas_duas_pontas(h, [])
        duas = C.emoji_nas_duas_pontas(uma, [])
        self.assertEqual(uma, duas)

    def test_barra_sem_emoji_nenhum_fica_como_esta(self):
        """Não inventa emoji: sem nada na esquerda, não há o que repetir na direita."""
        h = pagina(u'<div class="bar">OFERTA DE HOJE</div>')
        self.assertEqual(C.emoji_nas_duas_pontas(h, []), h)

    def test_nao_mexe_no_html_de_dentro_da_barra(self):
        """A barra de cima tem <span> de data: o emoji entra depois dele, e o span fica intacto."""
        h = pagina(u'<div class="bar">⚡ OFERTA DE HOJE <span id="hoje"></span></div>')
        dentro = re.findall(r'<div class="bar"[^>]*>(.*?)</div>', C.emoji_nas_duas_pontas(h, []), re.S)[0]
        self.assertIn(u'<span id="hoje"></span>', dentro)
        self.assertTrue(dentro.rstrip().endswith(u"⚡"), dentro)


class TestGarantia30(unittest.TestCase):
    def test_corrige_o_prazo_nos_quatro_idiomas(self):
        for lang, texto, esperado in (("pt-BR", u"Você tem garantia de 15 dias", u"Você tem garantia de 30 dias"),
                                      ("es", u"Garantía de 7 días, cero riesgo", u"Garantía de 30 días, cero riesgo"),
                                      ("fr-FR", u"Garantie satisfait ou remboursé de 15 jours", u"Garantie satisfait ou remboursé de 30 jours"),
                                      ("en-US", u"15-day guarantee: zero risk for you", u"30-day guarantee: zero risk for you")):
            h = pagina(u"<h2>%s</h2>" % texto, lang=lang)
            self.assertIn(esperado, C.garantia_de_30(h, []), lang)

    def test_corrige_todos_os_lugares_da_mesma_pagina(self):
        """Em 7 páginas o h2, o texto e o FAQ discordavam entre si: a correção é da página inteira."""
        h = pagina(u"<h2>Você tem garantia de 7 dias</h2><p>nos primeiros 15 dias você pede reembolso</p>"
                   u"<div class='faq-a'><p>Sim, 7 dias para solicitar reembolso.</p></div>")
        novo = C.garantia_de_30(h, [])
        self.assertNotIn(u"7 dias", novo)
        self.assertNotIn(u"15 dias", novo)
        self.assertEqual(novo.count(u"30 dias"), 3)

    def test_ja_em_30_nao_mexe_e_nao_avisa(self):
        h = pagina(u"<h2>Você tem garantia de 30 dias</h2>")
        avisos = []
        self.assertEqual(C.garantia_de_30(h, avisos), h)
        self.assertEqual(avisos, [])

    def test_numero_que_nao_e_prazo_de_garantia_fica_intacto(self):
        """A armadilha do levantamento: '120 fichas' e '90 diagnósticos' vizinhos da palavra garantia."""
        h = pagina(u"<p>São 120 fichas e 90 diagnósticos. Você tem garantia de 15 dias.</p>")
        novo = C.garantia_de_30(h, [])
        self.assertIn(u"120 fichas", novo)
        self.assertIn(u"90 diagnósticos", novo)
        self.assertIn(u"garantia de 30 dias", novo)

    def test_prazo_longe_da_palavra_garantia_nao_e_tocado(self):
        h = pagina(u"<p>Conferência dos últimos trinta dias</p><p>entrega em 7 dias úteis</p>")
        self.assertEqual(C.garantia_de_30(h, []), h)


class TestPulsoNoTemplate(unittest.TestCase):
    def template(self):
        """O template instalado, qual seja: nenhum nome de template vive no código nem aqui.

        A resolução é a mesma do conformar_pagina (TEMPLATE_PAGINA, ou o único instalado). Sem
        template instalado, ou com vários e sem escolha, não há o que medir e o teste pula."""
        p = C.template_da_pasta()
        if not p or not os.path.exists(p): self.skipTest(u"nenhum template de página escolhido nesta máquina")
        with io.open(p, encoding="utf-8") as f: return f.read()

    def test_o_template_traz_o_pulso(self):
        t = self.template()
        self.assertIn(u"@keyframes pulsar", t)
        self.assertIn(u"animation:pulsar", t)

    def test_o_pulso_e_so_no_mockup_do_hero_e_do_plano_completo(self):
        """Não é toda imagem: é a capa do hero e a do plano completo, como as 8 páginas já faziam."""
        t = self.template()
        bloco = t[t.index(u"@keyframes pulsar"):]
        bloco = bloco[:bloco.index(u"}", bloco.index(u"animation:pulsar"))]
        self.assertIn(u".hero-mock", bloco)
        self.assertIn(u".plan.full .plan-mock", bloco)

    def test_quem_pediu_menos_movimento_nao_recebe_pulso(self):
        self.assertIn(u"prefers-reduced-motion", self.template())


if __name__ == "__main__":
    unittest.main()
