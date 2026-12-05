# -*- coding: utf-8 -*-
u"""O conformador da página de vendas de um app: o que ele corrige sozinho e o que ele só aponta.

O gêmeo do `conformar_pagina.py` da casa, com outras premissas: uma oferta e um checkout, página que
pode ter vindo de um clone de WordPress, e a norma da copy de app (`PROIBIDAS`/`EXIGIDAS`).
"""
import io
import os
import shutil
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

from construcao import conformar_pagina_app as C
from construcao import editar_pagina_app as EA
from construcao import idiomas as I

BOTAO = (u'<a class="elementor-button elementor-button-link" href="%s">'
         u'<span class="elementor-button-text">%s</span></a>')

PAGINA = (u'<!doctype html><html lang="es-MX"><head><meta charset="utf-8">\n'
          u"<title>Ficha da Peca</title></head><body>\n"
          u'<div data-element_type="container" data-id="hero" class="e-con">\n'
          u"  <h1>Pare de fazer na mao</h1>\n"
          u"  <p>Sai a ficha com o valor do material: vale como orçamento para a cliente.</p>\n"
          u'  <p class="selo">&#128274; COMPRA 100% SEGURA Y PROTEGIDA &#128274;</p>\n'
          u'  <p class="preco">De US$ 97,00 por US$ 19,90</p>\n'
          u"  " + (BOTAO % (u"https://pay.hotmart.com/ABC123", u"QUIERO LA APP AHORA")) + u"\n"
          u"</div>\n"
          u'<div data-element_type="container" data-id="oferta" class="e-con">\n'
          u"  <p>Garantia de 7 dias para pedir o dinheiro de volta.</p>\n"
          u"  " + (BOTAO % (u"https://pay.hotmart.com/OUTRO", u"QUIERO LA APP AHORA")) + u"\n"
          u"</div>\n</body></html>\n")


class Base(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.pasta, True)
        os.makedirs(EA.pasta_pagina(self.pasta))
        self.gravar(PAGINA)

    def gravar(self, texto):
        with io.open(EA.caminho(self.pasta), "w", encoding="utf-8") as f:
            f.write(texto)

    def html(self):
        with io.open(EA.caminho(self.pasta), encoding="utf-8") as f:
            return f.read()


class Conformar(Base):
    def test_conforma_cta_e_aponta_a_proibida_de_uma_vez(self):
        u"""O teste que o desenho pede: CTA em espanhol numa oferta pt, e 'orçamento' no corpo."""
        avisos = C.conformar(self.pasta, u"pt")
        self.assertIn(I.dados(u"pt")["cta_app"], self.html())
        self.assertNotIn(u"QUIERO LA APP AHORA", self.html())
        self.assertTrue([a for a in avisos if a.startswith(u"proibida:")
                         and u"orçamento" in a], avisos)

    def test_lang_vira_o_locale_do_idioma(self):
        C.conformar(self.pasta, u"pt")
        self.assertIn(u'<html lang="pt-BR">', self.html())
        C.conformar(self.pasta, u"en")
        self.assertIn(u'<html lang="en-US">', self.html())

    def test_selo_do_hero_no_idioma_da_oferta(self):
        C.conformar(self.pasta, u"pt")
        self.assertIn(u"COMPRA 100% SEGURA E PROTEGIDA", self.html())
        self.assertNotIn(u"SEGURA Y PROTEGIDA", self.html())

    def test_preco_no_separador_do_idioma(self):
        C.conformar(self.pasta, u"en")
        self.assertIn(u"US$ 19.90", self.html())
        self.assertIn(u"US$ 97.00", self.html())
        self.assertNotIn(u"19,90", self.html())

    def test_preco_do_portugues_fica_na_virgula(self):
        C.conformar(self.pasta, u"pt")
        self.assertIn(u"US$ 19,90", self.html())

    def test_checkout_igual_em_todos_os_botoes(self):
        avisos = C.conformar(self.pasta, u"pt")
        self.assertEqual(self.html().count(u"pay.hotmart.com/ABC123"), 2)
        self.assertNotIn(u"OUTRO", self.html())
        self.assertTrue([a for a in avisos if u"checkout" in a], avisos)

    def test_garantia_fora_da_politica_e_apontada_e_nao_consertada(self):
        avisos = C.conformar(self.pasta, u"pt")
        self.assertTrue([a for a in avisos if a.startswith(C.ERRO) and u"7" in a], avisos)
        self.assertIn(u"7 dias", self.html())

    def test_falta_a_palavra_exigida(self):
        avisos = C.conformar(self.pasta, u"pt")
        self.assertTrue([a for a in avisos if a.startswith(u"faltando:")], avisos)

    def test_segunda_passada_nao_muda_nada(self):
        u"""O caso 4 do Foco da revisão: conformar de novo não desfaz nem reescreve."""
        C.conformar(self.pasta, u"pt")
        antes = self.html()
        avisos = C.conformar(self.pasta, u"pt")
        self.assertEqual(self.html(), antes)
        self.assertEqual([a for a in avisos if u"reposto" in a or u"corrigido" in a
                          or u"unificado" in a], [])

    def test_garantia_escrita_depois_do_numero_tambem_e_apontada(self):
        u"""Achado 1 da revisao: o template escreve "7 dias de garantia", com o numero antes da
        palavra, e a conferencia so olhava para tras. Toda pagina nova passava limpa."""
        self.gravar(PAGINA.replace(u"Garantia de 7 dias para pedir o dinheiro de volta.",
                                   u"Voce tem 7 dias de garantia para pedir o dinheiro de volta."))
        avisos = C.conformar(self.pasta, u"pt")
        self.assertTrue([a for a in avisos if a.startswith(C.ERRO) and u"7" in a], avisos)

    def test_garantia_de_trinta_dias_nao_vira_aviso(self):
        self.gravar(PAGINA.replace(u"Garantia de 7 dias", u"Garantia de 30 dias"))
        avisos = C.conformar(self.pasta, u"pt")
        self.assertEqual([a for a in avisos if a.startswith(C.ERRO) and u"garantia" in a], [])

    def test_prazo_nao_e_achado_dentro_de_palavra(self):
        u"""Achado 13: `ans` casava dentro de `ansiedade`, e esse aviso derruba o passo do fluxo."""
        self.gravar(PAGINA.replace(u"<p>Garantia de 7 dias para pedir o dinheiro de volta.</p>",
                                   u"<p>Acesso que tira 12 ansiedades da sua rotina.</p>"))
        avisos = C.conformar(self.pasta, u"pt")
        self.assertEqual([a for a in avisos if u"vital" in a], [])

    def test_preco_com_separador_de_milhar_nao_e_corrompido(self):
        u"""Achado 2 da revisao: `R$ 1.197,00` virava `R$ 1.197.00`, que nao e numero em idioma
        nenhum, gravado no disco e idempotente sobre o erro."""
        self.gravar(PAGINA.replace(u"De US$ 97,00 por US$ 19,90", u"De US$ 1.197,00 por US$ 47,90"))
        C.conformar(self.pasta, u"en")
        self.assertIn(u"US$ 1,197.00", self.html())
        self.assertIn(u"US$ 47.90", self.html())
        self.assertNotIn(u"1.197.00", self.html())

    def test_milhar_do_portugues_volta_para_o_ponto(self):
        self.gravar(PAGINA.replace(u"De US$ 97,00 por US$ 19,90", u"De US$ 1,197.00 por US$ 47.90"))
        C.conformar(self.pasta, u"pt")
        self.assertIn(u"US$ 1.197,00", self.html())

    def test_moeda_diferente_da_do_idioma_e_apontada(self):
        u"""Achado 5: `R$ 117,00` numa oferta em ingles virava `R$ 117.00` calado. O simbolo nao se
        corrige (trocar moeda e decisao da oferta), mas tem que aparecer."""
        self.gravar(PAGINA.replace(u"De US$ 97,00 por US$ 19,90", u"De R$ 117,00 por R$ 47,90"))
        avisos = C.conformar(self.pasta, u"en")
        self.assertTrue([a for a in avisos if u"moeda" in a or u"s\u00edmbolo" in a], avisos)

    def test_selo_que_falta_entra_antes_do_botao(self):
        u"""Achado 6: o template da casa nao tem selo nenhum, entao a pagina que o sistema cria
        nascia com o aviso para sempre. O lugar certo e colado no botao de comprar."""
        self.gravar(PAGINA.replace(
            u'<p class="selo">&#128274; COMPRA 100% SEGURA Y PROTEGIDA &#128274;</p>\n', u""))
        avisos = C.conformar(self.pasta, u"pt")
        h = self.html()
        self.assertIn(u"COMPRA 100% SEGURA E PROTEGIDA", h)
        self.assertLess(h.index(u"COMPRA 100% SEGURA E PROTEGIDA"), h.index(u"pay.hotmart.com"))
        self.assertTrue([a for a in avisos if u"selo" in a], avisos)

    def test_selo_posto_uma_vez_so(self):
        self.gravar(PAGINA.replace(
            u'<p class="selo">&#128274; COMPRA 100% SEGURA Y PROTEGIDA &#128274;</p>\n', u""))
        C.conformar(self.pasta, u"pt")
        C.conformar(self.pasta, u"pt")
        self.assertEqual(self.html().count(u"COMPRA 100% SEGURA E PROTEGIDA"), 1)

    def test_selo_nao_entra_em_pagina_sem_botao_de_checkout(self):
        self.gravar(u'<html lang="pt-BR"><body><p>nada aqui</p></body></html>')
        avisos = C.conformar(self.pasta, u"pt")
        self.assertNotIn(u"SEGURA E PROTEGIDA", self.html())
        self.assertTrue([a for a in avisos if a.startswith(C.ERRO) and u"checkout" in a], avisos)

    def test_html_sem_lang_recebe_o_locale(self):
        self.gravar(PAGINA.replace(u'<html lang="es-MX">', u"<html>"))
        C.conformar(self.pasta, u"pt")
        self.assertIn(u'<html lang="pt-BR">', self.html())

    def test_sem_a_tag_html_e_erro(self):
        self.gravar(u"<body><p>pagina sem cabeca</p></body>")
        avisos = C.conformar(self.pasta, u"pt")
        self.assertTrue([a for a in avisos if a.startswith(C.ERRO) and u"lang" in a], avisos)

    def test_pasta_sem_pagina_avisa_sem_reprovar(self):
        u"""Nao e falha de conformidade: e oferta que ainda nao tem pagina. O passo do fluxo que
        roda antes de a pagina existir nao pode travar o ticket por isso."""
        avisos = C.conformar(tempfile.mkdtemp(), u"pt")
        self.assertEqual(len(avisos), 1)
        self.assertFalse(avisos[0].startswith(C.ERRO))
        self.assertIn(u"p\u00e1gina", avisos[0])


if __name__ == "__main__":
    unittest.main()
