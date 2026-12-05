# -*- coding: utf-8 -*-
"""A caixa da foto do depoimento é sempre 4:5, com a foto inteira dentro.

Antes a caixa herdava a proporção da foto: quando o Codex entregava 2:3 em vez de 4:5, o card ficava
20% mais alto que o das outras páginas (foi o que aconteceu em Diagnósticos de Hardware)."""
import os, re, tempfile, unittest
os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())
from construcao import depoimentos_pagina as DP

DADOS = {"titulo": u"O QUE DIZEM", "subtitulo": u"quem já usa", "aviso": "",
         "itens": [{"foto": "D01.png", "nome": u"Ana", "relacao": u"técnica, Lisboa", "fala": u"funciona"},
                   {"foto": "D02.png", "nome": u"Beto", "relacao": u"técnico, Porto", "fala": u"ajudou"}]}


class TestCaixaDaFoto(unittest.TestCase):
    def html(self, alturas):
        fotos = [("depoimento-%d.webp" % (i + 1), a) for i, a in enumerate(alturas)]
        return DP.montar_html(DADOS, fotos, "en")

    def test_a_foto_vem_dentro_da_caixa_de_proporcao_fixa(self):
        h = self.html([960, 800])
        self.assertEqual(h.count(u'class="testi-foto-box"'), 2)
        self.assertEqual(h.count(u'class="testi-foto"'), 2)
        self.assertIn(u"aspect-ratio:4/5", h)
        self.assertIn(u"object-fit:contain", h)

    def test_a_foto_mais_alta_nao_muda_a_caixa(self):
        alta, normal = self.html([960, 960]), self.html([800, 800])
        semfoto = lambda x: re.sub(r'height="\d+"', "", x)
        self.assertEqual(semfoto(alta), semfoto(normal))   # só a altura declarada da imagem muda

    def test_a_altura_real_continua_no_html_para_o_navegador_reservar_espaco(self):
        h = self.html([960, 800])
        self.assertIn(u'width="640" height="960"', h)
        self.assertIn(u'width="640" height="800"', h)

    def test_sem_foto_nao_cria_caixa_vazia(self):
        h = DP.montar_html(DADOS, [None, None], "en")
        self.assertNotIn(u"testi-foto-box", h)

    def test_refazer_nao_empilha_o_style(self):
        """A regex que acha o bloco leva o <style> junto: refazer duas vezes deixa um só."""
        pagina = u'<section id="planos">planos</section>\n' + self.html([960, 800]) + u"<footer>fim</footer>"
        sem = DP.RX_SECAO.sub(u"", pagina)
        self.assertNotIn(u"testi-foto-box", sem)
        self.assertNotIn(u"<style>", sem)
        self.assertIn(u"<footer>fim</footer>", sem)
        self.assertIn(u'id="planos"', sem)

    def test_o_style_vem_antes_da_secao(self):
        h = self.html([800, 800])
        self.assertLess(h.index(u"<style>"), h.index(u'id="depoimentos"'))


if __name__ == "__main__":
    unittest.main()
