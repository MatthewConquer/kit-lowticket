# -*- coding: utf-8 -*-
"""Matemática do ticket na página (precos_pagina.py) nos quatro idiomas.

Por que existe: o script só entendia R$ e US$. Nas páginas traduzidas para o francês (9,90 €) e o inglês ($9.90) ele
dizia "não achei preço ou âncora nos cards" e saía 0: o passo precos-pagina passava sem conferir nada. O "ahorras" do
espanhol também nunca era conferido (só "econom..."). As páginas de teste copiam a marcação real dos cards de plano
(p.was, p.price, a frase de economia) de 03-kit-de-apicultura-latam e das traduções -fr e -en.
"""
import contextlib, io, os, re, shutil, tempfile, unittest

from construcao import precos_pagina as PP
from construcao import conformar_pagina as CP

NB = u"\u00a0"
# referência 19,90 + bônus 86,40 = âncora do completo 106,30; completo 14,90 economiza 91,40; básico 9,90 economiza 10,00
BONUS = (16.9, 14.9, 11.9, 9.9, 12.9, 19.9)
CERTO = {
    "es": {"bonus": u"US$ %s", "pill": u"🎁 6 Bonos Exclusivos, valor total US$ 86.40",
           "was_f": u"de US$106.30 por:", "preco_f": u"US$ 14.90", "frase_f": u"Pago único<br><b>✓ Ahorras US$ 91.40</b>",
           "was_b": u"de US$19.90 por:", "preco_b": u"US$ 9.90", "frase_b": u"Pago único, ahorras US$ 10.00"},
    "fr": {"bonus": u"%s" + NB + u"€", "pill": u"🎁 6 Bonus Exclusifs, valeur totale 86,40" + NB + u"€",
           "was_f": u"au lieu de 106,30" + NB + u"€, seulement" + NB + u":", "preco_f": u"14,90" + NB + u"€",
           "frase_f": u"Paiement unique<br><b>✓ Vous économisez 91,40 €</b>",
           "was_b": u"Valeur" + NB + u": 19,90" + NB + u"€", "preco_b": u"9,90" + NB + u"€",
           "frase_b": u"Paiement unique, vous économisez 10,00" + NB + u"€"},
    "en": {"bonus": u"$%s", "pill": u"🎁 6 Exclusive Bonuses, total value $86.40",
           "was_f": u"was $106.30, now:", "preco_f": u"$14.90", "frase_f": u"One-time payment<br><b>✓ You save $91.40</b>",
           "was_b": u"was $19.90, now:", "preco_b": u"$9.90", "frase_b": u"One-time payment, you save $10.00"},
    "pt": {"bonus": u"R$%s", "pill": u"🎁 6 Bônus Exclusivos",
           "was_f": u"Valor total: R$106,30", "preco_f": u"R$ 14,90", "frase_f": u"Pagamento único. Você economiza R$91,40",
           "was_b": u"Valor: R$19,90", "preco_b": u"R$ 9,90", "frase_b": u"Pagamento único. Você economiza R$10,00"},
}


def pagina(lang, valores=BONUS, **troca):
    """Página mínima com a marcação real: val-bars dos bônus, pílula e os dois cards de plano."""
    d = dict(CERTO[lang], **troca)
    num = lambda b: (u"%d" % b) if float(b).is_integer() else (u"%.2f" % b).replace(u".", u"," if lang in ("fr", "pt") else u".")
    vb = u"".join(u'<div class="bonus"><div class="val-bar">Valor: <s>%s</s> <em>OK</em></div></div>' % (d["bonus"] % num(b)) for b in valores)
    return (u'<!doctype html>\n<html lang="%s">\n<body>\n<div class="pill">%s</div>\n%s\n<div class="plans">'
            u'<div class="plan full"><h3 class="title">X</h3><ul><li>a</li></ul><p class="was">%s</p><p class="price">%s</p>'
            u'<p style="font-size:15px">%s</p><a href="#c" class="cta sm">A</a></div>'
            u'<div class="plan basic"><h3>Y</h3><ul><li class="off">b</li></ul><p class="was">%s</p><p class="price">%s</p>'
            u'<p style="font-size:15px">%s</p><a href="#c" class="cta sm gray">B</a></div></div>\n</body>\n</html>\n'
            % (lang, d["pill"], vb, d["was_f"], d["preco_f"], d["frase_f"], d["was_b"], d["preco_b"], d["frase_b"]))


class Base(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp(); os.makedirs(os.path.join(self.dir, "pagina"))
        self.p = os.path.join(self.dir, "pagina", "index.html")

    def tearDown(self):
        shutil.rmtree(self.dir, ignore_errors=True)

    def gravar(self, html):
        with io.open(self.p, "w", encoding="utf-8") as f: f.write(html)

    def html(self):
        with io.open(self.p, encoding="utf-8") as f: return f.read()

    def rodar(self, *args):
        """O script como o fluxo chama: código de saída e o que imprimiu."""
        out = io.StringIO()
        with contextlib.redirect_stdout(out): rc = PP.main([self.dir] + list(args))
        return rc, out.getvalue()


class TestPaginaCertaSaiIgual(Base):
    RESUMO = {"es": u"referência do produto US$ 19.90 + 6 bônus (US$ 86.40) = âncora do completo US$ 106.30; completo US$ 14.90 economiza US$ 91.40; básico US$ 9.90 economiza US$ 10.00",
              "fr": (u"referência do produto 19,90 € + 6 bônus (86,40 €) = âncora do completo 106,30 €; completo 14,90 € economiza 91,40 €; básico 9,90 € economiza 10,00 €").replace(u" €", NB + u"€"),
              "en": u"referência do produto $19.90 + 6 bônus ($86.40) = âncora do completo $106.30; completo $14.90 economiza $91.40; básico $9.90 economiza $10.00",
              "pt": u"referência do produto R$ 19,90 + 6 bônus (R$ 86,40) = âncora do completo R$ 106,30; completo R$ 14,90 economiza R$ 91,40; básico R$ 9,90 economiza R$ 10,00"}

    def test_quatro_idiomas_conferidos_e_sem_mudanca(self):
        for lang in ("pt", "es", "fr", "en"):
            with self.subTest(lang=lang):
                html = pagina(lang); self.gravar(html)
                rc, saida = self.rodar()
                self.assertEqual(rc, 0)
                self.assertEqual(saida.strip(), self.RESUMO[lang])
                self.assertEqual(self.html(), html)

    def test_ler_no_frances_e_no_ingles(self):
        for lang, moeda, mil in (("fr", u"€", u"1234,50" + NB + u"€"), ("en", u"$", u"$1234.50")):
            with self.subTest(lang=lang):
                self.gravar(pagina(lang)); r = PP.ler(self.dir)
                self.assertEqual((r["moeda"], r["referencia"], r["ancora_completo"], r["preco_completo"], r["preco_basico"]), (moeda, 19.9, 106.3, 14.9, 9.9))
                self.assertAlmostEqual(r["economia_completo"], 91.4); self.assertAlmostEqual(r["economia_basico"], 10.0)
                self.assertAlmostEqual(r["soma_bonus"], 86.4)
                self.assertEqual(r["fmt"](1234.5), mil)


class TestErradoVoltaNoFormatoDoIdioma(Base):
    def test_ancora_e_economias_erradas(self):
        erradas = {
            "es": dict(was_f=u"de US$111.11 por:", frase_f=u"Pago único<br><b>✓ Ahorras US$ 80.00</b>", frase_b=u"Pago único, ahorras US$ 12.00"),
            # decimal com ponto e moeda que sobrou da origem voltam para o formato francês
            "fr": dict(was_f=u"au lieu de 111,11" + NB + u"€, seulement" + NB + u":", frase_f=u"Paiement unique<br><b>✓ Vous économisez 91.40 €</b>",
                       frase_b=u"Paiement unique, vous économisez US$ 12.00"),
            "en": dict(was_f=u"was $111.11, now:", frase_f=u"One-time payment<br><b>✓ You save $80.00</b>", frase_b=u"One-time payment, you save R$12,00"),
            "pt": dict(was_f=u"Valor total: R$111,11", frase_f=u"Pagamento único. Você economiza R$80,00", frase_b=u"Pagamento único. Você economiza R$12,00"),
        }
        for lang, troca in erradas.items():
            with self.subTest(lang=lang):
                self.gravar(pagina(lang, **troca))
                rc, saida = self.rodar()
                self.assertEqual(rc, 0)
                self.assertEqual(self.html(), pagina(lang))
                self.assertIn(u"completo: âncora", saida); self.assertIn(u"básico: economia", saida)
                rc, saida = self.rodar()
                self.assertEqual(len(saida.strip().splitlines()), 1)   # segunda passada: nada a trocar

    def test_frances_com_espaco_fino_e_milhar(self):
        self.gravar(pagina("fr", was_f=u"Valeur totale : 1\u202f106,30\u202f€", frase_b=u"Vous économisez 9,00\u202f€"))
        self.rodar()
        self.assertIn(u'<p class="was">Valeur totale : 106,30\u202f€</p>', self.html())
        self.assertIn(u"Vous économisez 10,00\u202f€", self.html())

    def test_ingles_com_espaco_depois_do_cifrao(self):
        self.gravar(pagina("en", preco_f=u"$ 14.90", preco_b=u"$ 9.90", was_f=u"was $ 100.00, now:", frase_f=u"You save $ 80.00"))
        self.rodar()
        self.assertIn(u'<p class="was">was $ 106.30, now:</p>', self.html())
        self.assertIn(u"You save $ 91.40", self.html())

    def test_upsell_depois_da_palavra_nao_e_economia(self):
        """Entre a palavra e o valor só espaço, ':', tag ou conector: o valor de um upsell no mesmo parágrafo fica."""
        upsell = {"pt": u"Pagamento único. Economize tempo: leve o completo por R$ 5,00 a mais",
                  "es": u"Pago único. Ahorra tiempo y llévate el completo por US$ 5.00 más.",
                  "fr": u"Paiement unique. Économisez du temps : le pack complet pour 5,00" + NB + u"€ de plus.",
                  "en": u"One-time payment. Save time: get the Complete Plan for just $5.00 more."}
        for lang, frase in upsell.items():
            with self.subTest(lang=lang):
                html = pagina(lang, frase_b=frase); self.gravar(html)
                rc, saida = self.rodar()
                self.assertEqual(rc, 0); self.assertEqual(self.html(), html)
                self.assertEqual(len(saida.strip().splitlines()), 1)

    def test_economia_com_conector_ou_tag(self):
        casos = (("fr", u"Paiement unique, soit une économie de 12,00" + NB + u"€", u"soit une économie de 10,00" + NB + u"€"),
                 ("en", u"One-time payment: you save a total of <b>$12.00</b>", u"you save a total of <b>$10.00</b>"),
                 ("pt", u"Pagamento único. Economia: R$12,00", u"Economia: R$10,00"))
        for lang, frase, certa in casos:
            with self.subTest(lang=lang):
                self.gravar(pagina(lang, frase_b=frase)); self.rodar()
                self.assertIn(certa, self.html())

    def test_frances_com_entidades(self):
        """&nbsp; e &euro; no lugar dos caracteres: antes saía ERRO; página certa sai igual e a errada guarda a entidade."""
        E = lambda t: t.replace(NB, u"&nbsp;").replace(u"€", u"&euro;")
        certo = dict((k, E(CERTO["fr"][k])) for k in ("was_f", "preco_f", "was_b", "preco_b", "frase_b"))
        html = pagina("fr", **certo); self.gravar(html)
        rc, saida = self.rodar()
        self.assertEqual((rc, self.html()), (0, html))
        self.assertIn(u"básico 9,90" + NB + u"€ economiza 10,00" + NB + u"€", saida)
        self.gravar(pagina("fr", **dict(certo, frase_b=u"Paiement unique, vous économisez 12,00&nbsp;&euro;")))
        self.rodar()
        self.assertEqual(self.html(), html)

    def test_frances_milhar_com_espaco_comum(self):
        self.gravar(pagina("fr", was_f=u"au lieu de 1 106,30 €, seulement :"))
        self.assertEqual(PP.ler(self.dir)["ancora_completo"], 1106.3)
        self.rodar()
        self.assertIn(u'<p class="was">au lieu de 106,30 €, seulement :</p>', self.html())

    def test_preco_que_sobrou_em_outra_moeda_so_gera_aviso(self):
        """Um preço esquecido na moeda da origem não vira a moeda da página: vale a que mais aparece nos cards."""
        html = pagina("fr", preco_f=u"US$ 14.90"); self.gravar(html)
        rc, saida = self.rodar()
        self.assertEqual(rc, 0)
        self.assertIn(u"AVISO: preço do completo em US$ e o resto dos cards em €", saida)
        self.assertEqual(self.html(), html)

    def test_frase_do_completo_concorda_com_o_conformar(self):
        """O conformar_pagina.py escreve a frase do completo (es/fr/en); depois do precos ele não tem o que mudar."""
        for lang in ("es", "fr", "en"):
            with self.subTest(lang=lang):
                self.gravar(pagina(lang, was_f=CERTO[lang]["was_f"].replace(u"106", u"100"), frase_f=u"texto qualquer"))
                avisos = []; self.gravar(CP.frase_do_plano_completo(self.html(), avisos)); self.rodar()
                avisos = []
                self.assertEqual(CP.frase_do_plano_completo(self.html(), avisos), self.html())
                self.assertEqual(avisos, [])
                self.assertEqual(self.html(), pagina(lang))


class TestSaida(Base):
    def test_cards_sem_preco_nada_a_conferir_sai_0(self):
        self.gravar(u'<html lang="pt-BR"><div class="plan full"><h3>DEPOIS</h3><ul><li>a</li></ul></div>'
                    u'<div class="plan basic"><h3>ANTES</h3><ul><li>b</li></ul></div></html>')
        rc, saida = self.rodar()
        self.assertEqual(rc, 0); self.assertTrue(saida.startswith(PP.NADA))

    def test_preco_sem_ancora_legivel_sai_1(self):
        """Tem preço mas a âncora não deu para ler: antes saía 0 em silêncio."""
        for troca in (dict(was_b=u"au lieu de 19,90 CHF"), dict(was_b=u"Valeur totale", was_f=u"Valeur totale")):
            with self.subTest(troca=troca):
                html = pagina("fr", **troca); self.gravar(html)
                rc, saida = self.rodar()
                self.assertEqual(rc, 1); self.assertTrue(saida.startswith(PP.ERRO))
                self.assertEqual(self.html(), html)


class TestReferenciaNoCardErrado(Base):
    """A referência do produto no card do completo, e o básico sem âncora nenhuma.

    Foi o que derrubou a construção 02-atlas-de-poda-de-fruteiras-b05 em 05/11/2026: o agente da
    página pôs "De R$ 69,90" no card do completo e deixou <p class="was"></p> no do básico, e o script parou a
    fila dizendo "referência None". A âncora certa do completo é referência + bônus, sempre MAIOR que a soma dos
    bônus: uma que não chega lá não é o total, é a referência, e o lugar dela é o card do básico.
    """

    def test_was_vazio_no_basico_recebe_a_referencia_que_estava_no_completo(self):
        html = pagina("pt", was_b=u"", was_f=u"De R$19,90"); self.gravar(html)
        rc, saida = self.rodar()
        self.assertEqual(rc, 0)
        self.assertIn(u"referência do produto R$ 19,90 + 6 bônus (R$ 86,40) = âncora do completo R$ 106,30", saida)
        novo = self.html()
        self.assertIn(u'<p class="was">De R$19,90</p><p class="price">R$ 9,90</p>', novo)
        self.assertIn(u'<p class="was">De R$106,30</p><p class="price">R$ 14,90</p>', novo)

    def test_basico_sem_o_elemento_was_ganha_um_antes_do_preco(self):
        html = pagina("pt", was_b=u"", was_f=u"De R$19,90").replace(u'<p class="was"></p>', u"")
        self.gravar(html)
        rc, saida = self.rodar()
        self.assertEqual(rc, 0)
        self.assertIn(u'<p class="was">De R$19,90</p><p class="price">R$ 9,90</p>', self.html())

    def test_ancora_do_completo_maior_que_a_soma_dos_bonus_nao_e_movida(self):
        """106,30 passa dos 86,40 de bônus, então é o total do completo: o básico é que está faltando a âncora."""
        html = pagina("pt", was_b=u""); self.gravar(html)
        rc, saida = self.rodar()
        self.assertEqual(rc, 1); self.assertTrue(saida.startswith(PP.ERRO))
        self.assertEqual(self.html(), html)

    def test_sem_valor_de_bonus_na_pagina_nao_da_para_saber(self):
        html = pagina("pt", was_b=u"", was_f=u"De R$19,90").replace(u'class="val-bar"', u'class="nada"')
        self.gravar(html)
        rc, saida = self.rodar()
        self.assertEqual(rc, 1); self.assertTrue(saida.startswith(PP.ERRO))
        self.assertEqual(self.html(), html)

    def test_a_pagina_real_que_falhou(self):
        """Os números da 02-atlas-...-b05: referência 69,90, seis bônus somando 202,00, completo 37,90."""
        d = {"bonus": u"R$%s", "pill": u"🎁 6 Bônus Exclusivos",
             "was_f": u"De R$ 69,90", "preco_f": u"R$ 37,90", "frase_f": u"Pagamento único. Você economiza R$ 32,00",
             "was_b": u"", "preco_b": u"R$ 27,90", "frase_b": u"Pagamento único"}
        CERTO["real"] = d
        try:
            self.gravar(pagina("real", valores=(37, 37, 37, 27, 27, 37)))
            rc, saida = self.rodar()
        finally:
            del CERTO["real"]
        self.assertEqual(rc, 0)
        self.assertIn(u"referência do produto R$ 69,90 + 6 bônus (R$ 202,00) = âncora do completo R$ 271,90;"
                      u" completo R$ 37,90 economiza R$ 234,00; básico R$ 27,90 economiza R$ 42,00", saida)
        novo = self.html()
        self.assertIn(u'<p class="was">De R$ 69,90</p><p class="price">R$ 27,90</p>', novo)
        self.assertIn(u'<p class="was">De R$ 271,90</p><p class="price">R$ 37,90</p>', novo)
        self.assertIn(u"Você economiza R$ 234,00", novo)


class TestBasicoSemAncora(Base):
    """O card do básico só com preço, sem âncora nenhuma, de propósito.

    Foi o que travou a construção 01-kit-de-apicultura-para-iniciantes-latam em 07/11/2026. A oferta
    decidiu, em docs/02-oferta.md, não atribuir valor de referência ao produto principal: o concorrente nunca
    valorizou o produto e converter os reais dele exigiria uma taxa de câmbio inventada, o que a regra de nenhum
    número novo proíbe. O card saiu com <p class="was">&nbsp;</p> e o script parou a fila em "referência None".

    Quando é assim, a referência do produto é o próprio preço do básico. A prova de que é isso mesmo, e não uma
    referência que sumiu do card, é a âncora do completo já fechar em preço do básico + bônus. Se ela não fechar,
    existe uma referência que a página não diz, e o script continua reprovando (ver, acima,
    test_ancora_do_completo_maior_que_a_soma_dos_bonus_nao_e_movida).
    """

    def sem_ancora(self, **troca):
        """Referência = o próprio básico (9,90); + 86,40 de bônus = âncora do completo 96,30; economia 81,40."""
        d = dict(was_b=u"", frase_b=u"Pagamento único", was_f=u"Valor total: R$96,30",
                 frase_f=u"Pagamento único. Você economiza R$81,40")
        d.update(troca)
        return pagina("pt", **d)

    def test_passa_e_nao_mexe_na_pagina(self):
        html = self.sem_ancora(); self.gravar(html)
        rc, saida = self.rodar()
        self.assertEqual(rc, 0, saida)
        self.assertEqual(self.html(), html)

    def test_diz_que_a_referencia_e_o_proprio_preco_do_basico(self):
        self.gravar(self.sem_ancora())
        rc, saida = self.rodar()
        self.assertIn(u"card do básico sem âncora", saida)
        self.assertIn(u"referência do produto R$ 9,90 + 6 bônus (R$ 86,40) = âncora do completo R$ 96,30", saida)

    def test_nenhum_numero_e_escrito_no_card_do_basico(self):
        """A oferta pediu card sem âncora: o script não pode inventar uma."""
        self.gravar(self.sem_ancora())
        self.rodar()
        basico = self.html().split(u'class="plan basic"')[1]
        self.assertIn(u'<p class="was"></p>', basico)

    def test_sem_o_elemento_was_no_basico_tambem_passa(self):
        html = self.sem_ancora().replace(u'<p class="was"></p>', u"")
        self.gravar(html)
        rc, saida = self.rodar()
        self.assertEqual(rc, 0, saida); self.assertEqual(self.html(), html)

    def test_economia_errada_no_completo_e_corrigida(self):
        """A conta do completo continua sendo conferida: é ela que prova que a referência inferida fecha."""
        self.gravar(self.sem_ancora(frase_f=u"Pagamento único. Você economiza R$10,00"))
        rc, saida = self.rodar()
        self.assertEqual(rc, 0, saida)
        self.assertIn(u"Você economiza R$81,40", self.html())

    def test_basico_que_promete_economia_sem_ancora_reprova(self):
        """Economia sem âncora é promessa sem base: o valor de onde ela sai não está na página."""
        html = self.sem_ancora(frase_b=u"Pagamento único. Você economiza R$10,00")
        self.gravar(html)
        rc, saida = self.rodar()
        self.assertEqual(rc, 1); self.assertTrue(saida.startswith(PP.ERRO))
        self.assertEqual(self.html(), html)

    def test_sem_valor_de_bonus_continua_reprovando(self):
        """Sem bônus na página não dá para saber se a âncora do completo fecha."""
        html = self.sem_ancora().replace(u'class="val-bar"', u'class="nada"')
        self.gravar(html)
        rc, saida = self.rodar()
        self.assertEqual(rc, 1); self.assertEqual(self.html(), html)

    def test_economia_do_painel_no_basico_reprova_em_vez_de_escrever_escondido(self):
        """Pedir economia no básico de uma página sem âncora não tem onde ser escrito: melhor dizer isso."""
        self.gravar(self.sem_ancora())
        av = PP.ajustar(self.dir, None, 15)
        self.assertTrue(av[0].startswith(PP.ERRO), av)

    def test_ler_marca_a_referencia_como_inferida(self):
        """O painel mostra a conta do ticket: ele precisa dizer que a referência não foi declarada."""
        self.gravar(self.sem_ancora())
        d = PP.ler(self.dir)
        self.assertEqual(d["referencia"], 9.9)
        self.assertTrue(d["referencia_inferida"])
        self.assertEqual(d["economia_basico"], 0.0)

    def test_pagina_com_ancora_declarada_nao_e_marcada(self):
        self.gravar(pagina("pt"))
        d = PP.ler(self.dir)
        self.assertEqual(d["referencia"], 19.9)
        self.assertFalse(d["referencia_inferida"])

    def test_a_pagina_real_do_latam(self):
        """Os números da 01-...-apicultura-latam: básico US$ 6.90, seis bônus somando US$ 58.00, completo US$ 9.90."""
        d = {"bonus": u"US$ %s", "pill": u"\U0001F381 6 Bonos Exclusivos, valor total US$ 58.00",
             "was_f": u"Valor total: US$ 64.90", "preco_f": u"US$ 9.90",
             "frase_f": u"Pago \u00fanico<br><b>\u2713 Ahorras US$ 55.00</b>",
             "was_b": u"&nbsp;", "preco_b": u"US$ 6.90", "frase_b": u"Pago \u00fanico"}
        CERTO["real"] = d
        try:
            html = pagina("real", valores=(9, 12, 9, 12, 9, 7)); self.gravar(html)
            rc, saida = self.rodar()
        finally:
            del CERTO["real"]
        self.assertEqual(rc, 0, saida)
        self.assertEqual(self.html(), html)
        self.assertIn(u"referência do produto US$ 6.90 + 6 bônus (US$ 58.00) = âncora do completo US$ 64.90;"
                      u" completo US$ 9.90 economiza US$ 55.00", saida)


class TestEconomiaDoPainel(Base):
    def test_frances_revalora_bonus_e_pilula_no_formato_da_pagina(self):
        self.gravar(pagina("fr"))
        av = PP.ajustar(self.dir, 120, 15)
        html = self.html()
        self.assertIn(u"<s>25,34" + NB + u"€</s>", html)
        self.assertIn(u"valeur totale 110,00" + NB + u"€</div>", html)
        self.assertIn(u'<p class="was">au lieu de 134,90' + NB + u"€, seulement", html)
        self.assertIn(u"Vous économisez 120,00 €", html)
        self.assertIn(u'<p class="was">Valeur' + NB + u": 24,90" + NB + u"€</p>", html)
        self.assertIn(u"vous économisez 15,00" + NB + u"€", html)
        self.assertFalse(any(a.startswith(PP.ERRO) for a in av))
        self.assertEqual(PP.ajustar(self.dir)[:-1], [])

    def test_portugues_bonus_inteiros_continuam_colados(self):
        self.gravar(pagina("pt", valores=(17, 15, 12, 10, 13, 20)))
        PP.ajustar(self.dir, 120)
        vals = [PP._num(x) for x in re.findall(u'class="val-bar">[^<]*<s>R\\$(\\d+)</s>', self.html())]
        self.assertEqual(len(vals), 6); self.assertEqual(sum(vals), 115)   # 14,90 + 120 - 19,90
        self.assertIn(u"Você economiza R$120,00", self.html())

    def test_bonus_inteiros_escritos_com_centavos_seguem_com_centavos(self):
        """'19,00 €' não vira '20 €': só fica sem centavos o valor que já estava sem."""
        self.gravar(re.sub(u"<s>(\\d+)" + NB + u"€</s>", u"<s>\\1,00" + NB + u"€</s>", pagina("fr", valores=(17, 15, 12, 10, 13, 20))))
        PP.ajustar(self.dir, 120)
        vals = re.findall(u'class="val-bar">[^<]*<s>([^<]*)</s>', self.html())
        self.assertEqual(len(vals), 6)
        self.assertTrue(all(re.match(u"^\\d+,00" + NB + u"€$", v) for v in vals), vals)
        self.assertEqual(sum(PP._num(v) for v in vals), 115)   # 14,90 + 120 - 19,90, em inteiros


class TestNumeros(unittest.TestCase):
    def test_formatos_dos_quatro_idiomas(self):
        casos = {u"R$ 27,90": 27.9, u"US$ 9.90": 9.9, u"9,90" + NB + u"€": 9.9, u"$9.90": 9.9, u"$ 9.90": 9.9, u"R$22": 22.0,
                 u"R$ 1.234,56": 1234.56, u"$1,234.56": 1234.56, u"1\u202f234,56 €": 1234.56, u"US$ 12.00.": 12.0, u"": None}
        for txt, v in casos.items():
            with self.subTest(txt=txt): self.assertEqual(PP._num(txt), v)


if __name__ == "__main__":
    unittest.main()
