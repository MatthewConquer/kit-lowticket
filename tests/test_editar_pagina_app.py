# -*- coding: utf-8 -*-
u"""A edição da página de um app, que parte de premissas diferentes das da página da casa.

Uma oferta e um checkout, sem plano básico e completo. A cor mora também no CSS por elemento,
porque a página pode vir de fora. O bloco se desliga, não se apaga. E a copy de app tem frase que
a norma não deixa entrar, então a conferência é parte da edição, não um extra.

O módulo da casa (`editar_pagina.py`) não serve para nada disso: ele procura `data-checkout`,
`:root` dentro do HTML, as classes dos cards da casa e a matemática dos seis bônus.
"""
import io
import json
import os
import shutil
import tempfile
import unittest

os.environ.setdefault("FILA_DIR", tempfile.mkdtemp())
os.environ.setdefault("OFERTAS_DIR", tempfile.mkdtemp())
os.environ.setdefault("LOGS_DIR", tempfile.mkdtemp())

from construcao import editar_pagina_app as EA

PAGINA = u"""<!doctype html><html><head><meta charset="utf-8">
<title>App de teste</title>
<link rel="stylesheet" href="vendor/estilo.css">
<script>fbq('init', '111222333');</script>
<style>.hero{background:#0F110D}</style>
</head><body>
<div data-element_type="container" data-id="aaa111" class="e-con">
  <h1>Pare de fazer na mão</h1>
  <p>Receba a ficha pronta, com o valor estimado do material.</p>
  <img src="assets/pv/print1.png">
  <div data-element_type="container" data-id="filho1" class="e-con"><span>dentro do primeiro</span></div>
  <a href="https://pay.hotmart.com/ABC123">Quero agora</a>
</div>
<div data-element_type="container" data-id="bbb222" class="e-con">
  <h2>Depoimentos</h2>
  <p>Isto não é orçamento e não substitui a conferência.</p>
  <a href="https://pay.hotmart.com/ABC123">Quero agora</a>
</div>
</body></html>
"""

CSS = u".elementor-element-xyz{background-color:#05E79C;color:#0F110D}\n.outro{border-color:#FF0000}\n"


class Base(unittest.TestCase):
    def setUp(self):
        self.pasta = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.pasta, True)
        p = EA.pasta_pagina(self.pasta)
        os.makedirs(os.path.join(p, u"vendor"))
        os.makedirs(os.path.join(p, u"assets", u"pv"))
        self.gravar(EA.ARQ, PAGINA)
        self.gravar(os.path.join(u"vendor", u"estilo.css"), CSS)
        with io.open(os.path.join(p, u"assets", u"pv", u"print1.png"), "wb") as f:
            f.write(b"png-velho")

    def gravar(self, rel, texto):
        with io.open(os.path.join(EA.pasta_pagina(self.pasta), rel), "w", encoding="utf-8") as f:
            f.write(texto)

    def html(self):
        with io.open(EA.caminho(self.pasta), encoding="utf-8") as f:
            return f.read()

    def css(self):
        with io.open(os.path.join(EA.pasta_pagina(self.pasta), u"vendor", u"estilo.css"), encoding="utf-8") as f:
            return f.read()


class Ler(Base):
    def test_acha_o_checkout_e_o_pixel(self):
        d = EA.ler(self.pasta)
        self.assertEqual(d[u"checkout"], u"https://pay.hotmart.com/ABC123")
        self.assertEqual(d[u"pixel_id"], u"111222333")

    def test_so_os_blocos_de_primeiro_nivel(self):
        u"""O container de dentro não vira linha na tela: desligar o de fora já leva ele junto."""
        ids = [b[u"id"] for b in EA.ler(self.pasta)[u"blocos"]]
        self.assertEqual(ids, [u"aaa111", u"bbb222"])

    def test_cada_bloco_leva_o_proprio_rotulo(self):
        blocos = {b[u"id"]: b[u"rotulo"] for b in EA.ler(self.pasta)[u"blocos"]}
        self.assertEqual(blocos[u"aaa111"], u"Pare de fazer na mão")
        self.assertEqual(blocos[u"bbb222"], u"Depoimentos")

    def test_o_texto_sabe_de_que_bloco_e(self):
        d = EA.ler(self.pasta)
        de = {t[u"texto"]: t[u"bloco"] for t in d[u"textos"]}
        self.assertEqual(de[u"Pare de fazer na mão"], u"aaa111")
        self.assertEqual(de[u"Depoimentos"], u"bbb222")

    def test_o_texto_repetido_entra_uma_vez_com_a_contagem(self):
        d = EA.ler(self.pasta)
        cta = [t for t in d[u"textos"] if t[u"texto"] == u"Quero agora"]
        self.assertEqual(len(cta), 1)
        self.assertEqual(cta[0][u"vezes"], 2)

    def test_a_cor_que_so_existe_no_css_externo_aparece(self):
        u"""É a diferença para o editor da casa, que só enxerga o que está dentro do HTML."""
        cores = {c[u"cor"]: c[u"vezes"] for c in EA.ler(self.pasta)[u"cores"]}
        self.assertIn(u"#05E79C", cores)
        self.assertEqual(cores[u"#0F110D"], 2)     # uma no <style>, outra no css

    def test_lista_as_midias_locais_e_ignora_as_de_fora(self):
        self.assertEqual(EA.ler(self.pasta)[u"imagens"], [u"assets/pv/print1.png"])

    def test_pagina_que_nao_existe(self):
        self.assertIsNone(EA.ler(tempfile.mkdtemp()))


class Oferta(Base):
    def test_um_checkout_troca_todos_os_botoes(self):
        ok, _ = EA.salvar_oferta(self.pasta, checkout=u"https://pay.hotmart.com/NOVO")
        self.assertTrue(ok)
        self.assertEqual(self.html().count(u"pay.hotmart.com/NOVO"), 2)
        self.assertNotIn(u"ABC123", self.html())

    def test_troca_o_pixel(self):
        EA.salvar_oferta(self.pasta, pixel_id=u"999")
        self.assertEqual(EA.ler(self.pasta)[u"pixel_id"], u"999")

    def test_o_head_extra_entra_e_depois_e_substituido(self):
        EA.salvar_oferta(self.pasta, head_extra=u"<script>um</script>")
        self.assertEqual(EA.ler(self.pasta)[u"head_extra"], u"<script>um</script>")
        EA.salvar_oferta(self.pasta, head_extra=u"<script>dois</script>")
        self.assertEqual(EA.ler(self.pasta)[u"head_extra"], u"<script>dois</script>")
        self.assertEqual(self.html().count(EA.MARCA_INI), 1)

    def test_pagina_sem_checkout_avisa_em_vez_de_fingir(self):
        self.gravar(EA.ARQ, u"<html><body><p>sem link</p></body></html>")
        ok, recado = EA.salvar_oferta(self.pasta, checkout=u"https://pay.hotmart.com/NOVO")
        self.assertFalse(ok)
        self.assertIn(u"checkout", recado)


class Textos(Base):
    def test_troca_e_conta(self):
        n, faltando = EA.trocar_textos(self.pasta, [(u"Pare de fazer na mão", u"Pare de anotar no papel")])
        self.assertEqual((n, faltando), (1, []))
        self.assertIn(u"Pare de anotar no papel", self.html())

    def test_original_que_nao_existe_nao_grava_nada(self):
        n, faltando = EA.trocar_textos(self.pasta, [(u"Pare de fazer na mão", u"novo"),
                                                    (u"texto que nao existe", u"outro")])
        self.assertEqual(n, 0)
        self.assertTrue(faltando)
        self.assertIn(u"Pare de fazer na mão", self.html())


class Cores(Base):
    def test_repinta_html_e_css(self):
        EA.aplicar_cores(self.pasta, {u"#0F110D": u"#123456"})
        self.assertIn(u"#123456", self.html())
        self.assertIn(u"#123456", self.css())

    def test_cor_invalida_e_recusada(self):
        with self.assertRaises(ValueError):
            EA.aplicar_cores(self.pasta, {u"#0F110D": u"azul"})

    def test_sem_mudanca_nao_escreve(self):
        self.assertEqual(EA.aplicar_cores(self.pasta, {u"#0F110D": u"#0f110d"}), 0)


class Contagem(Base):
    u"""A contagem e do que a pagina carrega; a pintura alcanca todo css da pasta, de proposito."""

    def orfao(self, texto):
        self.gravar(os.path.join(u"vendor", u"orfao.css"), texto)

    def test_contador_ignora_css_que_a_pagina_nao_carrega(self):
        self.orfao(u".x{color:#0F110D;color:#0F110D;color:#0F110D}")
        cores = {c[u"cor"]: c[u"vezes"] for c in EA.ler(self.pasta)[u"cores"]}
        self.assertEqual(cores[u"#0F110D"], 2)   # o <style> interno e o estilo.css do <link>

    def test_css_carregado_le_so_o_que_o_link_aponta(self):
        self.orfao(u".x{color:#0F110D}")
        self.assertEqual([os.path.basename(p) for p in EA._css_carregado(self.pasta)], [u"estilo.css"])

    def test_css_carregado_ignora_link_para_arquivo_que_nao_veio(self):
        self.gravar(EA.ARQ, self.html().replace(
            u'<link rel="stylesheet" href="vendor/estilo.css">',
            u'<link rel="stylesheet" href="vendor/estilo.css">'
            u'<link rel="stylesheet" href="vendor/nao-veio.css">'))
        self.assertEqual([os.path.basename(p) for p in EA._css_carregado(self.pasta)], [u"estilo.css"])

    def test_pintura_continua_alcancando_css_orfao(self):
        self.orfao(u".x{color:#0F110D}")
        EA.aplicar_cores(self.pasta, {u"#0F110D": u"#123456"})
        with io.open(os.path.join(EA.pasta_pagina(self.pasta), u"vendor", u"orfao.css"),
                     encoding="utf-8") as f:
            self.assertIn(u"#123456", f.read())


class Paleta(Base):
    u"""Seis cores nomeadas no topo da aba; as outras continuam na lista de baixo."""

    def setUp(self):
        Base.setUp(self)
        self.gravar(u"paleta.json", json.dumps({u"paleta": [
            {u"id": u"fundo", u"rotulo": u"Fundo", u"cor": u"#0F110D"},
            {u"id": u"destaque", u"rotulo": u"Destaque", u"cor": u"#05E79C"},
            {u"id": u"fundo-card", u"rotulo": u"Fundo do card", u"cor": u"#06231A"},
            {u"id": u"acao", u"rotulo": u"Acao", u"cor": u"#06B36E"},
            {u"id": u"branco", u"rotulo": u"Branco", u"cor": u"#FFFFFF"},
            {u"id": u"preto", u"rotulo": u"Preto", u"cor": u"#000000"}]}, ensure_ascii=False))

    def test_paleta_traz_as_seis_na_ordem_com_a_contagem(self):
        p = EA.paleta(self.pasta)
        self.assertEqual([i[u"id"] for i in p],
                         [u"fundo", u"destaque", u"fundo-card", u"acao", u"branco", u"preto"])
        self.assertEqual(p[0][u"cor"], u"#0F110D")
        self.assertEqual(p[0][u"vezes"], 2)      # o <style> interno e o estilo.css do <link>
        self.assertEqual(p[2][u"vezes"], 0)      # #06231A nao esta nesta pagina

    def test_salvar_paleta_repinta_e_guarda_o_estado_novo(self):
        EA.salvar_paleta(self.pasta, {u"fundo": u"#123456"})
        self.assertIn(u"#123456", self.html())
        self.assertIn(u"#123456", self.css())
        self.assertEqual(EA.paleta(self.pasta)[0][u"cor"], u"#123456")

    def test_salvar_paleta_recusa_cor_invalida(self):
        with self.assertRaises(ValueError):
            EA.salvar_paleta(self.pasta, {u"fundo": u"azul"})

    def test_salvar_paleta_ignora_id_que_nao_existe(self):
        self.assertEqual(EA.salvar_paleta(self.pasta, {u"nao-existe": u"#123456"}), 0)

    def test_pagina_sem_style_interno_mantem_os_seis_campos(self):
        u"""O caso 2 do Foco da revisao: sem pintura interna os campos continuam la."""
        self.gravar(EA.ARQ, self.html().replace(u"<style>.hero{background:#0F110D}</style>", u""))
        p = EA.paleta(self.pasta)
        self.assertEqual(len(p), 6)
        self.assertEqual(p[0][u"vezes"], 1)      # sobra a do estilo.css
        self.assertEqual(p[2][u"vezes"], 0)

    def test_pasta_sem_paleta_devolve_lista_vazia(self):
        import os as _os
        _os.remove(_os.path.join(EA.pasta_pagina(self.pasta), u"paleta.json"))
        self.assertEqual(EA.paleta(self.pasta), [])


class CTA(Base):
    u"""Por e tirar um CTA depois de qualquer bloco, sem mexer no resto da pagina."""

    def test_inserir_cta_depois_do_bloco(self):
        ok, msg = EA.inserir_cta(self.pasta, u"aaa111")
        self.assertTrue(ok, msg)
        html = self.html()
        self.assertIn(u'data-lt-cta="1"', html)
        self.assertIn(u"https://pay.hotmart.com/ABC123", html.split(u'data-lt-cta="1"')[1][:200])
        bloco = [b for b in EA.ler(self.pasta)[u"blocos"] if b[u"id"] == u"aaa111"][0]
        self.assertTrue(bloco[u"tem_cta"])

    def test_o_cta_entra_fora_do_bloco_e_antes_do_proximo(self):
        EA.inserir_cta(self.pasta, u"aaa111")
        html = self.html()
        self.assertLess(html.index(u'data-lt-cta="1"'), html.index(u'data-id="bbb222"'))
        self.assertGreater(html.index(u'data-lt-cta="1"'), html.index(u"dentro do primeiro"))

    def test_remover_cta_volta_ao_estado_anterior(self):
        antes = self.html()
        EA.inserir_cta(self.pasta, u"aaa111")
        ok, _ = EA.remover_cta(self.pasta, u"aaa111")
        self.assertTrue(ok)
        self.assertEqual(self.html(), antes)

    def test_inserir_duas_vezes_no_mesmo_bloco_e_recusado(self):
        EA.inserir_cta(self.pasta, u"aaa111")
        ok, msg = EA.inserir_cta(self.pasta, u"aaa111")
        self.assertFalse(ok)
        self.assertEqual(self.html().count(u'data-lt-cta="1"'), 1)

    def test_inserir_cta_em_bloco_que_nao_existe(self):
        ok, msg = EA.inserir_cta(self.pasta, u"nao-existe")
        self.assertFalse(ok)
        self.assertIn(u"bloco", msg)

    def test_tirar_cta_que_nao_existe(self):
        ok, msg = EA.remover_cta(self.pasta, u"aaa111")
        self.assertFalse(ok)
        self.assertIn(u"CTA", msg)

    def test_pagina_sem_checkout_recusa(self):
        self.gravar(EA.ARQ, self.html().replace(u"https://pay.hotmart.com/ABC123", u"#"))
        ok, msg = EA.inserir_cta(self.pasta, u"aaa111")
        self.assertFalse(ok)
        self.assertIn(u"checkout", msg)

    def test_texto_do_cta_sai_do_idioma(self):
        EA.inserir_cta(self.pasta, u"aaa111", idioma=u"es")
        self.assertIn(u"QUIERO LA APP AHORA", self.html())

    def test_pagina_sem_data_id_nao_oferece_ancora(self):
        u"""O caso 1 do Foco da revisao: pagina clonada de fora, sem bloco identificado."""
        self.gravar(EA.ARQ, u"<html><body><div><h1>Oi</h1>"
                            u'<a href="https://pay.hotmart.com/ABC123">x</a></div></body></html>')
        self.assertEqual(EA.ler(self.pasta)[u"blocos"], [])
        ok, msg = EA.inserir_cta(self.pasta, u"qualquer")
        self.assertFalse(ok)
        self.assertIn(u"bloco", msg)


class CopyJson(Base):
    u"""O copy.json sai da pagina viva, nao do template: depois da primeira troca os `original` do
    template deixam de casar com a pagina."""

    def gravar_copy(self, d):
        self.gravar(u"copy.json", json.dumps(d, ensure_ascii=False))

    def test_copy_json_sai_da_pagina_viva_com_a_contagem(self):
        d = EA.copy_json(self.pasta)
        self.assertEqual(d[u"textos"][0][u"id"], u"t001")
        self.assertEqual(d[u"textos"][0][u"novo"], u"")
        quero = [t for t in d[u"textos"] if t[u"original"] == u"Quero agora"][0]
        self.assertEqual(quero[u"vezes"], 2)
        self.assertTrue(os.path.exists(os.path.join(EA.pasta_pagina(self.pasta), u"copy.json")))

    def test_copy_json_traz_o_link_do_checkout(self):
        d = EA.copy_json(self.pasta)
        self.assertEqual([l[u"original"] for l in d[u"links"]], [u"https://pay.hotmart.com/ABC123"])

    def test_aplicar_copy_troca_so_o_que_tem_novo(self):
        d = EA.copy_json(self.pasta)
        d[u"textos"][0][u"novo"] = u"Ficha pronta em um toque"
        self.gravar_copy(d)
        trocas, recusados = EA.aplicar_copy(self.pasta)
        self.assertEqual((trocas, recusados), (1, []))
        self.assertIn(u"Ficha pronta em um toque", self.html())

    def test_aplicar_copy_recusa_travessao_proibida_e_eco(self):
        d = EA.copy_json(self.pasta)
        d[u"textos"][0][u"novo"] = u"Ficha pronta \u2014 em um toque"
        d[u"textos"][1][u"novo"] = u"Vale como or\u00e7amento para a cliente"
        d[u"textos"][2][u"novo"] = d[u"textos"][2][u"original"]
        self.gravar_copy(d)
        antes = self.html()
        trocas, recusados = EA.aplicar_copy(self.pasta)
        self.assertEqual(trocas, 0)
        self.assertEqual(sorted(r[u"id"] for r in recusados), [u"t001", u"t002", u"t003"])
        self.assertEqual(self.html(), antes)

    def test_aplicar_copy_recusa_hifen_cercado_de_espaco(self):
        d = EA.copy_json(self.pasta)
        d[u"textos"][0][u"novo"] = u"Ficha pronta - em um toque"
        self.gravar_copy(d)
        trocas, recusados = EA.aplicar_copy(self.pasta)
        self.assertEqual(trocas, 0)
        self.assertEqual([r[u"id"] for r in recusados], [u"t001"])

    def test_aplicar_copy_nao_grava_nada_se_um_original_nao_casa(self):
        d = EA.copy_json(self.pasta)
        d[u"textos"][0][u"original"] = u"texto que nao existe"
        d[u"textos"][0][u"novo"] = u"qualquer"
        self.gravar_copy(d)
        antes = self.html()
        trocas, recusados = EA.aplicar_copy(self.pasta)
        self.assertEqual(trocas, 0)
        self.assertTrue(recusados)
        self.assertEqual(self.html(), antes)

    def test_aplicar_copy_sem_arquivo_nao_quebra(self):
        self.assertEqual(EA.aplicar_copy(self.pasta), (0, []))


class Consertos(Base):
    u"""Os achados da revisao do ramo, cada um com a entrada que o descobriu."""

    def test_cada_cor_diz_quantas_vezes_esta_na_propria_pagina(self):
        u"""Achado 4: no template real todo css do vendor/ e <link>ado, entao contar 'so o que a
        pagina carrega' nao tirava nada do numero. Tirar o vendor/ da contagem tambem nao serve:
        e de la que o repintar por clique tira o que pode repintar. Entao sao dois numeros."""
        cores = dict((c[u"cor"], c) for c in EA.ler(self.pasta)[u"cores"])
        self.assertEqual(cores[u"#0F110D"][u"vezes"], 2)
        self.assertEqual(cores[u"#0F110D"][u"na_pagina"], 1)
        self.assertEqual(cores[u"#05E79C"][u"na_pagina"], 0)
        self.assertEqual(cores[u"#05E79C"][u"vezes"], 1)

    def test_recusa_de_copy_diz_qual_palavra_foi(self):
        u"""Achado 7: sem o `onde`, quem escreve a copy queima turno adivinhando qual das 25
        frases tem a palavra proibida."""
        d = EA.copy_json(self.pasta)
        d[u"textos"][0][u"novo"] = u"Voce precisa de dois minutos"
        self.gravar(u"copy.json", json.dumps(d, ensure_ascii=False))
        trocas, recusados = EA.aplicar_copy(self.pasta)
        self.assertEqual(trocas, 0)
        self.assertIn(u"precisa", recusados[0][u"por_que"])

    def test_texto_com_entidade_sai_do_inventario_editavel(self):
        u"""Achado 8: `Croqui &amp; ficha` vinha com vezes 0 e, por ser tudo ou nada, travava as
        outras 24 trocas. Texto que nao da para trocar nao entra na lista de editaveis."""
        self.gravar(EA.ARQ, self.html().replace(u"<h1>Pare de fazer na mão</h1>",
                                                u"<h1>Croqui &amp; ficha pronta</h1>"))
        d = EA.copy_json(self.pasta)
        editaveis = [t[u"original"] for t in d[u"textos"]]
        self.assertNotIn(u"Croqui & ficha pronta", editaveis)
        self.assertIn(u"Croqui & ficha pronta", [t[u"original"] for t in d[u"nao_editaveis"]])
        self.assertTrue(all(t[u"vezes"] > 0 for t in d[u"textos"]))

    def test_bloco_que_nao_e_div_tambem_e_achado(self):
        u"""Achado 9: a aba listava um <section data-element_type=container> e o inserir_cta nao
        achava, entao a aba oferecia um botao que nao funciona."""
        self.gravar(EA.ARQ, self.html().replace(
            u'<div data-element_type="container" data-id="aaa111" class="e-con">',
            u'<section data-element_type="container" data-id="aaa111" class="e-con">').replace(
            u"<a href=\"https://pay.hotmart.com/ABC123\">Quero agora</a>\n</div>",
            u"<a href=\"https://pay.hotmart.com/ABC123\">Quero agora</a>\n</section>"))
        self.assertIn(u"aaa111", [b[u"id"] for b in EA.ler(self.pasta)[u"blocos"]])
        ok, msg = EA.inserir_cta(self.pasta, u"aaa111")
        self.assertTrue(ok, msg)

    def test_paleta_nao_guarda_cor_que_nao_repintou_nada(self):
        u"""Achado 10: o campo passava a apontar para uma cor que nao existe em lugar nenhum e
        nunca mais alcancava a cor de verdade."""
        self.gravar(u"paleta.json", json.dumps({u"paleta": [
            {u"id": u"fundo-card", u"rotulo": u"Fundo do card", u"cor": u"#06231A"}]},
            ensure_ascii=False))
        self.assertEqual(EA.salvar_paleta(self.pasta, {u"fundo-card": u"#123456"}), 0)
        self.assertEqual(EA.paleta(self.pasta)[0][u"cor"], u"#06231A")

    def test_restaurar_devolve_tambem_a_paleta(self):
        u"""Achado 10, segunda parte: restaurar voltava o HTML e deixava o paleta.json mudado."""
        self.gravar(u"paleta.json", json.dumps({u"paleta": [
            {u"id": u"fundo", u"rotulo": u"Fundo", u"cor": u"#0F110D"}]}, ensure_ascii=False))
        EA.salvar_paleta(self.pasta, {u"fundo": u"#123456"})
        self.assertEqual(EA.paleta(self.pasta)[0][u"cor"], u"#123456")
        EA.restaurar(self.pasta)
        self.assertEqual(EA.paleta(self.pasta)[0][u"cor"], u"#0F110D")

    def test_paleta_sem_rotulo_nao_derruba(self):
        u"""Achado 15: paleta.json escrito a mao sem `rotulo` derrubava a aba com KeyError."""
        self.gravar(u"paleta.json", json.dumps({u"paleta": [
            {u"id": u"fundo", u"cor": u"#0F110D"}]}, ensure_ascii=False))
        self.assertEqual(EA.paleta(self.pasta)[0][u"rotulo"], u"")


class Blocos(Base):
    def test_desliga_e_liga_de_volta(self):
        EA.desligar_blocos(self.pasta, [u"bbb222"])
        d = EA.ler(self.pasta)
        self.assertTrue([b for b in d[u"blocos"] if b[u"id"] == u"bbb222"][0][u"desligado"])
        self.assertIn(u"Depoimentos", self.html())      # desligado, não apagado
        EA.desligar_blocos(self.pasta, [])
        self.assertFalse([b for b in EA.ler(self.pasta)[u"blocos"] if b[u"id"] == u"bbb222"][0][u"desligado"])

    def test_o_estilo_entra_uma_vez_so(self):
        EA.desligar_blocos(self.pasta, [u"bbb222"])
        EA.desligar_blocos(self.pasta, [u"aaa111"])
        self.assertEqual(self.html().count(u'id="lt-blocos-off"'), 1)


class Midia(Base):
    def test_troca_o_arquivo_pelo_mesmo_nome(self):
        nome, erro = EA.receber_imagem(self.pasta, u"assets/pv/print1.png", b"png-novo")
        self.assertIsNone(erro)
        with io.open(os.path.join(EA.pasta_pagina(self.pasta), u"assets", u"pv", u"print1.png"), "rb") as f:
            self.assertEqual(f.read(), b"png-novo")

    def test_recusa_arquivo_que_a_pagina_nao_usa(self):
        _, erro = EA.receber_imagem(self.pasta, u"assets/pv/outro.png", b"x")
        self.assertIn(u"não usa", erro)

    def test_recusa_caminho_para_fora(self):
        _, erro = EA.receber_imagem(self.pasta, u"../../fora.png", b"x")
        self.assertTrue(erro)


class Copy(Base):
    def test_pega_a_promessa_de_exatidao(self):
        avisos = EA.conferir_copy(u"o cálculo é exato e garantido")
        self.assertTrue([a for a in avisos if a[u"tipo"] == u"proibida"])

    def test_cobra_a_palavra_estimativa(self):
        avisos = EA.conferir_copy(u"a ficha sai pronta")
        self.assertTrue([a for a in avisos if a[u"o_que"] == u"estimativa"])

    def test_a_pagina_que_fala_certo_passa(self):
        bom = u"o valor é uma estimativa; isto não é orçamento"
        faltando = [a for a in EA.conferir_copy(bom) if a[u"tipo"] == u"faltando"]
        self.assertEqual(faltando, [])

    def test_a_negacao_tambem_acende_a_luz(self):
        u"""\"não é orçamento\" acende o aviso de propósito: quem julga é quem lê, não o regex."""
        avisos = EA.conferir_copy(u"isto não é orçamento")
        self.assertTrue([a for a in avisos if a[u"o_que"] == u"orçamento"])


class CriarERestaurar(Base):
    def test_criar_a_partir_do_template(self):
        destino = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, destino, True)
        ok, recado = EA.criar(destino, EA.pasta_pagina(self.pasta))
        self.assertTrue(ok, recado)
        self.assertTrue(EA.existe(destino))

    def test_criar_nao_sobrescreve(self):
        ok, recado = EA.criar(self.pasta, EA.pasta_pagina(self.pasta))
        self.assertFalse(ok)
        self.assertIn(u"já existe", recado)

    def test_restaurar_devolve_html_e_css(self):
        EA.aplicar_cores(self.pasta, {u"#0F110D": u"#123456"})
        EA.trocar_textos(self.pasta, [(u"Depoimentos", u"Outra coisa")])
        self.assertTrue(EA.restaurar(self.pasta))
        self.assertIn(u"Depoimentos", self.html())
        self.assertIn(u"#0F110D", self.css())


if __name__ == "__main__":
    unittest.main()
